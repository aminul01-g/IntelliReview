# IntelliReview Final Delivery — contents

This ZIP is a `git archive` of branch `mission/intellireview-master`
(tracked files only: no `.venv`, `node_modules`, `.git`, or `.env`).

## Structure
- `README.md` — project overview, setup, API, limitations (start here)
- `INTELLIREVIEW_TRANSFORMATION_MASTER_REPORT.md` — mission summary
- `docs/engineering/` — discovery report, target architecture, evaluation, final report + assessment
- `docs/research/` — technical/competitor research
- `docs/architecture.md`, `docs/security.md` — as-built system/security docs
- `backend/`, `frontend/` — application (FastAPI + React/Vite)
- `evaluation/` — labelled corpus, ground truth, scorer, `results.json`
- `evidence/` — final test/lint/evaluation summaries
- `MISSION_PROGRESS.md` — mission log

## Run it
```bash
cp .env.example .env   # set SECRET_KEY (32+ chars) — app refuses placeholder secrets
pip install -r requirements.txt
cd frontend && npm ci && npm run build && cd ..
uvicorn backend.api.main:app --port 7860
```
Without an LLM key the AI layer runs in labelled demo mode; all
deterministic/heuristic/repo-intel features work.

## Verify
```bash
PYTHONPATH=. .venv/bin/pytest     # 102 tests
.venv/bin/ruff check .
.venv/bin/python evaluation/evaluate.py
cd frontend && npm run build && npm run lint
```

## Known limits
No Docker daemon was available during the mission (image builds are CI's
job; compose files validated). AI quality unevaluated without a provider
key. See `docs/engineering/FINAL_ENGINEERING_REPORT.md`.
