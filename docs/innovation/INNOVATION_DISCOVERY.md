# Innovation Discovery — IntelliReview

Source-level baseline for the innovation mission. Full idea list:
`IDEA_CATALOG.md`.

## What the repository actually is

A FastAPI backend plus React/TypeScript SPA for AI-assisted code review,
packaged for Hugging Face Spaces. It combines deterministic scanners (regex,
Python AST, lightweight language parsers), an LLM review layer (Groq Llama 3.3
70B by default, Gemini alternate) with a labelled mock fallback, YAML custom
rules, feedback-driven severity calibration, JWT/API-key auth, project
tenancy, Prometheus metrics and a Monaco-based review workspace.

Target users: individual developers and small teams reviewing snippets or
files; CLI/CI users via API keys. There is no team/org/RBAC model.

## Current capabilities (verified in code)

- Auth: register/login/refresh, access-vs-refresh token separation, hashed API
  keys, rate limits.
- Projects with a markdown "analysis plan" that drives severity overrides.
- `POST /review/analyze`: size caps, ownership check, complexity/duplication/
  security/quality scanners, custom rules, multi-agent LLM review, severity
  calibration, normalized LLM findings, AI overview and optional auto-fix.
- Rules Studio: YAML sandbox evaluation and per-project rules.
- Feedback (accept/reject/better-fix/ignore) feeding `PatternLearner`.
- Metrics, scan history, research endpoints, API keys, password change.
- Frontend pages: dashboard, projects, upload, review, rules studio, metrics,
  research, history, profile.

## Limitations and unfinished functionality

- Celery tasks exist but nothing enqueues them; analysis runs inline with up to
  four LLM calls in the request path.
- The AST parsers are used only by tests; live analysis is regex/heuristic.
- Research endpoints return partly synthetic data (threshold sweep formula,
  hardcoded heatmap fallback, hardcoded confidence and steps).
- Several frontend/backend contract mismatches (auto-fix shape, API-key prefix,
  history hydration, GitHub mock login).
- No Alembic migrations (`create_all` only), no pagination, CORS default `*`.
- No repo-wide analysis of any kind; the unit is a snippet or file.
- No frontend tests and no ESLint dependency despite a lint script.

## Strengths to build on

- Hybrid deterministic + AI pipeline with graceful LLM degradation.
- The feedback → severity calibration loop is a real differentiator.
- Custom YAML rule engine.
- Security hardening and tenancy on every query.
- 60 passing backend tests and a clean SPA shell.

## Where innovation plugs in

- New analysis package: `backend/repo_intel/` (as added).
- Routes: `backend/api/routes.py` (single router) and `backend/api/schemas.py`.
- Frontend: `frontend/src/pages/`, `frontend/src/main.tsx` route table and sidebar.
- LLM layer: `backend/ml_models/generators/suggestion_generator.py` and
  `backend/ml_models/agents/parallel_agents.py`.
- Workers: `backend/api/tasks.py` (currently unwired).
