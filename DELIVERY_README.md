# IntelliReview Continuation Delivery — contents

This ZIP is a `git archive` of branch `mission/intellireview-continuation`
(tracked files only: no `.venv`, `node_modules`, `.git`, `.env`, or local DBs).

## Start here
- `README.md` — project overview, setup, capability table, limitations
- `docs/engineering/CONTINUATION_REPORT.md` — this round: unparseable-diff verdict fix, git-history churn (N24 safe slice), evidence-strength labels (honest N31 step), truthful runbook, assessment deltas
- `INTELLIREVIEW_INNOVATION_MASTER_REPORT.md` — previous (next-gen) mission master report
- `docs/engineering/FINAL_ENGINEERING_REPORT.md` — original transformation final report
- `evidence/continuation-2026-12-09.txt` — this round's verification evidence (tests, eval, live git-log cross-check, compose validation, Docker-build blocker disclosure)
- `INNOVATION_PROGRESS.md` — cumulative mission progress log

## Run it
```bash
cp .env.example .env   # set SECRET_KEY (32+ chars) — app refuses placeholder secrets
pip install -r requirements.txt
cd frontend && npm ci && npm run build && cd ..
uvicorn backend.api.main:app --port 7860
# open http://localhost:7860 → register → Review Workspace / Repo Intelligence
```
Without an LLM key the AI layer runs in labelled demo mode; every deterministic feature (snippet/repo analysis, dataflow verification incl. cross-file, diff review, explorer, test suggestions, CI gate, snapshots, git-history churn) works fully.

## Verify
```bash
.venv/bin/python -m pytest backend/tests -q                     # 160 tests
.venv/bin/python -m ruff check backend evaluation               # clean
.venv/bin/python evaluation/evaluate.py                         # per-tier P/R/F1 (smoke corpus)
.venv/bin/python evaluation/evaluate_verification.py            # verifier study incl. evidence-strength buckets
cd frontend && npm run build && npm run lint                    # build OK; lint 0 errors, 49 pre-existing warnings
```

## New in this delivery
1. **Unparseable diffs `warn` instead of `pass`** (and fail the CI gate's parse check); truly empty input still passes — machine-readable via `summary.unparseable`/`summary.emptyInput`.
2. **Git-history churn ingestion (N24, paste-text form):** `POST /repo-intel/git-history` + UI panel. Descriptive churn/concentration only — explicitly not defect prediction. No archives accepted anywhere.
3. **`evidence_strength` on verification verdicts** (`strong`/`moderate`/`weak`/`none`): ordinal method-trust label, explicitly not a calibrated probability (corpus too small — stated in code, study output, README).
4. **`docs/runbook.md` rewritten to verified truth** (was describing Kubernetes/MongoDB/endpoints that never existed).

Honest limits unchanged unless noted in the continuation report: Docker image builds unverified in the authoring environment (daemon unavailable; compose config validated), GUI panels build-verified only this round (no browser available), LLM in request path, no Alembic migrations, tokens in `localStorage`.
