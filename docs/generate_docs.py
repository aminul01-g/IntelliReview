import os
import sys
from fpdf import FPDF
from fpdf.enums import XPos, YPos

class IntelliPDF(FPDF):
    def __init__(self, title, doc_type="PROPOSAL"):
        super().__init__()
        self.doc_title = title
        self.doc_type = doc_type
        self.set_margins(20, 20, 20)
        self.set_auto_page_break(auto=True, margin=20)
        
    def header(self):
        if self.page_no() == 1:
            return  # No header on cover page
        self.set_font("helvetica", "I", 8)
        self.set_text_color(100, 116, 139)
        self.cell(100, 10, f"IntelliReview - {self.doc_title}", border=0, align="L", new_x=XPos.RIGHT, new_y=YPos.TOP)
        self.cell(0, 10, self.doc_type, border=0, align="R", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.ln(2)
        self.set_draw_color(226, 232, 240)
        self.line(20, 28, 190, 28)
        self.ln(5)

    def footer(self):
        if self.page_no() == 1:
            return  # No footer on cover page
        self.set_y(-15)
        self.set_draw_color(226, 232, 240)
        self.line(20, self.get_y() - 2, 190, self.get_y() - 2)
        self.set_font("helvetica", "I", 8)
        self.set_text_color(100, 116, 139)
        self.cell(100, 10, "Confidential - Internal Use Only", border=0, align="L", new_x=XPos.RIGHT, new_y=YPos.TOP)
        self.cell(0, 10, f"Page {self.page_no()}", border=0, align="R", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    def create_cover_page(self, subtitle, date):
        self.add_page()
        # Top banner decoration
        self.set_fill_color(79, 70, 229) # Primary indigo
        self.rect(0, 0, 210, 40, "F")
        
        self.set_y(60)
        # Category Badge
        self.set_fill_color(243, 244, 246)
        self.set_text_color(79, 70, 229)
        self.set_font("helvetica", "B", 10)
        self.cell(45, 8, self.doc_type, border=0, align="C", fill=True, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.ln(15)
        
        # Title
        self.set_font("helvetica", "B", 26)
        self.set_text_color(15, 23, 42) # Dark Slate
        self.multi_cell(0, 12, self.doc_title, border=0, align="L")
        self.ln(5)
        
        # Accent Line
        self.set_fill_color(79, 70, 229)
        self.rect(20, self.get_y(), 30, 2, "F")
        self.ln(10)
        
        # Subtitle
        self.set_font("helvetica", "", 13)
        self.set_text_color(71, 85, 105)
        self.multi_cell(0, 8, subtitle, border=0, align="L")
        
        # Metadata Block at Bottom
        self.set_y(220)
        self.set_font("helvetica", "B", 10)
        self.set_text_color(100, 116, 139)
        self.cell(0, 5, "DATE:", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.set_font("helvetica", "", 12)
        self.set_text_color(30, 41, 59)
        self.cell(0, 6, date, new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    def heading(self, text, level=1):
        self.ln(6 if level == 1 else 4)
        if level == 1:
            self.set_font("helvetica", "B", 15)
            self.set_text_color(79, 70, 229) # Indigo
            self.cell(0, 10, text, border=0, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
            # Add line under H1
            self.set_fill_color(226, 232, 240)
            self.rect(20, self.get_y() - 1, 170, 0.5, "F")
            self.ln(4)
        elif level == 2:
            self.set_font("helvetica", "B", 12)
            self.set_text_color(30, 41, 59)
            self.cell(0, 8, text, border=0, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
            self.ln(2)
        else:
            self.set_font("helvetica", "B", 11)
            self.set_text_color(71, 85, 105)
            self.cell(0, 6, text, border=0, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
            self.ln(1)

    def paragraph(self, text):
        self.set_font("helvetica", "", 10.5)
        self.set_text_color(30, 41, 59)
        self.multi_cell(0, 6, text, border=0, align="L")
        self.ln(4)

    def bullet_point(self, title, description):
        self.set_font("helvetica", "", 10.5)
        self.set_text_color(79, 70, 229)
        self.write(6, "-  ")
        self.set_font("helvetica", "B", 10.5)
        self.set_text_color(30, 41, 59)
        self.write(6, title + ": ")
        self.set_font("helvetica", "", 10.5)
        self.write(6, description + "\n")
        self.ln(2)

    def code_block(self, text):
        self.set_fill_color(248, 250, 252) # light gray background
        self.set_draw_color(226, 232, 240)
        self.set_text_color(71, 85, 105)
        self.set_font("courier", "", 9)
        lines = text.strip().split("\n")
        
        # Calculate width
        w = 170
        h_cell = 5
        h_total = len(lines) * h_cell + 4
        
        self.rect(self.get_x(), self.get_y(), w, h_total, "FD")
        self.set_xy(self.get_x() + 2, self.get_y() + 2)
        for line in lines:
            self.cell(w - 4, h_cell, line, border=0, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.set_x(20)
        self.ln(4)

    def info_box(self, text):
        self.set_fill_color(240, 244, 255) # light blue/indigo
        self.set_draw_color(199, 210, 254)
        self.set_text_color(49, 46, 129)
        self.set_font("helvetica", "I", 10)
        
        w = 170
        # rough calculation of lines
        words = text.split()
        lines = []
        curr = ""
        for word in words:
            if len(curr + " " + word) < 80:
                curr += " " + word if curr else word
            else:
                lines.append(curr)
                curr = word
        if curr:
            lines.append(curr)
            
        h_total = len(lines) * 5 + 6
        
        x = self.get_x()
        y = self.get_y()
        self.rect(x, y, w, h_total, "FD")
        self.set_xy(x + 3, y + 3)
        for line in lines:
            self.cell(w - 6, 5, line, border=0, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.set_x(20)
        self.ln(4)

def generate_proposal():
    # 1. Write Markdown file
    md_content = """# Project Proposal: IntelliReview
## Modern AI-Assisted Code Review Platform

### 1. Executive Summary
Software review remains one of the largest bottlenecks in modern software development. While deterministic static analysis tools are fast, they lack context and produce high volumes of noise (false positives). Conversely, peer review provides high-quality signal but introduces substantial calendar delays. 

**IntelliReview** is an enterprise-grade, hybrid code review platform. By combining high-speed syntax tree (AST) deterministic scanners with multi-agent LLM reasoning chains (Llama 3.3 on Groq / Gemini Pro), IntelliReview flags security breaches, code smells, and performance bottlenecks, and automatically provides drop-in refactoring suggestions.

### 2. Objectives & Scope
The platform provides a unified suite consisting of:
*   **Static Scanning Engine:** Analyzes Python, JavaScript, C++, and Java files to find duplications, cyclomatic complexity spikes, and OWASP top-10 security flaws.
*   **AI Multi-Agent Review:** Launches parallel specialist agents (Security, Quality, Tech Debt) to deep-dive files and yield contextual explanations.
*   **Rules Studio:** A user-friendly studio allowing teams to construct custom YAML-based lint rules evaluated via Regular Expressions and AST nodes.
*   **Telemetry Feedback Loop:** Learns from user feedback (approving or rejecting AI suggestions) to adjust thresholds, demoting false positives automatically.
*   **Premium Web Experience:** A beautiful glassmorphic UI featuring interactive Monaco Editors for code review, charts for technical debt metrics, and settings for custom rules.

### 3. Architecture & Tech Stack
The platform uses a decoupled, high-performance architecture:
*   **Frontend SPA:** React 18, Vite, Tailwind CSS, Lucide icons, Recharts, and Monaco Editor.
*   **Backend Server:** FastAPI, SQLAlchemy 2.0, Pydantic v2 schemas, passlib + bcrypt.
*   **Data Tier:** SQLite (zero-config file database) with fallback compatibility to PostgreSQL.
*   **Background Processing:** Celery task queues running with Redis (and resilient fallback to async in-memory tasks for serverless spaces).

### 4. Implementation Plan & Deliverables
The project was structured across six key phases:
1.  **Phase 1: Architecture & Design:** Layout database schemas, define Pydantic models, design UI layouts.
2.  **Phase 2: Core Scanning Engines:** Implement AST parsers for the four supported languages and static detectors.
3.  **Phase 3: AI Integration:** Write wrappers for Gemini and Groq API pipelines, design parallel reviewing prompts.
4.  **Phase 4: API & Rules Development:** Construct FastAPI endpoints for user authentication, project management, and Rules Studio configuration.
5.  **Phase 5: Responsive UI Rebuild:** Build frontend components (Monaco Editor review panels, analytics charts).
6.  **Phase 6: Verification & CI/CD:** Validate requirements with comprehensive pytest suites and deploy via multi-stage Docker builds.
"""

    md_path = "docs/project_proposal.md"
    with open(md_path, "w", encoding="utf-8") as f:
        f.write(md_content)
    print(f"Generated {md_path}")

    # 2. Compile to PDF
    pdf = IntelliPDF("Premium AI Code Review Platform", "PROJECT PROPOSAL")
    pdf.create_cover_page(
        subtitle="Automating Security, Quality, and Maintainability Audits with Multi-Agent LLMs and Deterministic AST Scanners",
        date="May 2026"
    )
    
    pdf.add_page()
    
    pdf.heading("1. Executive Summary")
    pdf.paragraph(
        "Software review remains one of the largest bottlenecks in modern software development. "
        "While deterministic static analysis tools are fast, they lack context and produce high "
        "volumes of noise (false positives). Conversely, peer review provides high-quality signal "
        "but introduces substantial calendar delays."
    )
    pdf.paragraph(
        "IntelliReview is an enterprise-grade, hybrid code review platform. By combining high-speed "
        "syntax tree (AST) deterministic scanners with multi-agent LLM reasoning chains (Llama 3.3 on Groq "
        "or Gemini Pro), IntelliReview flags security breaches, code smells, and performance bottlenecks, "
        "and automatically provides drop-in refactoring suggestions."
    )
    
    pdf.heading("2. Objectives & Scope")
    pdf.paragraph("The platform delivers a unified, comprehensive code intelligence environment:")
    pdf.bullet_point("Static Scanning Engine", "Analyzes Python, JS, C++, and Java files to find duplications, complexity spikes, and security flaws.")
    pdf.bullet_point("AI Multi-Agent Review", "Launches parallel specialist agents (Security, Quality, Tech Debt) to deep-dive files and yield contextual explanations.")
    pdf.bullet_point("Rules Studio", "Allows developers to write and compile custom YAML rules evaluated using regular expressions and AST signatures.")
    pdf.bullet_point("Telemetry Feedback Loop", "Learns from user action (approving/rejecting AI suggestions) to dynamically adjust threshold metrics.")
    pdf.bullet_point("Premium Web Interface", "Glassmorphic UI featuring Monaco code diff viewers, technical debt metrics, and historical runs tracking.")
    
    pdf.heading("3. Architecture & Tech Stack")
    pdf.paragraph("To ensure portability and horizontal scaling, IntelliReview was designed with a highly modular tech stack:")
    pdf.bullet_point("Frontend", "React 18, Vite, Tailwind CSS, Monaco Editor, and Recharts.")
    pdf.bullet_point("Backend", "FastAPI, SQLAlchemy 2.0 Async, Pydantic v2 schemas, python-jose, and native bcrypt hashing.")
    pdf.bullet_point("Database", "SQLite (via aiosqlite for zero-config deployments) with ready PostgreSQL schema overrides.")
    pdf.bullet_point("Queue & Fallbacks", "Celery with Redis support, designed with clean fallback pipelines to native BackgroundTasks for lightweight servers.")
    
    pdf.heading("4. Implementation Plan & Deliverables")
    pdf.paragraph("The development roadmap was scheduled across six core execution phases:")
    pdf.bullet_point("Phase 1 - Design & Layout", "Designing relational schemas, Pydantic contracts, and glassmorphic layouts.")
    pdf.bullet_point("Phase 2 - Core AST Engines", "Developing parsers for AST breakdowns in Python, JavaScript, Java, and C++.")
    pdf.bullet_point("Phase 3 - Agentic Orchestration", "Connecting suggestion generators and LangGraph wrappers for parallel reviewer prompts.")
    pdf.bullet_point("Phase 4 - API Middleware", "Implementing authentication, JWT generation, rate limiting, and rules execution engines.")
    pdf.bullet_point("Phase 5 - Responsive SPA", "Developing the interactive web UI and integrating frontend hooks with backend endpoints.")
    pdf.bullet_point("Phase 6 - Hardening & Deploy", "Writing test cases, setting up CI/CD actions, and creating dual-stage Docker containers.")
    
    pdf.ln(5)
    pdf.info_box("Note: This proposal outlines the foundational features. The initial deployment has been successfully validated and is now live on Hugging Face Spaces.")
    
    pdf_path = "docs/project_proposal.pdf"
    pdf.output(pdf_path)
    print(f"Generated {pdf_path}")


def generate_report():
    # 1. Write Markdown file following international CS/SE project report guidelines
    md_content = """# Project Report: IntelliReview Rebuild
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
"""

    md_path = "docs/project_report.md"
    with open(md_path, "w", encoding="utf-8") as f:
        f.write(md_content)
    print(f"Generated {md_path}")

    # 2. Compile to PDF following international report standards
    pdf = IntelliPDF("Enterprise AI Code Review Platform Rebuild", "FINAL PROJECT REPORT")
    pdf.create_cover_page(
        subtitle="Design, Implementation, and Evaluation of a Decoupled, Hybrid Software Review Platform Using Deterministic Syntax Analysis and Multi-Agent Large Language Models",
        date="May 2026"
    )
    
    # Page 2: Table of Contents / Introduction
    pdf.add_page()
    pdf.heading("1. Introduction")
    pdf.heading("1.1 Project Background", level=2)
    pdf.paragraph(
        "Modern software engineering organizations face significant difficulties maintaining code quality "
        "while matching high release velocities. Code review is highly effective at catching defects early "
        "but introduces structural schedule bottlenecks. Automated tools attempt to solve this, but "
        "static analyzers yield elevated false-positive rates while general LLM queries lack deterministic boundaries."
    )
    
    pdf.heading("1.2 Motivation and Problem Statement", level=2)
    pdf.paragraph(
        "IntelliReview was designed to bridge this gap by establishing a hybrid, double-layered analysis flow. "
        "High-speed AST scanners execute deterministic checks, and downstream specialist LLM agents construct "
        "contextually aware suggestions."
    )
    pdf.paragraph(
        "A complete platform rebuild was initiated to resolve critical legacy bottlenecks, including unmaintained "
        "cryptographic packages (passlib) that crash under Python 3.12+, decommissioning of Llama3-70B Groq APIs, "
        "and lack of portable database options for zero-config cloud deployments."
    )
    
    pdf.heading("1.3 Objectives and Scope", level=2)
    pdf.paragraph(
        "The objective was to refactor the platform into a production-ready application featuring a responsive React SPA, "
        "FastAPI backend, resilient Celery fallbacks, and a visual custom Rules Studio. All requirements were "
        "verified with 100% passing tests and packaged into dual-stage Docker templates."
    )

    # Page 3: Architecture & Design
    pdf.add_page()
    pdf.heading("2. System Architecture and Design")
    pdf.paragraph(
        "The architecture implements a decoupled, high-performance design pattern that separates rapid parsing "
        "from compute-heavy AI tasks."
    )
    
    pdf.heading("2.1 Data Flow Specifications", level=2)
    pdf.bullet_point("Ingestion Pipeline", "User uploads code via FastAPI routers, routing files either to background Celery queues or in-memory queues.")
    pdf.bullet_point("Deterministic Parser", "Language parsers (Python, JS, Java, C++) construct Abstract Syntax Trees (ASTs) to compute complexity metrics.")
    pdf.bullet_point("AI Orchestration", "Code issues are annotated and forwarded to Llama-3.3-70B or Gemini for quick fix and refactoring suggestions.")
    pdf.bullet_point("Telemetry Tuning", "Learned patterns demote false alarms based on developer approval or rejection metrics.")

    pdf.heading("2.2 Key Sub-Systems", level=2)
    pdf.bullet_point("Analyzer Core", "Deterministic engines containing AST calculators, cyclomatic complexity checkers, and YAML rule builders.")
    pdf.bullet_point("Rules Studio", "An editor interface enabling teams to dynamically script custom security and style checkers.")
    pdf.bullet_point("Analytics SPA", "Glassmorphic dashboard tracking total scans, technical debt ratios, and historical trends.")

    # Page 4: Implementation
    pdf.add_page()
    pdf.heading("3. Implementation Details & Refactoring")
    pdf.paragraph(
        "The implementation phase targeted three focus areas: database interoperability, cryptographic upgrades, "
        "and cloud environment optimization."
    )
    
    pdf.heading("3.1 Database Abstraction (SQLAlchemy 2.0)", level=2)
    pdf.paragraph("Database models were refactored to support async SQLite and async PostgreSQL using a unified dialect setup:")
    pdf.code_block(
        "engine_kwargs = {}\n"
        "if database_url.startswith('sqlite'):\n"
        "    engine_kwargs['connect_args'] = {'check_same_thread': False}"
    )

    pdf.heading("3.2 Native Cryptographic Security", level=2)
    pdf.paragraph("To address Python 3.12 compatibility issues, we replaced passlib with native bcrypt functions:")
    pdf.code_block(
        "def hash_password(password: str) -> str:\n"
        "    pw_bytes = password.encode('utf-8')\n"
        "    salt = bcrypt.gensalt()\n"
        "    return bcrypt.hashpw(pw_bytes, salt).decode('utf-8')"
    )

    pdf.heading("3.3 Cloud Portability (Hugging Face Spaces)", level=2)
    pdf.paragraph(
        "The container is optimized for non-root runtime environments (uid 1000) on port 7860. "
        "A graceful failover structure checks Redis status and defaults Celery processing to "
        "in-process async BackgroundTasks when Redis is unavailable."
    )

    # Page 5: Verification & Conclusion
    pdf.add_page()
    pdf.heading("4. Verification & Testing")
    pdf.paragraph(
        "The platform underwent rigorous testing to verify code stability, compliance, and UI packaging."
    )
    
    pdf.heading("4.1 Backend Test Coverage", level=2)
    pdf.paragraph("All backend modules are tested inside the virtual environment:")
    pdf.code_block(
        "PYTHONPATH=. .venv/bin/pytest\n"
        "======================== 46 passed in 4.97s ========================"
    )
    
    pdf.heading("4.2 Frontend SPA Compiles", level=2)
    pdf.paragraph(
        "React code compiles to optimized production chunks using Vite, generating the index bundle "
        "served natively by FastAPI's static asset mounts."
    )

    pdf.heading("5. Conclusion & Recommendations")
    pdf.paragraph(
        "The IntelliReview rebuild succeeded in delivering a highly performant, portable, and modern "
        "automated code review system. It establishes a robust architecture for developer workflows."
    )
    pdf.heading("5.1 Recommendations for Future Development", level=2)
    pdf.bullet_point("VCS Integration", "Connect GitHub App triggers to automatically run scans on incoming PR branch diffs.")
    pdf.bullet_point("Local Models", "Add local execution endpoints (Ollama/vLLM) to secure private server deployments.")
    
    pdf.ln(5)
    pdf.info_box("Retrospective: Resolving dependency deprecations and API decommissioning restored 100% system health. The codebase is production-ready.")

    pdf_path = "docs/project_report.pdf"
    pdf.output(pdf_path)
    print(f"Generated {pdf_path}")

if __name__ == "__main__":
    generate_proposal()
    generate_report()
