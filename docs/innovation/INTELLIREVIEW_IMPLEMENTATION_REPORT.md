# IntelliReview Implementation Report — Next-Generation Slices

**Date:** 2026-12-08 · **Branch:** `mission/intellireview-nextgen` (from `5b82bc5`; `origin/main` untouched, nothing pushed)

## What was implemented (by slice)

### Slice A — Security dataflow verification (I05)
- `backend/analyzer/detectors/verification.py` (new): deterministic intra-file verifier.
  - Python: AST taint-lite — parameters and input sources (`input()`, `request.*`, `sys.argv`, environ) propagate through assignments (fixpoint, ≤10 passes); sanitiser calls (`escape`, `quote`, `int`, `float`, …) prune taint; sink call located by CWE at the finding line; verdicts `confirmed` (0.85), `sanitized` (0.75), `unconfirmed` (0.75, literal sink arg), `unknown` (0.3–0.4) with explanation + evidence chain.
  - JavaScript: line-oriented approximation (declaration params → assignment taint → sink expression per CWE), confidences capped ≤0.6, method labelled `js-line-taint-lite`.
  - Only CWE-89/78/95/79/502 are enriched; failures degrade to `unknown`, never exceptions to the caller; inputs are not mutated.
- Pipeline: `routes.analyze_snippet` enriches after dedupe, before calibration (calibration is severity-only and passes the field through). `Issue.verification` added to schemas. New `POST /review/verify` (scanner+verifier, no LLM, no persistence) with a `verification_summary`.
- Frontend: `SuggestionCard` renders a verdict badge per status + explanation/flow line.
- Tests: `test_verification.py` — 12 tests (param flow, indirect variable, sanitised, literal, JS innerHTML/SQLi/eval, syntax-error safety, non-verifiable types left unenriched, no-mutation).

### Slice B — Diff / PR change intelligence (I02)
- `backend/repo_intel/diff_intel.py` (new): git unified-diff parser (status added/modified/deleted/renamed, exact added-line numbers, 1 MB/60-file caps, traversal paths → `skippedPaths`); findings restricted to added lines via snapshot scan when the snapshot covers those lines, else hunk-reconstruction scan with exact line mapping; verifier enrichment; impact reuse when files supplied; deterministic `block/warn/pass` verdict with reasons.
- Endpoint `POST /repo-intel/diff-review` (files optional). Frontend Diff Review section (paste/sample, verdict banner, per-file findings).
- Tests: `test_diff_intel.py` — 7 tests incl. the live-found lagging-snapshot regression.

### Slice C — Knowledge explorer (I07) + test suggestions (I08)
- `backend/repo_intel/explorer.py` (new): Python AST symbol extraction (functions/methods/classes, signatures, docstring first lines) and JS/TS regex-lite extraction; lexical scoring with per-hit `matchedOn` factors; file search; per-file outline; import neighbours (imports/imported-by/fan-in/fan-out/instability) from the existing graph.
- `backend/repo_intel/test_suggest.py` (new): pytest-shaped skeletons for Python public functions/methods (parameter-name heuristics: `Mock()` for conn/db/client…, `1` for ids/counts, `True` for `is_*`, TODO-marked strings), Jest-shaped skeletons for JS functions; suggested filename + rationale; “review required” notes; symbol-free files yield an explicit empty result.
- Endpoints `POST /repo-intel/explore`, `POST /repo-intel/test-suggestions`. Frontend sections for search/neighbours and generate/copy/download.
- Tests: `test_explorer.py` (5), `test_test_suggest.py` (4).

### Slice D — CI gate (I12) + debt trend (I06)
- `backend/repo_intel/gate.py` (new): policy checks over the repo report (+diff findings when supplied) with documented defaults (risk ≤70, cycles 0, avg debt ≤40, high-arch 0, fail on critical added-line findings); every check carries threshold/actual/message; result `{passed, verdict, checks, thresholdsUsed}`.
- `RepoSnapshot` model + `POST/GET/DELETE /repo-intel/snapshots` (owner-scoped; chronological list with deltas vs predecessor; `created_at`+`id` ordering for second-resolution timestamp ties — a bug the new tests caught).
- Endpoint `POST /repo-intel/gate`. Frontend gate panel + snapshot save/list/delete trend table.
- Tests: `test_gate_and_snapshots.py` — 8 tests (gate pass/fail/critical, auth on all new endpoints, snapshot tenancy incl. cross-user delete no-op, `/review/verify`, analyze-pipeline enrichment).

### Cross-cutting
- `.dockerignore`: exclude `.env` (image hygiene).
- Evaluation: ground-truth line corrections + regenerated `results.json`/`evidence/evaluation-summary.txt`; new verification corpus + `evaluation/evaluate_verification.py` + results (see evaluation report).
- Frontend build passes; lint warnings unchanged at 49 (no new warnings introduced).

## Verification evidence

| Check | Result |
|---|---|
| `PYTHONPATH=. .venv/bin/pytest -q` | **139 passed** (103 baseline + 36 new) |
| `.venv/bin/ruff check .` | clean |
| `cd frontend && npm run build` | success (pre-existing chunk-size warning only) |
| `npm run lint` | 0 errors, 49 warnings (unchanged from baseline) |
| `evaluation/evaluate.py` | deterministic & heuristic tiers P=R=F1=1.0 on the corrected 10-case corpus |
| `evaluation/evaluate_verification.py` | 11/11 status agreement (details + limits in evaluation report) |
| Live app (browser) | Journeys A–G executed; 2 bugs found, fixed, regression-tested, re-verified live (see live testing report) |
| Docker | daemon unavailable in this environment — `docker compose config` validates; image build **not** verified here (documented, not claimed) |

## Commits on this branch

1. `684c586 feat(repo-intel): dataflow verification, diff intelligence, explorer, test suggestions, CI gate + snapshots`
2. `6d1099d feat(frontend): verification badges + explorer/diff-review/test-suggestions/gate/snapshot sections`
3. `d45542f fix(live-testing): lagging-snapshot diff fallback, empty suggestions state, eval GT correction`
4. Docs/deployment commit (this report set + `.dockerignore`).

## Roadmap follow-up slices (added after initial delivery, commit `865d729`)

### Slice E — Cross-file taint (N28)
- `backend/repo_intel/crossfile_taint.py`: snapshot call-graph with per-function summaries (param→return, param→sink per CWE) computed to a fixpoint; resolves same-file, `from module import func`, alias-module and fully-qualified calls. For a sink finding it traces caller parameters into the sink's parameters (depth ≤3) and tainted arguments into callee sinks, emitting hop chains (`name (api.handler) → services.get_user(user_id)`). Sanitised/literal caller arguments correctly yield no cross-file verdict.
- `POST /repo-intel/crossfile-verify` (intra-file verdicts kept where no hop exists); diff review upgrades snapshot findings with cross-file evidence (`method=crossfile-taint`). Frontend: Cross-file flow panel + `(cross-file)` marker in diff findings.
- Tests: `test_crossfile_taint.py` (7).

### Slice F — Historical-finding awareness (N19)
- `backend/analyzer/feedback/finding_history.py`: repeat/new annotation for deterministic/heuristic findings keyed by (rule, normalised evidence) — line-drift tolerant, scoped to the user's earlier scans of the same file/project. Suppression only via `options.suppress_repeats`, reported as `suppressed_repeats` in the analyze response; stored issues carry the `history` field.
- Frontend: "Repeat from earlier scan" badge + Hide repeats toggle in the Review Workspace.
- Tests: `test_finding_history.py` (5, incl. per-user/per-file scoping).

Live verification of E/F was API-level against the running server (browser extension was offline — GUI panels are build-verified, not pixel-verified this round): scan1 `new`, scan2 `repeat` with previous id, suppression removed CWE-89 (count 1), cross-file endpoint and diff review both returned `crossfile-taint` confirmed/block. Totals now: **151 tests**, ruff clean, frontend build OK.

## Explicitly not implemented (honest scope)

Cross-file taint (N28), historical-finding suppression (N19), predictive defect modelling (N23 — no outcome data), embeddings (no labelled retrieval set), GitHub webhook ingestion, Alembic migrations, Celery enqueueing of LLM work. Each is catalogued with rationale in the idea catalog/selection report rather than silently dropped.
