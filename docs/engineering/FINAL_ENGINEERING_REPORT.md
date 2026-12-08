# IntelliReview — Final Engineering Report

**Mission branch:** `mission/intellireview-master` (8 commits over `38727b5`; `origin/main` untouched, nothing pushed)
**Baseline:** `docs/engineering/INITIAL_DISCOVERY_REPORT.md` (87 tests, ruff 3 errors, frontend built)

## Original state (summary)
A substantial FastAPI + React code-review app whose prior hardening round had
fixed the worst P0s, but whose live analysis path did not match its
documentation: AST parsers dead in production, provenance erased between
deterministic/AI/demo findings, user regex able to hang workers, feedback
telemetry global across users, fabricated analytics in the UI, a fake
GitHub login button, and a production compose topology that could not serve
the SPA. Full evidence in the discovery report.

## What was implemented (by slice)

**Safety (`c29bdf1`)** — Custom-rule regex moved to the `regex` module with
per-rule 2s budget + pattern cap, executed off the event loop (authenticated
ReDoS closed). `PatternLearner` scoped per user (was global: any user could
suppress a rule for everyone; stats also refetched per finding). Findings
normalized *before* calibration; confidence clamped, AI capped. Rate limits
on better-fix / hypothesize-fix / rules-evaluate / change-password.
`is_active` enforced. History returns `original_code`+`metrics` with capped
limit. Demo output machine-labelled (`source=demo`, confidence 0); fabricated
heatmap fallback rows deleted. AI prompts: secret redaction, untrusted-code
delimiting + injection guard, AI line-range validation.

**Engine (`4bed9d9`)** — Language-aware security patterns (JS eval/Function/
innerHTML/template-SQL; Java Runtime.exec/ScriptEngine/execute-concat/
ObjectInputStream/weak-digest; C/C++ strcpy family/system). Python AST tier:
eval/exec, pickle, `subprocess(shell=True)` stamped `deterministic`;
syntax errors (Python + JS via esprima, live at last) reported as findings
instead of silently skipping checks. Complexity cognitive heuristic fixed
(indent/brace depth). Tier-aware dedup added later in eval slice.

**Deployment (`1123c72`)** — `frontend/nginx.conf` (SPA fallback + `/api`
proxy) wired into `Dockerfile.frontend`; worker `SECRET_KEY` (was
crash-looping); `:?` secret guards in both composes; legacy compose port
7860/DATABASE_URL/bind-mount fixes; CI builds the root HF image and passes
env to compose-config. `docker compose config -q` validated for both files;
image builds not run (no Docker daemon in this environment — CI will).

**Frontend (`5e188dd`)** — Real GitHub OAuth redirect + callback with state
verification (config-gated; fabricated mock code deleted; dead
forgot-password link made honestly disabled). All fabricated analytics
removed: Dashboard trend/deltas, Metrics sprint chart, Research learned
weights/footers are now computed from real API data or honest empty states.
History→Review hydration loads the scanned code. Monaco markers re-apply
after mount and follow the app theme. Findings show provenance badges.
Mobile-collapsible sidebar, valid Tailwind shades, declared ESLint +
config (0 errors, 50 tracked warnings).

**Evaluation (`dd58860`)** — Labelled 10-case corpus with exact-match
scoring per tier. It immediately caught a pickle double-fire (heuristic +
deterministic), fixed by pattern removal + tier-ranked dedup. Final:
deterministic and heuristic tiers both P=R=F1=1.000 **on this small
author-built smoke corpus** — explicitly not a generalisation claim.
AI tier unevaluated (no provider key; demo output excluded from scoring).

**Docs** — README, `docs/architecture.md`, `docs/security.md` rewritten to
match verified behaviour; research + target architecture recorded;
`docs/runbook.md` still contains pre-existing aspirational content
(Kubernetes/MongoDB) — flagged, not rewritten (see limitations).

## Testing
- Backend: **102 passed** (87 baseline + 15 new: mission-safety ×8, engine
  slice-C ×7). Ruff: clean. Frontend: `npm run build` ✓, `npm run lint` ✓
  (0 errors / 50 warnings). No frontend test suite exists.
- Live smoke (TestClient, temp DB): register → analyze JS `eval` detected
  (CWE-95 heuristic, line 1), Python `pickle.loads` single deterministic
  finding, demo overview labelled `source=demo`.
- Evidence: `evidence/pytest-final.txt`, `evidence/ruff-final.txt`,
  `evidence/evaluation-summary.txt`, `evaluation/results.json`.

## Deployment status
Compose files validated (`docker compose config -q`). Docker builds could
not be executed here (daemon unavailable); CI now builds backend, frontend
and root images. No deployment was performed or claimed; HF Spaces secret
requirements are documented in README. To ship: set repo secrets, push
branch, merge to main per your workflow.

## Known limitations (unchanged or partially addressed)
- LLM calls still in request path (Celery unwired) — ~90s worst case at
  provider timeouts; trigger for async work documented in target architecture.
- TS/JSX/Java/C++ heuristic-only; no taint confirmation of vulnerabilities.
- No Alembic migrations; `create_all` startup. Tokens in `localStorage`.
- Docker images run as root; `/metrics` + `/docs` public by default.
- `docs/runbook.md` stale (pre-existing); frontend a11y partial (labels on
  key controls added, full pass not done); AI quality unmeasured without a key.
- Branch is local only — not pushed (awaiting your instruction).

## Scores
See `docs/engineering/FINAL_ENGINEERING_ASSESSMENT.md` (0–5, initial vs final
with evidence). No dimension is scored 5.
