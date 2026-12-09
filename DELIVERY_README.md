# IntelliReview Innovation Cycle-2 Delivery — contents

This ZIP is a `git archive` of branch `mission/intellireview-innovation2`
(tracked files only: no `.venv`, `node_modules`, `.git`, `.env`, or local DBs).

## Start here
- `README.md` — project overview, setup, capability table, limitations
- `INTELLIREVIEW_INNOVATION_CYCLE2_REPORT.md` — this cycle's master report (selection, slices, live testing, limits)
- `docs/innovation/*_CYCLE2.md` — discovery delta, market refresh, catalog, selection scores, architecture, implementation, evaluation, live-testing reports
- `evidence/cycle2-2026-12-09.txt` — verification evidence (tests, live journeys, screenshots inventory)
- `evidence/screenshots/cycle2-*.png` — real captures from the running app (Chrome/CDP live session)
- `INNOVATION_PROGRESS.md` — cumulative progress log (all missions)

## Run it
```bash
cp .env.example .env   # set SECRET_KEY (32+ chars) — app refuses placeholder secrets
pip install -r requirements.txt
cd frontend && npm ci && npm run build && cd ..
uvicorn backend.api.main:app --port 7860
# open http://localhost:7860 → register → Review Workspace / Repo Intelligence
```
Without an LLM key the AI layer runs in labelled demo mode; every deterministic feature works fully.

## Verify
```bash
.venv/bin/python -m pytest backend/tests -q                     # 171 tests
.venv/bin/python -m ruff check backend evaluation               # clean
.venv/bin/python evaluation/evaluate.py                         # per-tier P/R/F1 (smoke corpus)
.venv/bin/python evaluation/evaluate_verification.py            # verifier study
cd frontend && npm run build && npm run lint                    # build OK; 0 errors, 49 pre-existing warnings
```

## New in this delivery (cycle 2)
Onboarding brief + probable-orphan classification · Python API-surface breaking-change detector with callers ·
attack-surface map · reviewer suggestions from pasted git history · dependency-manifest hygiene (explicitly
not CVE) · template changelog drafts from diffs. All deterministic, authenticated, rate-limited; live-verified
in a real browser (see live-testing report for method disclosure and the two driver artifacts root-caused —
no application bugs were found live).

Honest limits: Docker image builds unverified in the authoring environment (no daemon; compose config validated);
calibrated probabilities and defect prediction remain deferred for lack of labelled data; LLM in request path;
no Alembic migrations; tokens in `localStorage`.
