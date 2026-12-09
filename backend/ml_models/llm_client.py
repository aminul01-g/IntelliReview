"""Provider-agnostic LLM invocation for user-configured and env providers.

One small client for the two wire shapes IntelliReview needs:

- OpenAI-compatible chat completions (Groq, OpenAI, OpenRouter, Ollama,
  vLLM/LM Studio and any ``/chat/completions`` endpoint): covers almost
  every hosted/local provider with a single code path.
- Google Gemini ``generateContent`` (the pre-existing direct integration).

A resolved :class:`LlmConfig` carries the whole runtime configuration
(provider preset, base URL, API key, model) so callers never read env vars
or know which provider is active. Keys are held only in memory here; this
module never logs them (error details are status + sanitized snippet).

Base-URL validation blocks the obvious SSRF shapes (cloud metadata hosts,
userinfo tricks, non-loopback plain http) while still allowing loopback
http for local model servers (Ollama etc.). It does not resolve DNS, so
rebinding-style attacks against a hostile hostname remain a documented
residual for self-hosted deployments — users configure their *own*
endpoints here, which is the feature.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlparse

import httpx

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ProviderPreset:
    kind: str  # "openai" | "gemini"
    default_base_url: str
    default_model: str
    key_required: bool
    label: str


PROVIDER_PRESETS: dict[str, ProviderPreset] = {
    "groq": ProviderPreset("openai", "https://api.groq.com/openai/v1", "openai/gpt-oss-120b", True, "Groq"),
    "openai": ProviderPreset("openai", "https://api.openai.com/v1", "gpt-4o-mini", True, "OpenAI"),
    "google": ProviderPreset("gemini", "https://generativelanguage.googleapis.com/v1beta", "gemini-pro", True, "Google Gemini"),
    "openrouter": ProviderPreset("openai", "https://openrouter.ai/api/v1", "openai/gpt-4o-mini", True, "OpenRouter"),
    "ollama": ProviderPreset("openai", "http://localhost:11434/v1", "llama3.1", False, "Ollama (local)"),
    "custom": ProviderPreset("openai", "", "", False, "Custom OpenAI-compatible"),
}

_BLOCKED_HOSTS = {"169.254.169.254", "metadata.google.internal", "metadata"}
_LOOPBACK_HOSTS = {"localhost", "127.0.0.1", "::1"}


class LlmError(Exception):
    """Provider call failed. ``detail`` is sanitized for display."""

    def __init__(self, message: str, *, status: int | None = None) -> None:
        super().__init__(message)
        self.status = status
        self.detail = message


@dataclass(frozen=True)
class LlmConfig:
    """Fully-resolved runtime LLM configuration (key decrypted in memory)."""

    provider: str
    base_url: str
    model: str
    api_key: str | None = None
    kind: str = "openai"
    source: str = "environment"  # "environment" | "user"

    @property
    def is_configured(self) -> bool:
        preset = PROVIDER_PRESETS.get(self.provider)
        key_required = preset.key_required if preset else not self.api_key
        if not (self.base_url and self.model):
            return False
        if not key_required:
            return True
        return bool(self.api_key and "your-" not in self.api_key)


def validate_base_url(raw: str | None, *, require: bool = True) -> str:
    """Validate/normalize a user-supplied base URL. Raises ``ValueError``."""
    url = (raw or "").strip()
    if not url:
        if require:
            raise ValueError("Base URL is required for this provider")
        return ""
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError("Base URL must be an http(s) URL with a host")
    if parsed.username or parsed.password:
        raise ValueError("Base URL must not contain credentials — put the API key in the API Key field")
    if parsed.fragment:
        raise ValueError("Base URL must not contain a fragment")
    host = parsed.hostname.lower()
    if host in _BLOCKED_HOSTS:
        raise ValueError("Base URL host is not allowed")
    if parsed.scheme == "http" and host not in _LOOPBACK_HOSTS:
        raise ValueError(
            "Plain http is only allowed for loopback endpoints (e.g. local Ollama); "
            "use https for remote providers"
        )
    cleaned = url.rstrip("/")
    return cleaned


def resolve_config(
    provider: str,
    base_url: str | None,
    model: str | None,
    api_key: str | None,
    *,
    source: str,
) -> LlmConfig:
    """Build a validated LlmConfig from preset + user/env overrides."""
    preset_name = (provider or "").strip().lower()
    if preset_name not in PROVIDER_PRESETS:
        raise ValueError(f"Unknown provider '{provider}'. Supported: {', '.join(sorted(PROVIDER_PRESETS))}")
    preset = PROVIDER_PRESETS[preset_name]
    # Env (source="environment") defaults come pre-filled by the caller;
    # user configs may omit base/model to inherit the preset defaults.
    # Presets without a default base (custom) therefore require one.
    effective_base = validate_base_url(base_url or preset.default_base_url, require=True)
    effective_model = (model or preset.default_model).strip()
    if not effective_model:
        raise ValueError("Model is required")
    return LlmConfig(
        provider=preset_name,
        base_url=effective_base,
        model=effective_model,
        api_key=(api_key or "").strip() or None,
        kind=preset.kind,
        source=source,
    )


def _sanitize(text: str, api_key: str | None) -> str:
    cleaned = text[:300]
    if api_key:
        cleaned = cleaned.replace(api_key, "[REDACTED]")
    return cleaned


async def _invoke_openai(config: LlmConfig, prompt: str, system: str, max_tokens: int, timeout: float) -> str:
    base = config.base_url
    url = base if base.endswith("/chat/completions") else f"{base}/chat/completions"
    headers = {"Content-Type": "application/json"}
    if config.api_key:
        headers["Authorization"] = f"Bearer {config.api_key}"
    messages: list[dict[str, str]] = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})
    payload = {"model": config.model, "messages": messages, "temperature": 0.2, "max_tokens": max_tokens}
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.post(url, headers=headers, json=payload)
    except httpx.HTTPError as exc:
        raise LlmError(f"Could not reach the provider endpoint ({type(exc).__name__})") from exc
    if response.status_code != 200:
        raise LlmError(
            f"Provider returned HTTP {response.status_code}: {_sanitize(str(getattr(response, 'text', '')), config.api_key)}",
            status=response.status_code,
        )
    data = response.json()
    choices = data.get("choices") or []
    if not choices:
        raise LlmError("Provider returned an empty response (no choices)")
    text = choices[0].get("message", {}).get("content", "")
    if not text:
        raise LlmError("Provider returned empty content")
    return text


async def _invoke_gemini(config: LlmConfig, prompt: str, system: str, max_tokens: int, timeout: float) -> str:
    base = config.base_url.rstrip("/")
    url = f"{base}/models/{config.model}:generateContent"
    headers = {"Content-Type": "application/json"}
    if config.api_key:
        headers["x-goog-api-key"] = config.api_key
    contents: list[dict[str, Any]] = []
    if system:
        contents.append({"role": "user", "parts": [{"text": f"System Instruction: {system}"}]})
    contents.append({"role": "user", "parts": [{"text": prompt}]})
    payload = {
        "contents": contents,
        "generationConfig": {"temperature": 0.2, "topP": 0.95, "maxOutputTokens": max_tokens},
    }
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.post(url, headers=headers, json=payload)
    except httpx.HTTPError as exc:
        raise LlmError(f"Could not reach the provider endpoint ({type(exc).__name__})") from exc
    if response.status_code != 200:
        raise LlmError(
            f"Provider returned HTTP {response.status_code}: {_sanitize(str(getattr(response, 'text', '')), config.api_key)}",
            status=response.status_code,
        )
    data = response.json()
    candidates = data.get("candidates") or []
    if not candidates:
        raise LlmError("Provider returned an empty response (no candidates)")
    text = candidates[0].get("content", {}).get("parts", [{}])[0].get("text", "")
    if not text:
        raise LlmError("Provider returned empty content")
    return text


async def invoke_llm(
    config: LlmConfig,
    prompt: str,
    system_instruction: str = "",
    *,
    max_tokens: int = 2048,
    timeout: float = 30.0,
) -> str:
    """Call the configured provider. Raises :class:`LlmError` on failure."""
    if config.kind == "gemini":
        return await _invoke_gemini(config, prompt, system_instruction, max_tokens, timeout)
    return await _invoke_openai(config, prompt, system_instruction, max_tokens, timeout)


async def ping_llm(config: LlmConfig, *, timeout: float = 20.0) -> dict[str, Any]:
    """Minimal live probe used by the connection-test endpoint.

    Uses a 512-token budget: reasoning models (e.g. Groq gpt-oss) spend
    their first tokens reasoning, so a tiny budget returns empty content
    even on a perfectly healthy connection (observed live, 2026-12-10).
    """
    started = time.perf_counter()
    try:
        await invoke_llm(config, "Reply with OK only.", "You are a connectivity probe.", max_tokens=512, timeout=timeout)
    except LlmError as exc:
        return {"ok": False, "error": exc.detail, "status": exc.status, "latency_ms": round((time.perf_counter() - started) * 1000)}
    return {"ok": True, "latency_ms": round((time.perf_counter() - started) * 1000)}
