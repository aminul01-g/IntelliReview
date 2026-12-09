# IntelliReview Security Model (as built)

Replaces an earlier version that claimed RBAC, webhook verification,
Kubernetes secrets and audit-log retention — none of which exist as stated.
Verified behaviour at HEAD (branch `mission/intellireview-master`):

## Authentication & authorisation
- Email/password (bcrypt), JWT access tokens (`type=access`, refresh tokens
  rejected as access) + rotating refresh tokens (old refresh tokens are not
  revoked server-side — stateless JWT limitation, documented).
- GitHub OAuth: real code exchange, fails closed (503) when client
  credentials are unset; frontend uses a redirect + state-nonce callback and
  only shows the button as enabled when `VITE_GITHUB_CLIENT_ID` is set.
- API keys shown once, stored SHA-256 hashed; revocation by deletion.
- `is_active` is enforced on JWT, API-key and refresh paths.
- Tenancy: every owner-scoped route filters by `current_user.id`;
  feedback telemetry (demotion/ignore + deduced-patterns stats) is per-user.

## Input handling
- Submitted code is parsed (Python `ast`, esprima for JS syntax), never executed.
- Size caps: analysis 1 MiB / 10k lines; repo-intel 60 files, ≤400 KB/file,
  ≤2 MB total, traversal/absolute/binary rejection.
- Custom YAML rules: `yaml.safe_load`; regex via the `regex` module with a
  per-rule 2s wall-clock budget + 1000-char pattern cap, run off the event
  loop (ReDoS-bounded, not ReDoS-proof against all patterns).
- SPA static serving resolves paths with `realpath` + prefix checks
  (traversal-proof, incl. symlink escapes).

## AI boundary
- Credential-shaped values are redacted before any provider call.
- Code is fenced as untrusted data with an explicit data-not-instructions
  guard (defence in depth against prompt injection, not a guarantee).
- LLM output is untrusted: normalized/coerced, confidence-clamped,
  line ranges validated against the submitted code, deduped against
  deterministic evidence, and stamped `source=ai` (or `demo`).
- Remaining risk to know: provider sees the (redacted) source by design;
  Gemini keys travel in the request URL (provider API shape); no output
  is a security proof — heuristic findings are pattern matches.

## Configuration & deployment
- `SECRET_KEY`: required, ≥32 chars, placeholder fragments rejected at
  startup. Compose files use `${VAR:?…}` guards for secrets.
- Rate limits: auth 10/min, analysis/LLM endpoints 20/min (IP-based,
  in-memory per process — shared bucket behind a proxy unless proxy
  headers are honoured by the deployment).
- Public by default: `/health`, Prometheus `/metrics`, FastAPI `/docs`.
  Restrict at your proxy if that matters for your deployment.
- Containers run as root; TLS is terminated in front (nginx config is HTTP).
  No Alembic migrations yet — schema changes require care on existing DBs.

## Reporting
Found a vulnerability? Open a private security advisory on the GitHub
repository rather than a public issue.
