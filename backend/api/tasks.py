import asyncio
import logging
import os
import shutil
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from celery import shared_task

from backend.analyzer.detectors.scanners import (
    ComplexityAnalyzer,
    DuplicationDetector,
    QualityDetector,
    SecurityScanner,
)
from backend.analyzer.feedback.severity_orchestrator import SeverityOrchestrator
from backend.api import llm_service
from backend.api.models import Analysis
from backend.ml_models.agents.parallel_agents import MultiAgentOrchestrator
from backend.ml_models.generators.suggestion_generator import SuggestionGenerator

logger = logging.getLogger(__name__)

# Map extensions to languages
EXT_MAP = {
    ".py": "python",
    ".js": "javascript",
    ".jsx": "javascript",
    ".ts": "javascript",
    ".tsx": "javascript",
    ".java": "java",
    ".cpp": "cpp",
    ".cc": "cpp",
    ".c": "cpp",
    ".h": "cpp",
    ".hpp": "cpp",
}


def run_async(coro):
    """Helper to run async coroutines synchronously in Celery worker thread."""
    try:
        loop = asyncio.get_event_loop()
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
    return loop.run_until_complete(coro)


async def _run_analysis_pipeline(
    db_session_async: Any,
    code: str,
    language: str,
    filepath: str,
    user_id: int,
    project_id: int | None
) -> dict[str, Any]:
    """Asynchronous core analysis runner combining static scans, custom rules, and multi-agent AI."""
    start_time = time.time()
    
    # 1. Run deterministic scanners in parallel
    comp_scanner = ComplexityAnalyzer()
    dup_detector = DuplicationDetector()
    sec_scanner = SecurityScanner()
    qual_detector = QualityDetector()
    
    metrics = comp_scanner.analyze(code, language)
    duplications = dup_detector.detect(code)
    security_issues = sec_scanner.scan(code, filepath, language)
    quality_issues = qual_detector.detect(code, filepath, language)

    # Convert duplications to standard issues
    dup_issues = []
    for d in duplications:
        dup_issues.append({
            "type": "code_duplication",
            "severity": "medium",
            "line": d["block2_start"],
            "message": f"Duplicate block matched line {d['block1_start']} ({d['lines_count']} lines matching).",
            "suggestion": "Extract matching patterns to general reusable methods."
        })

    # Combine static findings
    raw_findings = security_issues + quality_issues + dup_issues

    # 2. Parallel AI Multi-Agent Audit (user's saved LLM config if any)
    user_llm_config = await llm_service.resolve_default_runtime_config(db_session_async, user_id)
    agent_orchestrator = MultiAgentOrchestrator(user_llm_config)
    try:
        ai_findings = await agent_orchestrator.run_parallel_analysis(code, language)
        raw_findings.extend(ai_findings)
    except Exception as e:  # noqa: BLE001 - an AI audit failure must not fail the background task; deterministic findings still stand without it.

        logger.warning(f"Multi-agent review failed: {e}")

    # Generate stable IDs
    for issue in raw_findings:
        if not issue.get("id"):
            import hashlib
            raw_hash = f"{issue.get('type')}:{issue.get('line')}:{issue.get('message')}"
            issue["id"] = hashlib.sha256(raw_hash.encode()).hexdigest()[:12]

    # 3. Severity Calibration & Ignored Rules check
    orchestrator = SeverityOrchestrator(db_session_async)
    calibrated = await orchestrator.calibrate(project_id, user_id, raw_findings)

    # 4. Generate general AI file summary overview
    generator = SuggestionGenerator(user_llm_config)
    try:
        ai_overview = await generator.generate_general_review_async(code, calibrated, language)
        if ai_overview:
            calibrated.insert(0, {
                "id": "ai-general-summary",
                "type": "ai_overview",
                "severity": "info",
                "line": 0,
                "message": "Executive AI File Review",
                "suggestion": ai_overview
            })
    # The AI overview is best-effort; its failure must not fail the
    # background task.
    except Exception:

        logger.warning("AI overview generation failed", exc_info=True)

    # 5. Generate Auto-Fix patches if critical items exist
    auto_fixes = []
    criticals = [i for i in calibrated if i.get("severity") in ["critical", "high"]]
    if criticals:
        try:
            fix_patch = await generator.generate_auto_fix_async(code, criticals, language, filepath)
            if fix_patch:
                auto_fixes.append(fix_patch)
        # Auto-fix generation is best-effort; its failure must not
        # fail the background task.
        except Exception:

            logger.warning("Auto-fix generation failed", exc_info=True)

    return {
        "issues": calibrated,
        "metrics": metrics,
        "processing_time": round(time.time() - start_time, 2),
        "auto_fixes": auto_fixes
    }


def _process_upload_sync_core(task_id: str, user_id: int, project_id: int | None, update_status_func=None) -> dict[str, Any]:
    """Synchronous core that runs either inside Celery context or local BackgroundTasks fallback."""
    upload_dir = os.path.join("scratch", "uploads", task_id)
    if not os.path.exists(upload_dir):
        raise FileNotFoundError(f"Upload path not found: {upload_dir}")

    # Find all source files recursively
    scannable_files = []
    for root, _, filenames in os.walk(upload_dir):
        for fname in filenames:
            ext = os.path.splitext(fname)[1].lower()
            if ext in EXT_MAP:
                rel_path = os.path.relpath(os.path.join(root, fname), upload_dir)
                scannable_files.append((os.path.join(root, fname), rel_path, EXT_MAP[ext]))

    if not scannable_files:
        # Clean up
        shutil.rmtree(upload_dir, ignore_errors=True)
        return {"scanned": 0, "issues": 0, "message": "No scannable files found."}

    total_files = len(scannable_files)
    processed = 0
    total_issues_found = 0

    # Process each file and record analysis
    # We query the DB using standard SQLAlchemy sync engine for transaction safety inside threads
    
    # We'll need an async DB session to call SeverityOrchestrator
    # We can bridge this by running the orchestrator calibration inside an event loop
    from backend.api.database import async_session_maker
    
    async def process_file_async(full_path, rel_path, language):
        code = await asyncio.to_thread(
            Path(full_path).read_text, encoding="utf-8", errors="ignore"
        )

        async with async_session_maker() as async_db:
            res = await _run_analysis_pipeline(
                async_db, code, language, rel_path, user_id, project_id
            )
            
            # Save Analysis Record
            import hashlib
            code_hash = hashlib.sha256(code.encode()).hexdigest()
            
            analysis = Analysis(
                user_id=user_id,
                project_id=project_id,
                file_path=rel_path,
                language=language,
                code_hash=code_hash,
                original_code=code,
                status="SUCCESS",
                issues=res["issues"],
                metrics=res["metrics"],
                processing_time=res["processing_time"],
                completed_at=datetime.now(UTC)
            )
            async_db.add(analysis)
            await async_db.commit()
            
            return len(res["issues"])

    try:
        for full_path, rel_path, language in scannable_files:
            if update_status_func:
                update_status_func("PROGRESS", {
                    "current": processed,
                    "total": total_files,
                    "status": f"Analyzing {rel_path} ({processed + 1}/{total_files})"
                })
            
            issues_count = run_async(process_file_async(full_path, rel_path, language))
            processed += 1
            total_issues_found += issues_count

    finally:
        # Clean up temporary upload dir
        shutil.rmtree(upload_dir, ignore_errors=True)

    return {
        "scanned_files_count": total_files,
        "total_issues_found": total_issues_found,
        "status": "COMPLETED",
        "finished_at": datetime.now(UTC).isoformat()
    }


@shared_task(bind=True)
def process_upload_task(self, task_id: str, user_id: int, project_id: int | None = None) -> dict[str, Any]:
    """Celery task running directory code review pipelines."""
    
    def update_celery_status(state_name, meta_dict):
        self.update_state(state=state_name, meta=meta_dict)

    return _process_upload_sync_core(task_id, user_id, project_id, update_status_func=update_celery_status)
