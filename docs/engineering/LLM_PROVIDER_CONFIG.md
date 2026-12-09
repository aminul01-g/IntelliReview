# Custom LLM Provider Configuration (BYOK)

Users can save their own LLM provider configurations under
**Account & CLI → LLM Providers** and have them used by every AI-powered
feature (parallel review agents, overview, auto-fix, better-fix,
hypothesize-fix, and the background pipeline) without any code changes.

## Providers

| Preset | Wire shape | Default base URL | Default model | Key |
|---|---|---|---|---|
| Groq | OpenAI-compatible | `https://api.groq.com/openai/v1` | `openai/gpt-oss-120b` | required |
| OpenAI | OpenAI-compatible | `https://api.openai.com/v1` | `gpt-4o-mini` | required |
| Google Gemini | Gemini `generateContent` | `https://generativelanguage.googleapis.com/v1beta` | `gemini-pro` | required |
| OpenRouter | OpenAI-compatible | `https://openrouter.ai/api/v1` | `openai/gpt-4o-mini` | required |
| Ollama (local) | OpenAI-compatible | `http://localhost:11434/v1` | `llama3.1` | none |
| Custom | OpenAI-compatible | *(required)* | *(required)* | optional |

Base URL and model are editable per configuration. Plain `http` base URLs
are accepted only for loopback hosts (local model servers); cloud metadata
hosts and credential-bearing URLs are rejected.

## Resolution order (per request)

1. The requesting user's **default** saved configuration.
2. The server environment (`LLM_PROVIDER` + `GROQ_*` / `GOOGLE_*`) —
   unchanged backward-compatible behaviour.
3. Labelled demo mode (canned text, `source=demo`, confidence 0).

Analysis responses carry `llm_source` (`user` / `environment` / `demo`) so
it's always visible which configuration produced AI findings. If a
configured provider *fails*, substituted demo text is labelled `demo`
(`last_call_failed`), never presented as a real model result.

## Security model

- Keys are encrypted at rest with Fernet under a key derived from
  `LLM_CONFIG_ENCRYPTION_KEY` (falls back to `SECRET_KEY`). **Rotating that
  secret makes saved keys undecryptable** — the service then ignores the
  config and the UI mask disappears; re-enter the key. Keep the secret stable.
- No endpoint ever returns key material: responses expose `has_api_key`
  and a last-4 mask (`••••MnkO`-style) only. Error details are sanitized
  (the key is stripped even if a provider echoes it), and keys are never logged.
- Configurations are owner-scoped on every query. Connection tests are
  rate-limited like other analysis endpoints.
- Residual risk (documented): base-URL validation is syntactic — it does
  not resolve DNS, so a hostile hostname rebinding to internal addresses is
  not defended against. BYOK endpoints are the user's own choice; on a
  multi-tenant deployment, consider restricting outbound traffic by egress policy.

## API

| Endpoint | Purpose |
|---|---|
| `GET /api/v1/llm-configs` | List own configs (masked) |
| `POST /api/v1/llm-configs` | Create (first or `make_default` becomes default) |
| `PUT /api/v1/llm-configs/{id}` | Update; blank key keeps stored key, `clear_api_key` removes it |
| `DELETE /api/v1/llm-configs/{id}` | Delete (next config promoted to default) |
| `POST /api/v1/llm-configs/{id}/default` | Set default |
| `POST /api/v1/llm-configs/test` | Live probe before saving (`ok`, sanitized `error`, `latency_ms`); pass `config_id` + no key to test the stored key |

## Live verification (2026-12-10)

Exercised against the real Groq API from the running local server: config
saved via API (masked `••••`last4, ciphertext-only in DB verified), stored-key
connection test `ok=true`, and a real analysis returning `llm_source=user`
with genuine AI agent findings. Two live-discovered fixes shipped with this
feature: the Groq preset default moved off the decommissioned
`llama-3.3-70b-versatile` (404 `model_not_found`) to `openai/gpt-oss-120b`,
and the connection-test probe budget was raised 5 → 512 tokens because
reasoning models return empty content under tiny budgets.
