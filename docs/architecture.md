# IntelliReview Architecture (as built)

This replaces an earlier aspirational version of this document (webhooks,
pgvector, MCP, WebSocket live progress — none of which exist in the code).
For the forward-looking design see `docs/engineering/TARGET_ARCHITECTURE.md`.

## System

- **Frontend:** React 18 + Vite SPA (`frontend/`), served by FastAPI from
  `frontend/dist` in the single-image deployment, or by nginx in the split
  compose topology (SPA fallback + `/api/v1/` proxy in `frontend/nginx.conf`).
- **Backend:** FastAPI app (`backend/api/main.py`) with routers in
  `backend/api/routes.py`; SQLAlchemy 2.0 async (`backend/api/database.py`,
  `backend/api/models.py`); SQLite by default, PostgreSQL via `DATABASE_URL`.
- **Snippet analysis:** `POST /review/analyze` — regex/AST scanners
  (`backend/analyzer/detectors/scanners.py`) → project custom YAML rules
  (`backend/analyzer/rules/custom_rules.py`, time-budgeted, off-loop) →
  LLM agents (`backend/ml_models/agents/parallel_agents.py`, three prompted
  calls via `asyncio.gather` — no LangGraph) → normalize → dedupe by evidence
  tier → per-user calibration (`backend/analyzer/feedback/severity_orchestrator.py`)
  → persist `Analysis` row → `AnalysisResponse` with `source`-stamped findings.
- **Repository intelligence:** `POST /repo-intel/analyze` —
  `backend/repo_intel/` builds a Python-AST / JS-regex import graph and
  computes impact, architecture findings and debt deterministically.
  No LLM, no persistence.
- **LLM providers:** `SuggestionGenerator` dispatches to Groq or Gemini by
  `LLM_PROVIDER`; without a key it returns explicitly-labelled demo text and
  callers stamp `source="demo"`. Secrets are redacted and code delimited as
  untrusted data before egress.
- **Async:** Celery app + tasks exist (`backend/api/celery_app.py`,
  `backend/api/tasks.py`) but **no route enqueues them yet**; LLM calls run
  in the request path. Documented limitation, with trigger in target architecture.

## Data model (summary)

`User` (email identity, `is_active` enforced) · `Project` (owner-scoped) ·
`Analysis` (code snapshot, findings JSON incl. `source`, metrics JSON) ·
`Feedback` (per-user rule telemetry) · `IgnoredRule` · `CustomRule` ·
`ApiKey` (SHA-256 hashed) · `AuditLog`.
No migrations framework yet: tables are created with `create_all` at startup.

## Trust boundaries

Untrusted: submitted code, YAML rules, LLM output, feedback. Validation at
entry: size caps, path safety (repo-intel), regex time budgets (custom
rules), finding normalization + line-range checks (AI), per-user scoping
(telemetry, history, projects). Submitted code is parsed, never executed.
