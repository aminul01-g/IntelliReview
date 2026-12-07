---
title: IntelliReview
emoji: 🛡️
colorFrom: blue
colorTo: indigo
sdk: docker
pinned: false
app_port: 7860
fullWidth: true
license: mit
---

<div align="center">
  <h1>🛡️ IntelliReview</h1>
  <p><strong>Enterprise AI-Assisted Code Review Platform</strong></p>
  <p>
    A hybrid code intelligence system combining deterministic static analysis with
    multi-agent LLM pipelines to automate security vulnerability detection, code quality
    assessment, and maintainability analysis across polyglot codebases.
  </p>

  <p>
    <img src="https://img.shields.io/badge/Python-3.12-blue?logo=python" />
    <img src="https://img.shields.io/badge/FastAPI-0.111-009688?logo=fastapi" />
    <img src="https://img.shields.io/badge/React-18-61DAFB?logo=react" />
    <img src="https://img.shields.io/badge/LLM-Groq%20%7C%20Gemini-orange" />
    <img src="https://img.shields.io/badge/Tests-46%20passed-brightgreen" />
    <img src="https://img.shields.io/badge/License-MIT-lightgrey" />
  </p>
</div>

---

**[Live demo on Hugging Face Spaces](https://huggingface.co/spaces/aminul01-hg/IntelliReview)**

## Overview

IntelliReview provides engineering teams with a unified code review layer that operates at two speeds:

1. **Deterministic phase** — language-specific parsers scan for CWE security patterns, cyclomatic complexity, and code duplication in milliseconds. Python uses a real AST, JavaScript/TypeScript uses esprima, and Java/C++ use regex-based structural extraction.
2. **AI phase** — specialist LLM agents (Security, Quality, Tech Debt) perform contextual deep-analysis and generate drop-in code fix suggestions.

A telemetry feedback loop tracks accept/reject decisions per rule and adjusts severity scores over time, progressively reducing false-positive noise.

---

## ✨ Features

| Feature | Description |
|---|---|
| **Multi-language Parsing** | Python (AST), JavaScript/TypeScript (esprima), Java and C++ (regex-based structural extraction) |
| **Security Detection** | CWE pattern matching (CWE-78, CWE-89, CWE-22) via rule dictionaries |
| **Complexity Analysis** | Cyclomatic complexity calculation with configurable thresholds |
| **Duplication Detection** | Shingling + Jaccard similarity for near-duplicate block detection |
| **AI Multi-Agent Review** | Parallel Groq (Llama 3.3-70b) and Gemini Pro agents for contextual analysis |
| **Fix Generation** | Drop-in code patches displayed in Monaco Editor diff view |
| **Custom Rules Studio** | YAML rule compiler evaluated at runtime against AST and regex patterns |
| **Telemetry Feedback Loop** | Accept/reject signals re-rank per-rule severity via PatternLearner |
| **Research Dashboard** | AI-powered hypothesis generation and code research panel |
| **Scan History** | Paginated history of all analyses with issue breakdowns |
| **JWT + API Key Auth** | Bearer token auth for the web UI; SHA-256 hashed API keys for CLI/CI |
| **Dark / Light Theme** | Full glassmorphic SPA with theme context switching |

---

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────┐
│                  React 18 SPA (Vite)                │
│  Dashboard · Review Engine · Rules Studio · Metrics │
│  Research · Scan History · Profile · Settings       │
└───────────────────────┬─────────────────────────────┘
                        │  REST / JSON (Axios + interceptors)
┌───────────────────────▼─────────────────────────────┐
│               FastAPI  (backend/api/)               │
│  /auth  /projects  /analysis  /rules  /metrics      │
│  /feedback  /api-keys  /audit-logs  /research       │
└──────┬──────────────┬──────────────┬────────────────┘
       │              │              │
┌──────▼──────┐ ┌─────▼──────┐ ┌────▼────────────────┐
│ AST Engine  │ │  ML Layer  │ │  SQLite / PostgreSQL │
│ (analyzer/) │ │(ml_models/)│ │  (SQLAlchemy 2.0)   │
└─────────────┘ └────────────┘ └─────────────────────┘
       │              │
┌──────▼──────────────▼──────────────┐
│  Celery + Redis  /  BackgroundTasks │
│  (async task queue with fallback)  │
└─────────────────────────────────────┘
```

---

## 💻 Tech Stack

### Backend
| Component | Technology |
|---|---|
| Web Framework | FastAPI 0.111 (async) |
| ORM | SQLAlchemy 2.0 async + aiosqlite |
| Validation | Pydantic v2 |
| Authentication | python-jose (JWT HS256) + native bcrypt |
| Task Queue | Celery + Redis (BackgroundTasks fallback) |
| LLM — Primary | Groq API · `llama-3.3-70b-versatile` |
| LLM — Secondary | Google Gemini Pro (`google-genai` SDK) |
| Rate Limiting | SlowAPI |
| Testing | pytest 8 (46 tests) |
| Linting | Ruff |

### Frontend
| Component | Technology |
|---|---|
| Framework | React 18 + Vite |
| Language | TypeScript |
| Styling | Tailwind CSS |
| Code Editor | Monaco Editor (diff view) |
| Charts | Recharts |
| Icons | Lucide React |
| HTTP Client | Axios with auto token-refresh interceptor |

### Infrastructure
| Component | Technology |
|---|---|
| Container | Docker multi-stage build |
| Deployment | Hugging Face Spaces (port 7860) |
| Database (default) | SQLite via `sqlite+aiosqlite:///./intellireview.db` |
| Database (production) | PostgreSQL |
| CI/CD | GitHub Actions (lint → test → Docker build) |

---

## 📁 Project Structure

```
intellireview/
├── backend/
│   ├── api/                    # FastAPI routers and middleware
│   │   ├── main.py             # App factory, SPA hosting, DB init
│   │   ├── auth.py             # JWT & bcrypt authentication
│   │   ├── routes/             # projects, analysis, rules, feedback...
│   │   └── models/             # SQLAlchemy ORM models
│   ├── analyzer/               # Code analysis engine
│   │   ├── parsers/            # Parsers (Python AST, JS esprima, Java/C++ regex-based)
│   │   ├── detectors/          # Security, complexity, duplication
│   │   └── rules/              # Custom YAML rule compiler
│   ├── ml_models/              # AI orchestration
│   │   ├── generators/         # SuggestionGenerator (Groq / Gemini)
│   │   ├── orchestrator/       # MultiAgentOrchestrator
│   │   └── pattern_learner.py  # Per-rule acceptance rate tracker
│   ├── config/
│   │   └── settings.py         # Pydantic Settings (env-var driven)
│   └── tests/                  # 46-test pytest suite
├── frontend/
│   ├── src/
│   │   ├── pages/              # Dashboard, ReviewEngine, RulesStudio...
│   │   ├── components/         # SuggestionCard, MetricChart, DiffViewer...
│   │   └── context/            # AuthContext, ThemeContext
│   └── dist/                   # Built SPA (served by FastAPI)
├── docs/
│   ├── generate_docs.py        # PDF + Markdown doc generator (fpdf2)
│   ├── project_proposal.md/pdf
│   └── project_report.md/pdf
├── Dockerfile                  # Multi-stage: node build + python serve
├── docker-compose.yml
└── requirements.txt
```

---

## 🚀 Getting Started

### Prerequisites

- Python 3.11 or 3.12
- Node.js 20+
- A [Groq API key](https://console.groq.com/) (free tier available)
- *(Optional)* A Google Gemini API key

### Local Development

```bash
# 1. Clone
git clone https://github.com/aminul01-g/intellireview.git
cd intellireview

# 2. Backend — create venv and install deps
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# 3. Configure environment
cp .env.example .env
# Edit .env — minimum required keys:
#   SECRET_KEY=<random 32-char string>
#   LLM_PROVIDER=groq
#   GROQ_API_KEY=<your-groq-key>
#   GROQ_MODEL_NAME=llama-3.3-70b-versatile

# 4. Frontend build
cd frontend
npm install
npm run build
cd ..

# 5. Start the unified server
uvicorn backend.api.main:app --host 0.0.0.0 --port 7860 --reload
```

Open **http://localhost:7860** — the FastAPI server also serves the built React SPA.

Interactive API docs: **http://localhost:7860/docs**

---

## 🐳 Docker

```bash
# Build and run (SQLite, no external DB required)
docker build -t intellireview .
docker run -p 7860:7860 \
  -e SECRET_KEY=your-secret \
  -e LLM_PROVIDER=groq \
  -e GROQ_API_KEY=your-groq-key \
  intellireview
```

For a full production stack (PostgreSQL + Redis + Celery workers):

```bash
cp .env.example .env  # fill in production secrets
docker-compose -f docker-compose.prod.yml up --build
```

---

## ☁️ Hugging Face Spaces Deployment

This repo is configured for zero-config deployment on [Hugging Face Spaces](https://huggingface.co/spaces):

1. Fork or push this repo to your HF Space.
2. Add the following **Repository Secrets** in Space Settings:

| Secret | Value |
|---|---|
| `SECRET_KEY` | Any random 32-char string |
| `LLM_PROVIDER` | `groq` |
| `GROQ_API_KEY` | Your Groq API key |
| `GROQ_MODEL_NAME` | `llama-3.3-70b-versatile` |

3. The Space builds automatically via the multi-stage `Dockerfile` and starts on port **7860**.

---

## 🔑 Environment Variables

| Variable | Default | Description |
|---|---|---|
| `SECRET_KEY` | *(required)* | JWT signing secret |
| `DATABASE_URL` | `sqlite+aiosqlite:///./intellireview.db` | Database connection string |
| `LLM_PROVIDER` | `groq` | `groq` or `google` |
| `GROQ_API_KEY` | — | Groq API key |
| `GROQ_MODEL_NAME` | `llama-3.3-70b-versatile` | Groq model identifier |
| `GOOGLE_API_KEY` | — | Google Gemini API key |
| `REDIS_URL` | `redis://localhost:6379` | Redis for Celery (optional) |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `30` | JWT access token lifetime |
| `REFRESH_TOKEN_EXPIRE_DAYS` | `7` | JWT refresh token lifetime |

---

## 🔒 Security

- `SECRET_KEY` is required and must be a random 32+ character value (generate with `python -c "import secrets; print(secrets.token_urlsafe(32))"`). Placeholder values are rejected at startup, and the app will not start without a key set.
- Never commit private keys, certificates, or `.env` files. TLS certificates are not bundled: the included nginx config serves HTTP only, so if you need HTTPS, terminate TLS in front of it (reverse proxy / load balancer) and keep any certificates outside the repository.
- CI runs [gitleaks](https://github.com/gitleaks/gitleaks) on every push and pull request to catch committed secrets.

---

## 📡 API Reference

All endpoints are prefixed `/api/v1`. Full Swagger UI at `/docs`.

### Authentication

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/auth/register` | Register a new user |
| `POST` | `/auth/login` | Login → access + refresh tokens |
| `POST` | `/auth/refresh` | Rotate access token using refresh token |
| `POST` | `/auth/api-keys` | Create a CLI/CI API key |

### Projects & Analysis

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/projects` | Create a project |
| `GET` | `/projects` | List user projects |
| `POST` | `/analysis/analyze` | Submit code for review |
| `GET` | `/analysis/history` | Paginated scan history |
| `GET` | `/analysis/{id}` | Fetch a specific analysis result |
| `POST` | `/analysis/{id}/feedback` | Submit ACCEPT / REJECT feedback |

### Rules & Metrics

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/rules` | Create a custom YAML rule |
| `GET` | `/rules` | List all custom rules |
| `GET` | `/metrics` | Aggregated platform metrics |
| `GET` | `/audit-logs` | Paginated audit trail |

---

## 🧪 Testing

```bash
# Run full test suite
PYTHONPATH=. .venv/bin/pytest

# With coverage
PYTHONPATH=. .venv/bin/pytest --cov=backend --cov-report=term-missing
```

Current status: **46 passed, 1 warning** (4.97 s)

| Module | Tests |
|---|---|
| `test_auth.py` | 8 |
| `test_routes.py` | 7 |
| `test_scanners.py` | 11 |
| `test_custom_rules.py` | 7 |
| `test_orchestrator.py` | 3 |
| `test_pattern_learner.py` | 2 |
| `test_suggestion_generator.py` | 10 |

---

## 📄 Documentation

Auto-generated docs live in `docs/`:

| File | Description |
|---|---|
| `docs/project_proposal.md` / `.pdf` | Project proposal — scope, architecture, phases |
| `docs/project_report.md` / `.pdf` | Full academic project report |

Regenerate at any time:

```bash
python docs/generate_docs.py
```

---

## 🛣️ Roadmap

- [ ] **GitHub App** — native PR commenting via webhooks
- [ ] **WebSocket streaming** — real-time LLM review chunk delivery
- [ ] **LangGraph integration** — full state-machine agent orchestration
- [ ] **Diff-only mode** — restrict analysis to changed lines in PRs
- [ ] **RBAC** — organisation-level role-based access control
- [ ] **PostgreSQL migration guide** — production hardening docs

---

## 🤝 Contributing

1. Fork the repo and create a feature branch: `git checkout -b feat/my-feature`
2. Make changes and add tests where appropriate
3. Ensure `PYTHONPATH=. pytest` passes and `ruff check .` is clean
4. Open a pull request with a clear description

---

## 🧭 Repository Intelligence (innovation mission)

IntelliReview now analyses a **whole repository snapshot**, not just one file:

- **Change impact** — reverse import graph, impacted modules, affected tests and a
  0–100 risk score where every factor is listed.
- **Architecture findings** — circular dependencies, stable modules depending on
  unstable ones, god modules, orphan modules and optional forbidden-layer boundaries.
- **Technical debt** — per-file score from size, decision complexity, coupling, cycles
  and duplication, with hotspots ranked.

Everything here is deterministic: no LLM is involved, so a finding is reproducible and
can be argued with. The AI review layer stays separate.

- Backend: `backend/repo_intel/`, endpoint `POST /api/v1/repo-intel/analyze`
- Frontend: `/repo-intel` page
- Tests: `backend/tests/test_repo_intel.py` (27)
- Design and evidence: [`docs/innovation/`](docs/innovation/)

---

## 📄 License

This project is licensed under the **MIT License** — see the [LICENSE](LICENSE) file for details.

---

<div align="center">
  <sub>Built with FastAPI · React 18 · Groq · Google Gemini · SQLAlchemy 2.0</sub>
</div>
