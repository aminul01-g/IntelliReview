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
- [x] Phase 1 discovery delta doc (`docs/innovation/INTELLIREVIEW_DISCOVERY_REPORT.md`)
- [x] Phase 2 market research refresh (`INTELLIREVIEW_MARKET_RESEARCH.md`)
- [x] Phase 3 idea catalog — 32 ideas (`INTELLIREVIEW_IDEA_CATALOG.md`)
- [x] Phase 4 scoring & selection report (`INTELLIREVIEW_IDEA_SELECTION_REPORT.md`)
- [x] Phase 5 architecture doc (`INTELLIREVIEW_INNOVATION_ARCHITECTURE.md`)
- [x] Phase 6 implementation (slices A–D below)
- [x] Phase 7 evaluation (GT fix + verification study, 11/11 agreement)
- [x] Phase 8 UX (frontend sections + verification badge)
- [x] Phase 9 automated tests per slice (139 total passing)
- [x] Phase 10 live user journeys A–G + in-loop fixes (2 bugs fixed + re-verified)
- [x] Phase 11 deployment verification (compose config OK; Docker daemon unavailable — build not verified, documented; `.env` dockerignore fix)
- [x] Phase 12 docs + master report + ZIP

## Implementation slices
- [x] A. Verification engine + pipeline enrichment + `/review/verify` (commit 684c586, 6d1099d)
- [x] B. Diff intelligence + `/repo-intel/diff-review`
- [x] C. Explorer + test suggestions + endpoints
- [x] D. CI gate + `RepoSnapshot` trend endpoints
- [x] Live fixes (commit d45542f): lagging-snapshot diff fallback; empty suggestions state; eval GT correction

## Tests executed (final)
- `pytest -q` → **139 passed** | `ruff check .` → clean | frontend build OK, lint 49 warnings (baseline, unchanged)
- `evaluation/evaluate.py` → both tiers P=R=F1=1.0 (10-case corpus, corrected labels)
- `evaluation/evaluate_verification.py` → agreement 1.000 (11 checks), FP-proxy share 0.143

## Bugs found
- (eval) Ground-truth line labels off-by-one ×2 cases; stale evidence summary. **Fixed.**
- (live L1) Diff review false-pass when snapshot lagged diff. **Fixed + regression test.**
- (live L2) Empty test-suggestions code block with no explanation. **Fixed + re-verified live.**

## Roadmap follow-up (completed post-delivery, commit 865d729)
- [x] Slice E — cross-file taint (N28): call-graph summaries, `/repo-intel/crossfile-verify`, diff-review upgrade, UI panel
- [x] Slice F — historical-finding awareness (N19): repeat/new annotation, opt-in suppression, badges + Hide repeats toggle
- Live verification: API-level (browser offline — GUI panels build-verified only, disclosed in live report). Totals: **151 tests**, ruff clean.

## Next actions
None outstanding from the agreed roadmap top-two. Remaining documented roadmap: unparseable-diff `warn` wart, Docker image build verification wherever a daemon exists, calibrated confidence (N31), git-history ingestion (N24) → defect prediction (N23).

---

## Continuation mission (2026-12-09, branch `mission/intellireview-continuation`)

Forked from `9c8f6bf` on `mission/intellireview-nextgen`. Implemented the
roadmap items above (Docker builds attempted — daemon unavailable, blocker
re-confirmed, still open):

- [x] **Unparseable-diff wart fixed:** non-empty input parsing to zero hunks → `warn` (+ `summary.unparseable`), empty input → `pass` (+ `summary.emptyInput`); CI gate gained a failing `diff_parseable` check. Regression tests ×3.
- [x] **Git-history ingestion (N24 safe slice):** paste-text `git log --numstat` machine format → deterministic churn hotspots + author concentration (`backend/repo_intel/git_history.py`, `POST /repo-intel/git-history`, UI panel). No archives anywhere. Explicitly **not** defect prediction (N23 stays deferred — no outcome labels). Live cross-check vs this repo's real history: exact match (21 commits, +27866/−1133).
- [x] **Evidence-strength labels (honest N31 step):** categorical `strong/moderate/weak/none` by verifier method+status on every verdict (incl. cross-file). Ordinal only — **not** calibrated probability; study reports per-bucket agreement with the small-n caveat (11 checks, all agree).
- [x] **`docs/runbook.md` rewritten to verified truth** (was Kubernetes/MongoDB fiction); README updated (badges, limitation sentence, git-history row).

Tests: **160 passed** (151 + 9 new) · ruff clean · eval P=R=F1=1.0 smoke corpus
unchanged · verifier agreement 1.0 (11) · frontend build OK, lint 0 errors/49
warnings (baseline) · both compose files `config -q` exit 0 · Docker builds
still unverified locally (no daemon, no passwordless sudo) — CI builds images.
Frontend panels build-verified only (no browser in env) — disclosed in
`docs/engineering/CONTINUATION_REPORT.md` + `evidence/continuation-2026-12-09.txt`.

Remaining roadmap: Docker image build verification wherever a daemon exists ·
calibrated confidence (needs larger labelled corpus) · defect prediction
(needs labelled outcomes) · reviewer routing (N20, now ingestible data) ·
Alembic migrations · in-request LLM → async.

---

## Innovation Cycle 2 (2026-12-09, branch `mission/intellireview-innovation2`)

Forked from `342d962` (continuation). Theme: understand the repo, change it safely.
Phase 1–5 docs: `docs/innovation/*_CYCLE2.md` (discovery delta, market refresh,
catalog of 14 open ideas, weighted selection — 4 mid-scoring ideas disqualified
on data grounds, architecture). Implemented (all deterministic, auth+rate-limited):

- [x] C2-01/02 Onboarding brief + probable-orphan classification (`onboarding.py`)
- [x] C2-03 API-surface detector, Python AST + graph callers (`api_surface.py`)
- [x] C2-04 Attack-surface map (`attack_surface.py`)
- [x] C2-05 Reviewer routing from pasted git log (`git_history.suggest_reviewers`)
- [x] C2-06 Manifest hygiene, explicitly not CVE (`manifests.py`)
- [x] C2-07 Changelog draft from diff, template-only (`changelog.py`)
- [x] Frontend panels for all six (RepoIntelligence), empty-states explicit

Tests: **171 passed** (160 + 11 in `test_innovation_cycle2.py`) · ruff clean ·
frontend build OK, lint 0/49 baseline. Implementation bug caught by tests:
manifest regex name truncation — fixed + regression assertions.
**Live testing (Phase 10, mandatory):** paired browse extension offline →
local headless Chrome via CDP against running app (uvicorn :7861 + built SPA):
journeys A landing, B register, C Monaco review (CWE-89), D repo analysis +
brief + attack, D2 malformed-diff WARN, D3 API/manifest/changelog/git/reviewers
panels, F history, G wrong-password — **ALL PASS** clean re-run, 9 real
screenshots `evidence/screenshots/cycle2-*.png`, server log 200s corroborate.
App bugs found live: **none** (2 driver artifacts root-caused, documented in
`LIVE_USER_TESTING_REPORT_CYCLE2.md`). Master report:
`INTELLIREVIEW_INNOVATION_CYCLE2_REPORT.md`. Evidence:
`evidence/cycle2-2026-12-09.txt`.

Remaining roadmap unchanged where blocked: Docker builds (no daemon) ·
calibration/defect-prediction (no labelled data) · N22 per-file evolution
(schema) · JS API parity · frontend tests · Alembic · async LLM.
