"""Tests for custom LLM provider configuration (BYOK).

Key guarantees under test: keys are encrypted at rest and never appear in
any API response; configs are owner-scoped; exactly one default; the
resolved runtime config actually reaches the analysis pipeline; and
connection tests never leak key material. All provider HTTP is mocked.
"""

from unittest.mock import MagicMock, patch

import pytest

from backend.api.llm_crypto import decrypt_key, encrypt_key, mask_key
from backend.config.settings import settings
from backend.ml_models.agents.parallel_agents import MultiAgentOrchestrator
from backend.ml_models.generators.suggestion_generator import SuggestionGenerator
from backend.ml_models.llm_client import LlmConfig, resolve_config

API_PREFIX = settings.API_PREFIX
FAKE_KEY = "gsk-faketestkey1234567890abcd"


def _auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def _register(client, email: str) -> str:
    response = client.post(f"{API_PREFIX}/auth/register", json={"email": email, "password": "StrongPass123!"})
    assert response.status_code == 201
    return response.json()["access_token"]


def test_crypto_roundtrip_and_mask():
    ciphertext = encrypt_key(FAKE_KEY)
    assert FAKE_KEY not in ciphertext
    assert decrypt_key(ciphertext) == FAKE_KEY
    assert mask_key(FAKE_KEY) == "••••" + FAKE_KEY[-4:]
    assert mask_key(None) is None
    assert mask_key("ab") == "••••"


def test_create_masks_key_and_first_config_becomes_default(client):
    token = _register(client, "llm-a@example.com")
    created = client.post(
        f"{API_PREFIX}/llm-configs",
        json={"label": "My Groq", "provider": "groq", "api_key": FAKE_KEY},
        headers=_auth(token),
    )
    assert created.status_code == 201
    body = created.json()
    assert body["provider"] == "groq"
    assert body["base_url"] == "https://api.groq.com/openai/v1"
    assert body["model_id"] == "openai/gpt-oss-120b"
    assert body["is_default"] is True
    assert body["has_api_key"] is True
    assert body["masked_key"].endswith(FAKE_KEY[-4:])
    # The raw key must appear nowhere in the response payload.
    assert FAKE_KEY not in created.text


def test_list_is_owner_scoped_and_keyless_ollama_allowed(client):
    token_a = _register(client, "llm-owner@example.com")
    token_b = _register(client, "llm-other@example.com")
    client.post(f"{API_PREFIX}/llm-configs", json={"provider": "ollama"}, headers=_auth(token_a))
    mine = client.get(f"{API_PREFIX}/llm-configs", headers=_auth(token_a))
    theirs = client.get(f"{API_PREFIX}/llm-configs", headers=_auth(token_b))
    assert len(mine.json()) == 1
    assert mine.json()[0]["has_api_key"] is False  # local keyless preset
    assert theirs.json() == []


def test_validation_rejects_unsafe_base_urls_and_missing_key(client):
    token = _register(client, "llm-val@example.com")
    headers = _auth(token)
    cases = [
        ({"provider": "groq", "api_key": FAKE_KEY, "base_url": "http://api.groq.com/openai/v1"}, "Plain http"),
        ({"provider": "custom", "base_url": "http://169.254.169.254/latest", "model": "x"}, "not allowed"),
        ({"provider": "custom", "base_url": "https://user:pass@example.com/v1", "model": "x"}, "credentials"),
        ({"provider": "groq"}, "API key is required"),
        ({"provider": "nope", "api_key": FAKE_KEY}, "Unknown provider"),
        ({"provider": "custom", "model": "x"}, "Base URL is required"),
    ]
    for payload, needle in cases:
        response = client.post(f"{API_PREFIX}/llm-configs", json=payload, headers=headers)
        assert response.status_code == 400, payload
        assert needle in response.json()["detail"]
        assert FAKE_KEY not in response.text


def test_default_exclusivity_update_keep_key_and_delete_promotes(client):
    token = _register(client, "llm-def@example.com")
    headers = _auth(token)
    first = client.post(f"{API_PREFIX}/llm-configs", json={"provider": "groq", "api_key": FAKE_KEY}, headers=headers).json()
    second = client.post(
        f"{API_PREFIX}/llm-configs",
        json={"provider": "openai", "api_key": "sk-otherkey9999", "make_default": True},
        headers=headers,
    ).json()
    listed = client.get(f"{API_PREFIX}/llm-configs", headers=headers).json()
    assert [c["id"] for c in listed if c["is_default"]] == [second["id"]]

    # Update without a new key keeps the stored one.
    updated = client.put(
        f"{API_PREFIX}/llm-configs/{first['id']}",
        json={"label": "Renamed Groq"},
        headers=headers,
    ).json()
    assert updated["label"] == "Renamed Groq"
    assert updated["has_api_key"] is True
    assert updated["masked_key"].endswith(FAKE_KEY[-4:])

    # Set-default endpoint flips exclusivity back.
    flipped = client.post(f"{API_PREFIX}/llm-configs/{first['id']}/default", headers=headers).json()
    assert flipped["is_default"] is True
    listed = client.get(f"{API_PREFIX}/llm-configs", headers=headers).json()
    assert [c["id"] for c in listed if c["is_default"]] == [first["id"]]

    # Deleting the default promotes the remaining config.
    assert client.delete(f"{API_PREFIX}/llm-configs/{first['id']}", headers=headers).status_code == 200
    listed = client.get(f"{API_PREFIX}/llm-configs", headers=headers).json()
    assert len(listed) == 1 and listed[0]["is_default"] is True

    # Cross-user access is 404, not leakage.
    other = _register(client, "llm-snoop@example.com")
    assert client.put(f"{API_PREFIX}/llm-configs/{second['id']}", json={"label": "x"}, headers=_auth(other)).status_code == 404
    assert client.delete(f"{API_PREFIX}/llm-configs/{second['id']}", headers=_auth(other)).status_code == 404


def _mock_openai_response(status: int = 200, text: str = "OK"):
    mock = MagicMock()
    mock.status_code = status
    mock.text = text
    mock.json.return_value = {"choices": [{"message": {"content": text}}]}
    return mock


def test_connection_test_success_and_failure_never_leak_key(client):
    token = _register(client, "llm-test@example.com")
    headers = _auth(token)
    with patch("httpx.AsyncClient.post", return_value=_mock_openai_response()) as post:
        ok = client.post(
            f"{API_PREFIX}/llm-configs/test",
            json={"provider": "groq", "api_key": FAKE_KEY},
            headers=headers,
        )
        assert ok.status_code == 200
        body = ok.json()
        assert body["ok"] is True and body["model"] == "openai/gpt-oss-120b"
        # The probe really went to the configured endpoint with the key.
        assert post.call_args.args[0].startswith("https://api.groq.com/openai/v1/chat/completions")
        assert post.call_args.kwargs["headers"]["Authorization"] == f"Bearer {FAKE_KEY}"
        assert FAKE_KEY not in ok.text

    with patch("httpx.AsyncClient.post", return_value=_mock_openai_response(status=401, text=f"bad key {FAKE_KEY}")):
        failed = client.post(
            f"{API_PREFIX}/llm-configs/test",
            json={"provider": "groq", "api_key": FAKE_KEY},
            headers=headers,
        )
        assert failed.status_code == 200
        assert failed.json()["ok"] is False
        assert failed.json()["status"] == 401
        assert FAKE_KEY not in failed.text  # sanitized even when provider echoes it


def test_connection_test_uses_stored_key_by_id(client):
    token = _register(client, "llm-stored@example.com")
    headers = _auth(token)
    created = client.post(
        f"{API_PREFIX}/llm-configs",
        json={"provider": "groq", "api_key": FAKE_KEY},
        headers=headers,
    ).json()
    with patch("httpx.AsyncClient.post", return_value=_mock_openai_response()) as post:
        result = client.post(
            f"{API_PREFIX}/llm-configs/test",
            json={"config_id": created["id"], "provider": "groq"},
            headers=headers,
        )
        assert result.json()["ok"] is True
        assert post.call_args.kwargs["headers"]["Authorization"] == f"Bearer {FAKE_KEY}"
        assert FAKE_KEY not in result.text


@pytest.mark.asyncio
async def test_generator_uses_user_config_endpoint_and_model():
    config = LlmConfig(
        provider="custom", base_url="https://llm.example.test/v1",
        model="my-model-1", api_key=FAKE_KEY, kind="openai", source="user",
    )
    gen = SuggestionGenerator(config)
    assert gen.is_demo_mode is False
    assert gen.source_kind == "user"
    with patch("httpx.AsyncClient.post", return_value=_mock_openai_response(text="custom reply")) as post:
        reply = await gen._call_gemini("hello")
        assert reply == "custom reply"
        assert post.call_args.args[0] == "https://llm.example.test/v1/chat/completions"
        assert post.call_args.kwargs["json"]["model"] == "my-model-1"


def test_orchestrator_passes_config_through():
    config = resolve_config("groq", None, "openai/gpt-oss-120b", FAKE_KEY, source="user")
    orchestrator = MultiAgentOrchestrator(config)
    assert orchestrator.generator.config.model == "openai/gpt-oss-120b"
    assert orchestrator.generator.config.source == "user"


@pytest.mark.asyncio
async def test_provider_failure_marks_last_call_failed_for_demo_labelling():
    config = resolve_config("groq", None, None, FAKE_KEY, source="user")
    gen = SuggestionGenerator(config)
    assert gen.is_demo_mode is False
    with patch("httpx.AsyncClient.post", return_value=_mock_openai_response(status=500, text="boom")):
        text = await gen.generate_general_review_async("x = 1", [], "python")
    assert "Demo mode" in text  # fallback text is the canned demo text...
    assert gen.last_call_failed is True  # ...and now honestly flaggeable as demo


def test_analyze_uses_saved_user_config(client, monkeypatch):
    """End-to-end: saved BYOK config reaches the analysis pipeline."""
    token = _register(client, "llm-e2e@example.com")
    headers = _auth(token)
    created = client.post(
        f"{API_PREFIX}/llm-configs",
        json={"provider": "groq", "api_key": FAKE_KEY, "model": "openai/gpt-oss-120b"},
        headers=headers,
    )
    assert created.status_code == 201

    seen: dict[str, str] = {}

    async def fake_run(self, code, language):
        seen["model"] = self.generator.config.model
        seen["source"] = self.generator.config.source
        return []

    async def fake_overview(self, code, issues, language):
        seen["overview_source"] = self.source_kind
        return "Real overview from the user's model."

    monkeypatch.setattr(MultiAgentOrchestrator, "run_parallel_analysis", fake_run)
    monkeypatch.setattr(SuggestionGenerator, "generate_general_review_async", fake_overview)

    response = client.post(
        f"{API_PREFIX}/review/analyze",
        json={
            "code": "import sqlite3\n\ndef find(conn, uid):\n    return conn.execute(f\"SELECT '{uid}'\")\n",
            "language": "python",
            "file_path": "x.py",
        },
        headers=headers,
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["llm_source"] == "user"
    assert seen["model"] == "openai/gpt-oss-120b"
    assert seen["source"] == "user"
    assert seen["overview_source"] == "user"
    assert FAKE_KEY not in response.text
    overview_finding = next(i for i in body["issues"] if i["rule_id"] == "ai_overview")
    assert overview_finding["source"] == "ai"  # real model output, not demo
