# IntelliReview Next-Generation Mission — Progress

**Repo:** `/home/aminul/Development/mission-six/workspace/intellireview`
**Branch:** `mission/intellireview-nextgen` (from `5b82bc5` on `mission/intellireview-master`; `origin/main` untouched, nothing pushed)
**Started:** 2026-12-08

## Baseline (verified 2026-12-08, pre-change HEAD 5b82bc5)
- `pytest -q` → **103 passed** | `ruff check .` → clean | frontend `npm run build` → OK (chunk-size warning only) | `npm run lint` → 0 errors, 49 warnings (pre-existing)
- `evaluation/evaluate.py` fresh run: deterministic P=R=F1=0.333, heuristic 0.857 — **contradicts** committed `evidence/evaluation-summary.txt` (claimed 1.0/1.0). Root cause found: ground-truth labels in `evaluation/ground_truth.json` are off-by-one vs case sources (`sql_injection.py` executes line 4, labelled 5; `eval_pickle.py` lines 5/6, labelled 4/5). Scanner is correct; labels to be fixed + evidence regenerated.
- Existing backend already running on :8000 from a prior session (left untouched); new live instance will use :7860.
- No `.env` in repo; no LLM keys in env → AI tier in labelled demo mode; evaluation uses mocked/deterministic paths only. No paid calls.

## Prior mission state (verified, not rebuilt)
I01 Repository Intelligence is implemented (`backend/repo_intel/`, `POST /repo-intel/analyze`, Repo Intelligence page). Prior docs under `docs/innovation/` (short names) kept as archive; canonical `INTELLIREVIEW_*` docs are this mission's deliverables.

## Selected portfolio (hypothesis from plan, to be rescored in selection report)
All on the existing substrate (finding contract + repo graph), deterministic-first:
- High: I02 diff/PR change intelligence · I05 security dataflow-lite verification · I07 codebase knowledge explorer
- Medium: I08 impact-targeted test suggestions (skeleton, human-approved) · I12+I06 CI quality gate + debt-trend snapshots
- Experimental: I11 verification effectiveness study on labelled corpus (FP/recall/latency) — production enrichment ships only with measured support

## Phases
- [x] Phase 0 baseline + branch
- [ ] Phase 1 discovery delta doc
- [ ] Phase 2 market research refresh
- [ ] Phase 3 idea catalog (≥30)
- [ ] Phase 4 scoring & selection report
- [ ] Phase 5 architecture doc
- [ ] Phase 6 implementation (slices A–D below)
- [ ] Phase 7 evaluation (GT fix + verification study)
- [ ] Phase 8 UX (frontend sections + verification badge)
- [ ] Phase 9 automated tests per slice
- [ ] Phase 10 live user journeys A–G + in-loop fixes
- [ ] Phase 11 deployment verification (local Docker)
- [ ] Phase 12 docs + master report + ZIP

## Implementation slices
- A. Verification engine (`backend/analyzer/detectors/verification.py`) + Issue schema + pipeline enrichment + standalone endpoint
- B. Diff intelligence (`backend/repo_intel/diff_intel.py`) + `POST /repo-intel/diff-review`
- C. Explorer (`backend/repo_intel/explorer.py`) + test suggestions (`backend/repo_intel/test_suggest.py`) + endpoints
- D. CI gate (`backend/repo_intel/gate.py`) + `RepoSnapshot` model + snapshot endpoints (trend)

## Bugs found
- (eval) Ground-truth line labels off-by-one ×2 cases; stale evidence summary. Fix in Phase 7.

## Next actions
Slice A implementation + unit tests.
