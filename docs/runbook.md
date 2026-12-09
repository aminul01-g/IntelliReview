# IntelliReview Operations Runbook

> Rewritten 2026-12-09 to match the verified codebase. An earlier version
> described Kubernetes, MongoDB, a `/health/ready` endpoint, and a Redis
> queue-status API — none of which exist in this project. If a procedure
> below contradicts something you remember, trust this file and the code.

## Verified topology

| Deployment | Shape | Notes |
|---|---|---|
| Hugging Face Spaces (root `Dockerfile`) | One container, FastAPI on `:7860` serving the built SPA from `frontend/dist` | SQLite database file; LLM runs in labelled demo mode unless a provider key is set |
| `docker-compose.prod.yml` | Postgres 15 · Redis 7 · backend (`:8000`) · worker · nginx frontend (`:80`, SPA + `/api` proxy) | Requires `SECRET_KEY` and `DATABASE_PASSWORD` (compose refuses to start without them) |
| `docker-compose.yml` (legacy) | Older multi-service file | Also guarded by `:?` secret checks; prefer the prod file for new deployments |

There is **no Kubernetes deployment, no MongoDB usage** (optional settings
fields exist but nothing connects to Mongo), and **no Alembic migrations**:
tables are created additively at startup with `Base.metadata.create_all`
(`backend/api/main.py` lifespan). Schema *changes* to existing tables are
therefore not handled automatically — back up before deploying model changes.

## Health and metrics (what they actually tell you)

- `GET /health` returns `{"status": "healthy"}`. It is a **liveness** check
  only — it does not ping the database or Redis. A green `/health` with a
  broken database is possible; check logs/queries before declaring readiness.
- `GET /metrics` (Prometheus instrumentation) and `/docs` are **public by
  default** in the current deployment. This is a documented known
  limitation, not a feature: put the service behind a proxy that restricts
  these paths if that matters for your deployment.
- There is no `/health/ready` and no queue-status endpoint.

## Startup failures

**`SECRET_KEY must be at least 32 characters` / placeholder rejection.**
By design (`backend/config/settings.py`): the app refuses to start without
a real secret. Generate one:
`python -c "import secrets; print(secrets.token_urlsafe(32))"` and set it
in `.env` (never commit `.env`). Compose files additionally require
`DATABASE_PASSWORD` (prod) and the legacy file requires
`POSTGRES_PASSWORD`/`MONGO_PASSWORD` to be present to even interpolate.

**Frontend not served (`Running in API-only mode` at `/`).** The SPA is
only mounted when `frontend/dist` exists. Build it first:
`cd frontend && npm ci && npm run build`, or use the Docker images, which
build the frontend during image construction. API-only mode is a valid
headless configuration, not an error.

**Database unavailable at startup.** The lifespan logs the failure and
continues ("startup must continue even if the DB is unavailable"), so the
process can look alive while every DB-backed route fails. Check for that
log line; verify `DATABASE_URL` (SQLite default:
`sqlite+aiosqlite:///./intellireview.db`) and, for Postgres, that
`postgresql://` URLs are rewritten to `postgresql+asyncpg://` by
`backend/api/database.py`.

## Database backup and restore

- **SQLite (Spaces/demo):** stop the service and copy the `.db` file (plus
  any `-wal`/`-shm` sidecars). Restore by placing the file back before
  startup; `create_all` adds any missing tables additively.
- **Postgres (prod compose):** use `pg_dump` against the `postgres`
  service into the `postgres_data` volume's host backup location, e.g.
  `docker compose -f docker-compose.prod.yml exec postgres pg_dump -U postgres intellireview > backup.sql`.
  Restore with `psql` into a fresh database. Test restores — an untested
  backup is a hope, not a backup.
- There is no automated backup scheduling in this repo; scheduling it is
  an operator responsibility.

## Redis and the Celery worker (current truth)

Redis is **optional**. `backend/api/celery_app.py` catches broker/init
failures and falls back to in-process `BackgroundTasks`. Two facts worth
knowing before debugging "stuck tasks":

1. The only Celery task (`process_upload_task` in `backend/api/tasks.py`)
   is **not enqueued by any route today** — no `.delay()` callers exist.
   The `worker` container in prod compose is therefore idle by design of
   the current code, not wedged.
2. Snippet review (`POST /api/v1/review/analyze` family) runs
   **synchronously in the request path**, including LLM calls when a
   provider key is configured. Worst-case latency is bounded by provider
   timeouts (~90 s); there is no queue to drain and no task to revoke.
   Slow reviews are a provider/latency issue, not a worker issue.

If a future change wires routes to Celery, update this section in the
same commit.

## LLM provider problems

- **No key configured:** the AI layer runs in labelled demo mode
  (`source=demo`, confidence 0). Deterministic, heuristic, repo-intel,
  diff, and git-history results are unaffected. This is expected
  behaviour, not an outage.
- **Provider errors/timeouts:** AI audit failures are caught and logged;
  deterministic findings still return. Check `LLM_PROVIDER`
  (`groq` default, or `google`) and the corresponding `*_API_KEY`.
- **Slow responses:** see "Redis and the Celery worker" above — the call
  is in-request. Rate limits on AI-adjacent endpoints are enforced by
  SlowAPI (`backend/api/limiter.py`); `429` responses are expected
  backpressure, not faults.

## Secret rotation

1. Generate a new `SECRET_KEY` (command above). Note: rotating it
   invalidates existing JWTs/API-key hashes signed with it — users must
   sign in again.
2. Rotate provider keys (`GROQ_API_KEY` / `GOOGLE_API_KEY`) in the
   provider console, update `.env`/hosting secrets, restart.
3. Update `DATABASE_PASSWORD` in both the database service environment
   and every client (`DATABASE_URL`) — on Postgres the password lives in
   the volume-initialised cluster, so changing it requires
   `ALTER USER postgres PASSWORD ...` inside Postgres as well as the
   env change; restart services afterwards.
4. Never commit `.env`; `.dockerignore` excludes it from images.

## General troubleshooting

| Symptom | First checks |
|---|---|
| App won't start, validation error naming `SECRET_KEY` | `.env` present? ≥32 chars, no placeholder fragments (`backend/config/settings.py`) |
| `/` returns JSON "API-only mode" | `frontend/dist` missing — build frontend or use Docker |
| Register/login 500s but `/health` green | DB unreachable (startup log line above); liveness ≠ readiness |
| AI findings absent, demo badge shown | No provider key set — expected demo mode |
| Review request takes ~a minute | In-request LLM call at provider timeout; not a queue backlog |
| `429` on an endpoint | SlowAPI rate limit (auth/analysis/input limits differ per route) |
| Diff review verdict `warn`, "nothing was verified" | Input had no parseable hunks — see `docs/engineering/CONTINUATION_REPORT.md` |
| Compose: "required variable ... is missing" | Set the `:?`-guarded secrets named in the error |

## Verified guarantees and non-guarantees

This runbook claims only what was verified against the code on
2026-12-09. Deployment image *builds* could not be executed in the
authoring environment (no Docker daemon); `docker compose config -q`
validates both compose files when the required secrets are set. Nothing
here is a security certification.
