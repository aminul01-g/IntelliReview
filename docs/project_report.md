# Project Report: IntelliReview Rebuild
## Design and Implementation of an Enterprise AI Code Review Platform

### 1. Introduction
Modern software engineering organizations face significant difficulties maintaining code quality while matching high release velocities. Code review is highly effective at catching defects early but introduces structural schedule bottlenecks. Automated tools attempt to solve this, but static analyzers yield elevated false-positive rates while general LLM queries lack deterministic boundaries.

#### 1.1 Project Background
IntelliReview was designed to address this gap by establishing a hybrid, double-layered analysis flow. High-speed AST scanners execute deterministic checks (CWE matching, complexity calculations), and downstream specialist LLM agents construct contextually aware refactoring suggestions.

#### 1.2 Motivation
A complete platform rebuild was initiated to resolve several critical engineering bottlenecks:
*   Legacy driver errors and unmaintained dependencies (e.g. passlib CryptContext failures in Python 3.12+).
*   Decommissioning of primary models (Llama3-70B) requiring dynamic API updates.
*   The lack of lightweight, portable local database fallbacks (SQLite) for cloud-native Docker and Hugging Face server deployments.

#### 1.3 Scope and Objectives
The objective of this project was to establish a fully responsive SPA, robust FastAPI backend, and multi-threaded background task architecture. The system must operate with 100% test coverage and build as a containerized Docker container deployable on Hugging Face Spaces under restricted privileges.

---

### 2. System Architecture and Design
The platform architecture implements a decoupled, event-driven pattern designed for high request throughput.

#### 2.1 Unified Flow Diagram
1.  **Ingestion:** User uploads code via HTTP/WS.
2.  **Deterministic Scan:** AST structures are built, checking security and complexity.
3.  **LLM Routing:** Code fragments are dispatched to the multi-agent queue (Llama-3.3-70B or Gemini).
4.  **Feedback Integration:** Matches user rejects/approvals against rules thresholds to adjust severity levels.

#### 2.2 Component Specifications
*   **Static Scanning Core (`backend/analyzer/`):** Evaluates python, JS, C++, and Java code using customized AST parsers. Contains `SecurityScanner` (CWE matches), `ComplexityAnalyzer`, and `DuplicationDetector`.
*   **AI Parallel Orchestrator (`backend/ml_models/`):** Spawns specialized review prompts. Leverages `PatternLearner` to dynamically lower the severity weights of flagged issues that developers consistently reject.
*   **Web Dashboard SPA (`frontend/`):** Built with React 18, utilizing Tailwind CSS for its layout, Recharts for technical debt dashboards, and Monaco Editor for syntax-highlighted code reviews.

---

### 3. Implementation Details & Refactoring
Refactoring focused on improving database resilience, cryptographic security, and cloud deployment compatibility.

#### 3.1 Database Layer (SQLAlchemy 2.0 Async)
Rebuilt all models to support both async PostgreSQL and local SQLite databases.
```python
# database.py connect args setup
engine_kwargs = {"echo": False}
if database_url.startswith("sqlite"):
    engine_kwargs["connect_args"] = {"check_same_thread": False}
else:
    engine_kwargs["pool_size"] = settings.DATABASE_POOL_SIZE
    engine_kwargs["max_overflow"] = settings.DATABASE_MAX_OVERFLOW
```

#### 3.2 Cryptographic Security
To resolve passlib's compatibility failures with Python 3.12, authentication was refactored using the native `bcrypt` package:
```python
def hash_password(password: str) -> str:
    pw_bytes = password.encode("utf-8")
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(pw_bytes, salt).decode("utf-8")
```

#### 3.3 Hugging Face Spaces Optimizations
Built a dual-stage Docker configuration supporting non-root context execution (`uid 1000`) and exposed default port `7860`. Built a failover pipeline in `celery_app.py` that defaults background processing tasks to native async in-process `BackgroundTasks` if Redis is offline.

---

### 4. Verification and Evaluation
The implementation was verified using strict compliance guidelines.

#### 4.1 Automated Backend Testing
An integrated Pytest suite checks auth tokens, ast parsing modules, feedback loops, and API routers.
```bash
PYTHONPATH=. .venv/bin/pytest
# Outcome: 46 passed in 4.97s
```

#### 4.2 Production Frontend Compilation
The React single page application builds into a minimal folder.
```bash
vite build
# Outcome: dist/assets/index.js and dist/assets/index.css generated successfully
```

---

### 5. Conclusion and Recommendations
The rebuild achieved a modular, high-performance hybrid codebase. Future recommendations include:
1.  **Repository Integrations:** Connecting webhooks to automatically parse incoming GitHub Pull Request diffs.
2.  **Local LLMs:** Support running local models (like Llama-3-8B-Instruct) using vLLM or Ollama for offline environments.
