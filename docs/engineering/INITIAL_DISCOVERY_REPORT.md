# IntelliReview — Initial Discovery Report (Phase Zero)

**Date:** 2026-12-08
**Branch:** `mission/intellireview-master` (from `38727b5`, itself 2 ahead of `origin/main`)
**Method:** full source read + three independent read-only audits (analysis/AI engine, security/deployment, frontend/tests/docs) + empirical baseline runs recorded below. No code was modified before this baseline was recorded.

## 1. Verified baseline (recorded before any fix)

| Check | Result at HEAD `38727b5` |
|---|---|
| Backend tests (`.venv`, Python 3.12.13) | **87 passed** in 4.95s |
| Ruff (`ruff check .`) | **3 errors**, all UP037 (quoted return annotations in `backend/repo_intel/graph.py:171` + 2 similar) — trivially fixable |
| Frontend `npm ci && npm run build` | **Succeeds** (`tsc` + vite); one chunk-size warning (794 kB JS) |
| Live smoke (TestClient + temp SQLite, lifespan on) | Register 201 → analyze 200. Python CWE-798 detected. **JS `eval()`/template-SQL not detected.** Mock AI overview inserted as normal finding with default confidence 0.5 |
| Git state at discovery | Clean tree on `mission/transformation`, 2 ahead / 0 behind `origin/main`, remote correct |

Prior transformation reports claimed "60 tests" — superseded: the repo-intel round brought the suite to 87.

## 2. Original architecture (as built, not as documented)

- **Backend:** FastAPI + SQLAlchemy 2.0 async (`backend/api/`), Pydantic v2 schemas (`backend/api/schemas.py`), JWT + API-key auth (`backend/api/auth.py`), SlowAPI rate limiting (`backend/api/limiter.py`), SQLite default / Postgres optional.
- **Snippet analysis pipeline** (`POST /review/analyze`, `routes.py:368-521`): regex/keyword scanners → project custom YAML rules → parallel LLM agents (3 prompted calls via `asyncio.gather`, **not** LangGraph as claimed) → severity calibration → normalization → AI overview inserted as a finding → AI auto-fix for critical/high. All LLM calls run **in the request path** (worst case ~90s of provider timeouts).
- **Repository intelligence** (`POST /repo-intel/analyze`, `backend/repo_intel/`): genuinely deterministic, explainable subsystem (import graph via Python `ast` + JS regex, Tarjan SCC, impact risk factors, debt scoring with factor strings). Well tested (25 tests in `test_repo_intel.py`). **But siloed**: never feeds context into snippet analysis, no persistence.
- **Celery** (`backend/api/tasks.py`): complete-looking async pipeline with **zero producer call sites** — dead infrastructure. The documented BackgroundTasks fallback does not exist in code.
- **Frontend:** React 18 + Vite + TS + Tailwind, 11 pages, Monaco editor, axios with refresh interceptor.
- **Deployment:** root `Dockerfile` is the real HF Spaces image (port 7860, SPA served by FastAPI). Split compose topology is broken as wired (see §6).

`docs/architecture.md` describes webhooks, pgvector embeddings, MCP server and PR comments — **none of these exist in the live system**. Documentation drift is itself a finding (P2).

## 3. Verified working features

- Auth: register/login/refresh with typed tokens, real GitHub OAuth (fails closed 503 when unconfigured), API keys (SHA-256 hashed at rest, shown once).
- Tenancy on auditable routes: projects, custom rules, analyze, feedback, ignore-pattern, history, api-keys all scope by `user_id` (prior P0 IDORs verified fixed).
- SPA path traversal fixed (`resolve_within`, `realpath` + prefix check, `main.py:117-148`).
- `SECRET_KEY`: no default, placeholder-fragment blocklist, fail-closed at import.
- Deterministic snippet scanners run first and survive AI failure (try/except around agents/overview/auto-fix).
- Malformed LLM findings normalized before `Issue` validation (with ordering caveat, §5 P1-4).
- Repo-intel endpoint end-to-end (graph, cycles, impact, debt) with auth + rate limit.
- Custom YAML rules: flat and list schemas accepted; invalid YAML/regex ignored per-rule.
- Feedback loop mechanics (accept/reject/ignore, severity demotion) function — but scoped globally, see P1.

## 4. Language support — actual vs claimed

| Language | README claim | Reality in live pipeline |
|---|---|---|
| Python | AST | Regex scanners + `ast.parse` for exactly 2 checks (assert, mktemp) in `SecurityScanner`. `PythonParser` class never called live. |
| JavaScript/TypeScript | esprima | **No parser live.** esprima (in `requirements.txt:32`) used only by tests, and `parseScript` can't handle TS/JSX anyway. Same text scanners. |
| Java | regex structural | **No live parser.** `JavaParser` regex extraction exists but is dead outside tests. |
| C++ | regex structural | **No live parser.** `CppParser` dead outside tests. |

Empirical: JS `eval(userInput)` and template-literal SQL produce **zero** security findings (patterns are Python-shaped, e.g. CWE-78 requires literal `shell=True`).

## 5. Findings by severity

### P0 — must fix before any new features
_None open at HEAD._ Prior P0s (SPA traversal, forgeable secret defaults, mock OAuth login-bypass, refresh-as-access, unauthenticated rules-evaluate, cross-tenant IDOR, malformed-LLM 500s) are verified fixed, subject to the residuals below escalating.

### P1 — major
1. **Authenticated ReDoS + event-loop block.** `CustomRuleEngine.evaluate` runs user regex via `re.search` per line with no timeout (`custom_rules.py:74`); called synchronously inside async handlers in both `/rules-studio/evaluate` and `/review/analyze` custom-rule pass. Any authenticated user can hang a worker indefinitely. No rate limit on evaluate.
2. **Cross-tenant feedback poisoning.** `PatternLearner.get_rule_statistics` (`pattern_learner.py:19`) loads **all** users' `Feedback`; ≥3 rejects demote / ≥5 ignore a rule **globally** for everyone. Also refetches the whole table per finding (O(findings×feedback)). `/research/deduced-patterns` leaks the same global stats to any authenticated user.
3. **Provenance erasure.** Deterministic, heuristic, AI and canned-demo findings merge into one list with no `source` field (`schemas.py:107-117` has none). AI "category" is dropped by the response schema; AI type namespace collides with deterministic CWE types; LLM-supplied IDs preserved; **no deduplication** (same CWE+line double-counted). Demo-mode overview/auto-fix/better-fix present as real results (canned Python for any language; hardcoded confidence 0.85 on hypotheses). A consumer cannot tell verified evidence from model assertion or demo text.
4. **Validation-order flaw.** Calibration (assumes string severity/message, `severity_orchestrator.py:63,72,79`) runs **before** `normalize_finding` (`routes.py:452-459`); unvalidated LLM `confidence`/`id` survive into `Issue(**i)`. A non-string LLM severity still 500s the analysis.
5. **Prod deployment broken as wired.** `docker-compose.prod.yml` has no nginx `/api` proxy or SPA fallback (frontend image ships default nginx); worker service lacks `SECRET_KEY` → crash-loops (`settings.py:25` requires it at import); legacy compose publishes `8000:8000` for an image listening on 7860 and never sets `DATABASE_URL` (silently SQLite). CI `docker compose config` step likely fails without injected `SECRET_KEY`; root HF Dockerfile never built in CI.
6. **Prompt injection + secret exfiltration to provider.** User code interpolated raw (unescaped fences) into prompts; Gemini "system" instruction is a user-role message; no "treat code as data" instruction; no secret redaction before sending the file (including just-flagged hardcoded secrets) to external LLMs. Injected instructions can fabricate critical findings that merge indistinguishably (see P1-3).
7. **Dead claimed infrastructure.** Celery pipeline unwired (no producer); "LangGraph agents" are 3 `asyncio.gather` calls (no LangGraph import); parsers (Python/JS/Java/C++) dead in live path; HF provider config dead. README/architecture docs claim all of these as live.

### P2 — important
- No Alembic migrations; `create_all` only + fail-open DB init (app serves, then 500s per request). Silent schema drift on upgrade.
- Rate-limit gaps: `change-password`, `better-fix`, `hypothesize-fix`, `rules-studio/evaluate`, all writes. IP-only in-memory limiter; behind nginx all users share the proxy IP bucket (no `--proxy-headers`); `RATE_LIMIT_*` settings are dead config.
- `User.is_active` never enforced (login/refresh/`get_current_user` ignore it). No token revocation; refresh rotation doesn't invalidate old tokens. Login timing oracle (bcrypt only when user exists). Concurrent duplicate register → generic 500.
- No request-body size middleware; analyze checks size only after full JSON parse; nginx cap is 50M (50× app cap).
- Complexity metrics are keyword counts (strings/comments counted); cognitive complexity heuristic's nesting only ever grows in Python; one number duplicated into 3 fields. Duplication detector: exact-window only, blank-line runs match, duplicate IDs for 3-copy blocks.
- Regex security rules fire inside comments/strings; confidences hardcoded 0.8–1.0; CWE-611 fires on mere import mention. `except Exception as e:` evades the quality detector substring.
- AI overview generated **without the code** (language + 5 messages) yet presented as the file's executive review. Auto-fix diffs never parsed/validated. Gemini API key sent in URL query string.
- `/metrics` (Prometheus) and `/docs` public. `CORS_ORIGINS=["*"]` default with credentials allowed. `User.github_token` plaintext column (unused). Containers run as root; root Dockerfile `chmod 777`.
- Repo-intel: JS debt complexity counts any `?`; `impact.py` unknown-path penalty unreachable when all changed paths unknown (early return score 0); `god_module` untested; Java/C++ files contribute no edges (documented limitation, honest).
### Frontend findings (dedicated audit)

**P1 — broken or dishonest UI:**
- **Fake GitHub login:** `Login.tsx:36-37` fabricates `'gh_code_mock_auth_'+Math.random()` and posts it to the (real) backend OAuth endpoint — the comment admits "Mock authorization code". No OAuth redirect or callback route exists. GitHub sign-in as presented cannot work.
- **Fake analytics on three pages:** Dashboard hardcodes `+2.4%`/`-12.8%` deltas and invents Scan1–5 trend values when history is short; MetricsDashboard's "Complexity vs Quality Ratio" chart is a fully hardcoded Sprint 1–5 array; ResearchDashboard hardcodes `98%/95%/85%` learned weights, `98.4%` model-match footer, and fabricates sweep points on empty data. No demo disclaimers.
- **History→Review hydration broken:** opening a scan loads its issues but never the original code (history API doesn't return `original_code`), so findings render against the hardcoded sample snippet.
- **Monaco markers mount-only:** `MonacoEditor.tsx:37-51` applies markers only in `onMount`; post-analysis markers never appear. No diff view exists anywhere despite README claims.

**P2:** "Forgot password?" is a dead `<a href="#">`; threshold slider on Research persists nothing; confidence hidden when 0 and unclamped (`8500%` possible); no source/deterministic-vs-AI labelling except `ai_overview`; demo-mode output unlabelled in UI; tokens in `localStorage` (acknowledged XSS trade-off, documented); refresh interceptor has no single-flight; Monaco always `vs-dark` regardless of theme; sidebar never collapses on mobile; 76 uses of non-existent Tailwind slate shades (silently no-op); zero `aria-label`, labels not associated via `htmlFor`; no frontend tests and ESLint script without config/dependency; `@tanstack/react-query` declared but unused.

RepoIntelligence page is the cleanest: no dead controls, honest deterministic labelling, risk factors shown (though per-file debt factors are fetched but never rendered).

### P3 — enhancements
- No per-function complexity findings (file-level only despite README implying more).
- No PR/diff-aware review endpoint (designed in `docs/innovation/INNOVATION_ARCHITECTURE.md` I02, not built).
- No taint/dataflow analysis (designed I05, not built) — security findings are pattern matches, must never be labelled confirmed vulnerabilities.

## 6. Testing status

- Backend: 87 passing (auth, scanners/parsers, orchestrator, pattern learner, custom rules, suggestion generator, security fixes, repo-intel, routes). No tests for `parallel_agents`, `tasks`/Celery, frontend (no runner; `lint` script references eslint plugins that are in devDeps but no eslint config was verified — see frontend audit).
- No evaluation dataset: zero measured precision/recall for any engine. `threshold-sweep` research endpoint operates on synthetic data.
- CI: gitleaks + ruff + pytest matrix + Docker build (backend/frontend only) + compose config (likely failing, §5 P1-5). Deploy job is an echo stub.

## 7. Security posture summary

Prior hardening round is real and verified. The remaining attack surface is: authenticated-user abuse (ReDoS, LLM cost amplification via un-rate-limited better-fix/hypothesize, global feedback poisoning), untrusted-code handling (prompt injection, secret egress to providers), and deployment wiring (broken prod compose, public metrics/docs, root containers). Submitted source is never executed by the snippet/repo-intel paths (verified: parsing only), which is the correct baseline to preserve.

## 8. Recommended improvement sequence (post-discovery)

1. **Safety slice:** ReDoS bounds (regex timeout/size/pattern caps) + rate limits on expensive endpoints; scope `PatternLearner` per user/project; normalize before calibrate; `is_active` enforcement.
2. **Finding contract:** add `source` (`deterministic|heuristic|ai|demo`), `rule_id`, `evidence`, `end_line`; dedupe by (rule, file, line); propagate demo flag machine-readably; stop inserting demo text as findings.
3. **Engine slice:** wire real parsers live per language (Python AST checks expanded, JS via esprima with honest TS/JSX limits or drop TS claim), language-appropriate security patterns (JS `eval`, template SQL), honest confidences; syntax-error finding instead of silent skip.
4. **AI reliability slice:** prompt-injection delimiting + secret redaction, structured-output validation with line-range checks against actual code, per-finding validation, no demo output presented as analysis.
5. **Deployment slice:** fix prod compose (nginx proxy + SPA fallback + worker `SECRET_KEY`), CI builds root Dockerfile, `docker compose config` with env fixture.
6. **Evaluation slice:** labelled fixture corpus (documented ground truth) → precision/recall per engine class, never blended.
7. **Docs slice:** README/architecture rewritten to match reality; screenshots from the running app.

Scores and final assessment are deferred to `docs/engineering/FINAL_ENGINEERING_ASSESSMENT.md` at mission end — no dimension is scored 4+ here because several "working" claims above are only partially true in the live path.
