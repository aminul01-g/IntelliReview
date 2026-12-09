# IntelliReview Discovery Report — Next-Generation Mission

**Date:** 2026-12-08 · **Repo:** `workspace/intellireview` · **Baseline HEAD:** `5b82bc5` (branch `mission/intellireview-master`) · **This mission's branch:** `mission/intellireview-nextgen`

This report records the *verified* product state at mission start (source-level inspection + executed baselines), so nothing in the innovation catalog proposes work that already exists under a different name. Prior-mission documents under `docs/innovation/` (short filenames) and `docs/engineering/` are the archive; files prefixed `INTELLIREVIEW_` are this mission's canonical deliverables.

## 1. Verified baseline (executed, not assumed)

| Check | Command | Result at baseline |
|---|---|---|
| Backend tests | `PYTHONPATH=. .venv/bin/pytest -q` | **103 passed** |
| Lint (Python) | `.venv/bin/ruff check .` | clean |
| Frontend build | `cd frontend && npm run build` | success (one >500 kB chunk warning) |
| Frontend lint | `npm run lint` | 0 errors, 49 warnings (pre-existing `any`/unused debt) |
| Scanner evaluation | `.venv/bin/python evaluation/evaluate.py` | deterministic P=R=F1=0.333, heuristic 0.857 — **contradicted** the committed summary; root cause was mislabelled ground truth (see §6) |
| Live process | ports | a prior-session backend already on `:8000` (left untouched); Postgres on `:5432` |

## 2. Architecture as built

```
React 18 SPA (Vite, TS, Tailwind, Monaco, Recharts)
  Dashboard · Projects · Upload · Review Workspace · Repo Intelligence
  Rules Studio · Metrics · Research · Scan History · Profile
        │  REST/JSON, JWT or API key, SlowAPI rate limits
FastAPI (backend/api/{main,routes,auth,models,schemas,database,limiter}.py)
        │
        ├─ Snippet pipeline (routes.analyze_snippet)
        │    SecurityScanner (regex heuristics + Python AST tier + JS syntax)
        │    QualityDetector · DuplicationDetector · ComplexityAnalyzer
        │    CustomRuleEngine (YAML, ReDoS-budgeted) · MultiAgentOrchestrator (LLM, demo-labelled)
        │    normalize_finding → dedupe by tier → SeverityOrchestrator (per-user calibration)
        │
        ├─ Repository intelligence (backend/repo_intel/)
        │    graph (Python AST + JS regex import resolution) → impact · architecture · debt
        │
        └─ Persistence: SQLAlchemy 2.0 async, SQLite default / Postgres in compose,
           tables via create_all (no Alembic)
```

Key contract: every finding carries a `source` tier — `deterministic` (AST-verified), `heuristic` (pattern), `ai` (model, confidence-capped at 0.8, line references validated), `demo` (canned text when no LLM key). Dedup keeps the strongest tier per (rule, line).

## 3. Verified capabilities

- **Snippet review** with metrics, severity/confidence, evidence lines, CWE links, remediation text; findings persisted and reopenable from history with original code.
- **Repository intelligence (prior mission I01)** — `POST /repo-intel/analyze`: deterministic import graph, change-impact with factorised 0–100 risk (breadth/direct dependents/test coverage/cycle/unknown penalties), architecture findings (cycles, god modules, orphans, Martin instability, forbidden layers), per-file debt scores with factors. Snapshot caps: 60 files, 400 KB/file, 2 MB total; traversal/binary rejection.
- **Security patterns** per language (Python/JS-TS/Java/C++ regex tiers; Python AST tier for `eval/exec/pickle/subprocess(shell=True)/mktemp/assert`; JS syntax via esprima).
- **Custom YAML rules** with regex timeouts; per-user feedback calibration (accept/reject/ignore scoped to the owning user — a prior global-telemetry leak was fixed in the previous mission).
- **Auth**: email/password (bcrypt), JWT access+refresh, API keys, real GitHub OAuth (503 when unconfigured). Owner-scoped projects/history/custom rules.
- **Deployment**: multi-stage `Dockerfile` (SPA build → FastAPI serving `:7860`), prod compose (Postgres+Redis+backend+worker+nginx), CI. Docker daemon was unavailable in this environment, so builds were validated by compose-config + local process runs, not image builds (documented in the master report).

## 4. Incomplete / limited capabilities (verified)

| Limitation | Evidence |
|---|---|
| TS/JSX, Java, C/C++ have no live parser tier — regex heuristics only | README language matrix; `scanners.py` (esprima only for plain JS, `ast` only for Python) |
| No PR/webhook GitHub integration; analysis is paste/upload/snapshot based | route inventory in `routes.py` |
| No dataflow confirmation for heuristic security findings | scanner emits pattern matches; nothing traced source→sink (→ this mission's Slice A) |
| LLM calls run in the request path; Celery workers exist but no route enqueues analysis | `tasks.py` unwired; README "Known limitations" |
| No Alembic migrations (`create_all`) | `main.py` lifespan; new tables are additive-only |
| Frontend has no automated test suite; ~49 lint warnings | `package.json` scripts (build/lint only) |
| Tokens in browser `localStorage`; compose containers run as root | `docs/security.md` residuals |
| Evaluation corpus tiny (10 cases) and its committed summary was stale/wrong | see §6 |
| No LLM keys in this environment → AI tier runs in labelled demo mode; AI findings unevaluated | `SuggestionGenerator.is_demo_mode`; evaluate.py excludes AI by design |

## 5. Existing differentiation (honest)

The tiered-provenance finding contract is the real differentiator: users can always tell AST-verified evidence from pattern matches from model suggestions from canned demo text — most AI reviewers blend these into one voice. Repository-level deterministic analysis (impact/architecture/debt) without an LLM is a second genuine differentiator. Everything else (snippet review, custom rules, GitHub sign-in) is table stakes.

## 6. Defect found during discovery (fixed this mission)

`evaluation/ground_truth.json` labelled `sql_injection.py` CWE-89 at line 5 (actual: line 4) and `eval_pickle.py` findings at lines 4/5 (actual: 5/6). A fresh run therefore scored the deterministic tier at 0.333 while `evidence/evaluation-summary.txt` claimed 1.0. The scanner was correct; the labels and the stale summary were not. Labels corrected, results and summary regenerated from executed runs (see evaluation report).

## 7. Initial innovation hypotheses (tested in catalog/selection)

1. Heuristic security findings are noisy; a small deterministic source→sink check can separate "pattern present" from "untrusted data actually reaches the sink" (→ verified empirically, Slice A).
2. Reviewers re-litigate pre-existing issues on every PR; attributing findings to *added lines only* in diffs removes that class of noise (→ Slice B).
3. The repo graph already built for impact can power search/onboarding and targeted test suggestions at near-zero marginal infrastructure cost (→ Slice C).
4. A policy gate over existing deterministic metrics is the cheapest credible CI integration (→ Slice D).
