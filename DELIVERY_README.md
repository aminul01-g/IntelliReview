# IntelliReview Innovation Delivery — contents

This ZIP is a `git archive` of branch `mission/intellireview-nextgen`
(tracked files only: no `.venv`, `node_modules`, `.git`, `.env`, or local DBs).

## Start here
- `README.md` — project overview, setup, API reference, limitations
- `INTELLIREVIEW_INNOVATION_MASTER_REPORT.md` — this mission's master report (selected innovations, implementation, evaluation, live testing, limits)
- `docs/innovation/INTELLIREVIEW_*.md` — discovery, market research, 32-idea catalog, selection scores, architecture, implementation report, evaluation report
- `docs/innovation/LIVE_USER_TESTING_REPORT.md` — browser journeys A–G, bugs found/fixed live
- `evidence/screenshots/` — real captures of the running app (dashboard, verified review, repo intelligence, history)
- `evidence/evaluation-summary.txt` — regenerated evaluation headline numbers
- `INNOVATION_PROGRESS.md` — mission progress log

## Run it
```bash
cp .env.example .env   # set SECRET_KEY (32+ chars) — app refuses placeholder secrets
pip install -r requirements.txt
cd frontend && npm ci && npm run build && cd ..
uvicorn backend.api.main:app --port 7860
# open http://localhost:7860 → register → Review Workspace / Repo Intelligence
```
Without an LLM key the AI layer runs in labelled demo mode; every deterministic feature (snippet/repo analysis, dataflow verification, diff review, explorer, test suggestions, CI gate, snapshots) works fully.

## Verify
```bash
PYTHONPATH=. .venv/bin/pytest                                   # 139 tests
.venv/bin/ruff check .
.venv/bin/python evaluation/evaluate.py                         # per-tier P/R/F1
.venv/bin/python evaluation/evaluate_verification.py            # verifier study
cd frontend && npm run build && npm run lint                    # 0 errors; 49 pre-existing warnings
```

## New in this delivery
Dataflow-lite verification on security findings; diff review with added-line attribution + verdict; knowledge explorer; AST test suggestions; CI quality gate; debt-trend snapshots. See the master report for evidence and honest limitations (intra-file verification only, demo-mode AI without keys, Docker image build unverified in the mission environment — compose config validated).
