import asyncio
import hashlib
import logging
import secrets
import time
from datetime import UTC, datetime
from typing import Any

import httpx
import regex
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.analyzer.detectors.scanners import (
    ComplexityAnalyzer,
    DuplicationDetector,
    QualityDetector,
    SecurityScanner,
)
from backend.analyzer.detectors.verification import verify_findings
from backend.analyzer.feedback.finding_history import annotate_repeats
from backend.analyzer.feedback.severity_orchestrator import SeverityOrchestrator
from backend.analyzer.rules.custom_rules import CustomRuleEngine
from backend.api import llm_service
from backend.api.auth import (
    create_access_token,
    create_refresh_token,
    generate_raw_api_key,
    get_current_user,
    hash_api_key,
    hash_password,
    verify_password,
)
from backend.api.database import get_async_db
from backend.api.limiter import ANALYSIS_RATE_LIMIT, AUTH_RATE_LIMIT, limiter
from backend.api.models import (
    Analysis,
    ApiKey,
    AuditLog,
    CustomRule,
    Feedback,
    IgnoredRule,
    Project,
    RepoSnapshot,
    User,
)
from backend.api.schemas import (
    AnalysisRequest,
    AnalysisResponse,
    ApiKeyCreate,
    ApiKeyResponse,
    ApiSurfaceRequest,
    AutoFix,
    ChangelogRequest,
    CrossfileVerifyRequest,
    CustomRuleCreate,
    CustomRuleResponse,
    FeedbackCreate,
    GateEvaluateRequest,
    GitHistoryRequest,
    HypothesizeFixRequest,
    HypothesizeFixResponse,
    Issue,
    LlmConfigCreate,
    LlmConfigUpdate,
    LlmTestRequest,
    ManifestRequest,
    PasswordChange,
    ProjectCreate,
    ProjectResponse,
    ProjectUpdate,
    RepoAnalyzeRequest,
    RepoAnalyzeResponse,
    RepoDiffReviewRequest,
    RepoExploreRequest,
    RepoFilesRequest,
    RepoSnapshotCreate,
    ReviewerSuggestionsRequest,
    TestSuggestionsRequest,
    Token,
    UserCreate,
    UserLogin,
    UserResponse,
)
from backend.api.schemas import (
    Metrics as SchemaMetrics,
)
from backend.config.settings import settings
from backend.ml_models.agents.parallel_agents import MultiAgentOrchestrator
from backend.ml_models.generators.suggestion_generator import SuggestionGenerator
from backend.ml_models.llm_client import ping_llm
from backend.ml_models.pattern_learner import PatternLearner
from backend.repo_intel import SourceFile, analyze_repository
from backend.repo_intel.api_surface import compare_api_surface
from backend.repo_intel.attack_surface import analyze_attack_surface
from backend.repo_intel.changelog import draft_changelog
from backend.repo_intel.crossfile_taint import verify_crossfile_findings
from backend.repo_intel.diff_intel import analyze_diff
from backend.repo_intel.explorer import explore_repository
from backend.repo_intel.gate import evaluate_gate
from backend.repo_intel.git_history import analyze_git_history, suggest_reviewers
from backend.repo_intel.manifests import analyze_manifest
from backend.repo_intel.onboarding import analyze_onboarding
from backend.repo_intel.test_suggest import suggest_tests

logger = logging.getLogger(__name__)

router = APIRouter()


async def write_audit_log(db: AsyncSession, user_id: int | None, action: str, details: dict[str, Any], request: Request):
    """Helper to record audit events."""
    ip = request.client.host if request.client else None
    audit = AuditLog(
        user_id=user_id,
        action=action,
        details=details,
        ip_address=ip
    )
    db.add(audit)
    await db.commit()


_VALID_SEVERITIES = {"critical", "high", "medium", "low", "info"}


def normalize_finding(finding: Any) -> dict[str, Any] | None:
    """Coerce a finding (static or LLM-generated) into the Issue contract.

    LLM output is untrusted: a missing or non-numeric ``line`` used to raise
    inside ``Issue(**i)`` and turn a whole analysis into a 500. Invalid
    findings are dropped instead; valid fields are coerced.
    """
    if not isinstance(finding, dict):
        return None
    message = str(finding.get("message") or "").strip()
    if not message:
        return None
    try:
        line = int(finding.get("line", 0))
    except (TypeError, ValueError):
        line = 0
    severity = str(finding.get("severity") or "info").lower()
    if severity not in _VALID_SEVERITIES:
        severity = "info"
    # Confidence is model/rule-asserted: coerce to a clamped float so a
    # string or 8500 (%-style) value can never reach the Issue schema.
    try:
        confidence = float(finding.get("confidence"))  # type: ignore[arg-type]
    except (TypeError, ValueError):
        confidence = 0.5
    confidence = max(0.0, min(1.0, confidence))
    source = str(finding.get("source") or "heuristic").lower()
    if source not in {"deterministic", "heuristic", "ai", "demo"}:
        source = "heuristic"
    # AI confidence is an unverified claim; cap it so it can never outrank
    # deterministic evidence numerically.
    if source == "ai":
        confidence = min(confidence, 0.8)
    try:
        end_line = int(finding["end_line"]) if finding.get("end_line") is not None else None
    except (TypeError, ValueError):
        end_line = None
    if end_line is not None and end_line < max(line, 0):
        end_line = None
    return {
        **finding,
        "type": str(finding.get("type") or "general"),
        "severity": severity,
        "line": max(line, 0),
        "message": message,
        "suggestion": str(finding.get("suggestion") or ""),
        "confidence": confidence,
        "source": source,
        "rule_id": str(finding.get("rule_id") or finding.get("type") or "general"),
        "end_line": end_line,
        "evidence": (str(finding["evidence"])[:300] if finding.get("evidence") else None),
        # Server-assigned ids only: LLM-supplied ids are not trusted.
        "id": str(finding.get("id") or hashlib.sha256(
            f"{finding.get('type')}:{line}:{message}".encode()).hexdigest()[:12]),
    }


_SOURCE_RANK = {"deterministic": 0, "heuristic": 1, "ai": 2, "demo": 3}


def dedupe_findings(findings: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """One finding per (rule, line): the best evidence tier wins.

    Deterministic (AST-verified) beats heuristic (pattern) beats AI
    (model-asserted). Prevents double-counting the same issue reported
    by two engines (e.g. scanner CWE-89 and model CWE-89 on one line).
    """
    best: dict[tuple[int, str], dict[str, Any]] = {}
    order: list[tuple[int, str]] = []
    for finding in findings:
        key = (int(finding.get("line") or 0), str(finding.get("type") or "").upper())
        rank = _SOURCE_RANK.get(str(finding.get("source") or "heuristic"), 1)
        if key not in best:
            best[key] = finding
            order.append(key)
        elif rank < _SOURCE_RANK.get(str(best[key].get("source") or "heuristic"), 1):
            best[key] = finding
    return [best[key] for key in order]


# =============================================================================
# AUTHENTICATION
# =============================================================================

@router.post("/auth/register", response_model=Token, status_code=status.HTTP_201_CREATED)
@limiter.limit(AUTH_RATE_LIMIT)
async def register(request: Request, data: UserCreate, db: AsyncSession = Depends(get_async_db)):
    # Check if user exists
    stmt = select(User).where(User.email == data.email)
    res = await db.execute(stmt)
    if res.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Email is already registered")

    user = User(email=data.email, hashed_password=hash_password(data.password))
    db.add(user)
    await db.commit()
    await db.refresh(user)

    await write_audit_log(db, user.id, "USER_REGISTER", {"email": user.email}, request)

    access = create_access_token(user.email)
    refresh = create_refresh_token(user.email)
    return Token(access_token=access, refresh_token=refresh)


@router.post("/auth/login", response_model=Token)
@limiter.limit(AUTH_RATE_LIMIT)
async def login(request: Request, data: UserLogin, db: AsyncSession = Depends(get_async_db)):
    stmt = select(User).where(User.email == data.email)
    res = await db.execute(stmt)
    user = res.scalar_one_or_none()
    
    if not user or not verify_password(data.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid email or password")

    await write_audit_log(db, user.id, "USER_LOGIN", {"email": user.email}, request)

    access = create_access_token(user.email)
    refresh = create_refresh_token(user.email)
    return Token(access_token=access, refresh_token=refresh)


@router.post("/auth/refresh", response_model=Token)
@limiter.limit(AUTH_RATE_LIMIT)
async def refresh(request: Request, data: dict[str, str], db: AsyncSession = Depends(get_async_db)):
    refresh_token = data.get("refresh_token")
    if not refresh_token:
        raise HTTPException(status_code=400, detail="Refresh token is required")

    from jose import JWTError, jwt
    try:
        payload = jwt.decode(refresh_token, settings.SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
        email = payload.get("sub")
        is_refresh = payload.get("refresh")
        if not email or not is_refresh:
            raise HTTPException(status_code=401, detail="Invalid token payload")
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid or expired token")

    stmt = select(User).where(User.email == email)
    res = await db.execute(stmt)
    user = res.scalar_one_or_none()
    if not user or not user.is_active:
        raise HTTPException(status_code=401, detail="User not found")

    access = create_access_token(user.email)
    refresh = create_refresh_token(user.email)
    return Token(access_token=access, refresh_token=refresh)


@router.get("/auth/me", response_model=UserResponse)
async def get_me(current_user: User = Depends(get_current_user)):
    return current_user


@router.post("/auth/github", response_model=Token)
@limiter.limit(AUTH_RATE_LIMIT)
async def github_oauth(request: Request, payload: dict[str, str], db: AsyncSession = Depends(get_async_db)):
    """Exchange a GitHub OAuth *code* for an account.

    Requires GITHUB_CLIENT_ID/GITHUB_CLIENT_SECRET to be configured; the
    previous implementation logged every caller into a shared mock account,
    which was an authentication bypass.
    """
    code = payload.get("code")
    if not code:
        raise HTTPException(status_code=400, detail="Code parameter required")
    if not settings.GITHUB_CLIENT_ID or not settings.GITHUB_CLIENT_SECRET:
        raise HTTPException(
            status_code=503,
            detail="GitHub OAuth is not configured on this server",
        )

    async with httpx.AsyncClient(timeout=15) as client:
        token_response = await client.post(
            "https://github.com/login/oauth/access_token",
            headers={"Accept": "application/json"},
            data={
                "client_id": settings.GITHUB_CLIENT_ID,
                "client_secret": settings.GITHUB_CLIENT_SECRET,
                "code": code,
            },
        )
        gh_token = token_response.json().get("access_token") if token_response.status_code == 200 else None
        if not gh_token:
            raise HTTPException(status_code=401, detail="GitHub rejected the OAuth code")

        user_response = await client.get(
            "https://api.github.com/user",
            headers={"Authorization": f"Bearer {gh_token}", "Accept": "application/vnd.github+json"},
        )
        if user_response.status_code != 200:
            raise HTTPException(status_code=401, detail="Could not read the GitHub profile")
        profile = user_response.json()

        email = profile.get("email")
        if not email:
            emails_response = await client.get(
                "https://api.github.com/user/emails",
                headers={"Authorization": f"Bearer {gh_token}", "Accept": "application/vnd.github+json"},
            )
            if emails_response.status_code == 200:
                primary = next(
                    (item["email"] for item in emails_response.json()
                     if item.get("primary") and item.get("verified")),
                    None,
                )
                email = primary
    if not email:
        raise HTTPException(status_code=400, detail="GitHub account has no verified email address")

    stmt = select(User).where(User.email == email)
    res = await db.execute(stmt)
    user = res.scalar_one_or_none()
    if not user:
        # Random, unusable local password: this account authenticates via GitHub.
        user = User(email=email, hashed_password=hash_password(secrets.token_urlsafe(48)))
        db.add(user)
        await db.commit()
        await db.refresh(user)

    await write_audit_log(db, user.id, "GITHUB_LOGIN", {"email": user.email}, request)

    access = create_access_token(user.email)
    refresh = create_refresh_token(user.email)
    return Token(access_token=access, refresh_token=refresh)


# =============================================================================
# PROJECTS
# =============================================================================

@router.get("/projects", response_model=list[ProjectResponse])
async def get_projects(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_async_db)):
    stmt = select(Project).where(Project.user_id == current_user.id).order_by(Project.created_at.desc())
    res = await db.execute(stmt)
    return res.scalars().all()


@router.post("/projects", response_model=ProjectResponse, status_code=status.HTTP_201_CREATED)
async def create_project(data: ProjectCreate, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_async_db)):
    project = Project(
        user_id=current_user.id,
        name=data.name,
        description=data.description,
        repository_url=data.repository_url,
        plan_md=data.plan_md or "# Analysis Plan\n\n- Define custom rules or severity overrides here.\n"
    )
    db.add(project)
    await db.commit()
    await db.refresh(project)
    return project


@router.patch("/projects/{project_id}", response_model=ProjectResponse)
async def update_project(project_id: int, data: ProjectUpdate, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_async_db)):
    stmt = select(Project).where(Project.id == project_id, Project.user_id == current_user.id)
    res = await db.execute(stmt)
    project = res.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    if data.name is not None:
        project.name = data.name
    if data.description is not None:
        project.description = data.description
    if data.repository_url is not None:
        project.repository_url = data.repository_url
    if data.plan_md is not None:
        project.plan_md = data.plan_md

    await db.commit()
    await db.refresh(project)
    return project


@router.delete("/projects/{project_id}")
async def delete_project(project_id: int, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_async_db)):
    stmt = select(Project).where(Project.id == project_id, Project.user_id == current_user.id)
    res = await db.execute(stmt)
    project = res.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    await db.delete(project)
    await db.commit()
    return {"message": "Project deleted successfully"}


@router.get("/projects/{project_id}/custom-rules", response_model=list[CustomRuleResponse])
async def get_project_custom_rules(project_id: int, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_async_db)):
    # Check project ownership
    p_stmt = select(Project).where(Project.id == project_id, Project.user_id == current_user.id)
    p_res = await db.execute(p_stmt)
    if not p_res.scalar_one_or_none():
         raise HTTPException(status_code=404, detail="Project not found")

    stmt = select(CustomRule).where(CustomRule.project_id == project_id)
    res = await db.execute(stmt)
    return res.scalars().all()


@router.post("/projects/{project_id}/custom-rules", response_model=CustomRuleResponse)
async def create_project_custom_rule(project_id: int, data: CustomRuleCreate, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_async_db)):
    p_stmt = select(Project).where(Project.id == project_id, Project.user_id == current_user.id)
    p_res = await db.execute(p_stmt)
    if not p_res.scalar_one_or_none():
         raise HTTPException(status_code=404, detail="Project not found")

    rule = CustomRule(
        project_id=project_id,
        name=data.name,
        definition_yaml=data.definition_yaml
    )
    db.add(rule)
    await db.commit()
    await db.refresh(rule)
    return rule


# =============================================================================
# REVIEW ENGINE
# =============================================================================

@router.post("/review/analyze", response_model=AnalysisResponse)
@limiter.limit(ANALYSIS_RATE_LIMIT)
async def analyze_snippet(request: Request, data: AnalysisRequest, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_async_db)):
    start_time = time.time()
    
    # Validation checks
    line_count = len(data.code.splitlines())
    if line_count > settings.MAX_FILE_SIZE_LINES:
        raise HTTPException(status_code=400, detail=f"File too large. Max supported is {settings.MAX_FILE_SIZE_LINES} lines.")
    if len(data.code.encode("utf-8")) > settings.MAX_FILE_SIZE_BYTES:
        raise HTTPException(status_code=400, detail=f"File too large. Max supported is {settings.MAX_FILE_SIZE_BYTES // 1024} KiB.")

    if data.project_id is not None:
        project_res = await db.execute(
            select(Project).where(Project.id == data.project_id, Project.user_id == current_user.id)
        )
        if project_res.scalar_one_or_none() is None:
            raise HTTPException(status_code=404, detail="Project not found")

    lang = data.language or "python"
    filepath = data.file_path or "snippet.py"

    # Save initial pending analysis record
    code_hash = hashlib.sha256(data.code.encode()).hexdigest()
    analysis = Analysis(
        user_id=current_user.id,
        project_id=data.project_id,
        file_path=filepath,
        language=lang,
        code_hash=code_hash,
        original_code=data.code,
        status="PENDING"
    )
    db.add(analysis)
    await db.commit()
    await db.refresh(analysis)

    try:
        # Run Static Engine
        comp_scanner = ComplexityAnalyzer()
        dup_detector = DuplicationDetector()
        sec_scanner = SecurityScanner()
        qual_detector = QualityDetector()

        metrics_data = comp_scanner.analyze(data.code, lang)
        duplications = dup_detector.detect(data.code)
        security_issues = sec_scanner.scan(data.code, filepath, lang)
        quality_issues = qual_detector.detect(data.code, filepath, lang)

        dup_issues = [{
            "id": f"dup-{d['block1_start']}-{d['block2_start']}",
            "type": "code_duplication",
            "severity": "medium",
            "line": d["block2_start"],
            "end_line": d["block2_start"] + d.get("lines_count", 1) - 1,
            "message": f"Duplicate code from line {d['block1_start']}.",
            "suggestion": "Extract matching code blocks to reusable methods.",
            "confidence": 0.7,
            "source": "heuristic",
            "rule_id": "code_duplication",
        } for d in duplications]

        raw_findings = security_issues + quality_issues + dup_issues

        # Evaluate Project Custom Rules
        if data.project_id:
            rules_stmt = select(CustomRule).where(CustomRule.project_id == data.project_id)
            rules_res = await db.execute(rules_stmt)
            for custom_rule in rules_res.scalars().all():
                engine = CustomRuleEngine(rules_yaml=custom_rule.definition_yaml)
                # Regex work is CPU-bound with an internal time budget;
                # keep it off the event loop.
                findings = await asyncio.to_thread(engine.evaluate, data.code, filepath, lang)
                raw_findings.extend(findings)

        # Run Parallel AI Auditing. The user's own saved LLM configuration
        # (BYOK) takes precedence over the server environment; with neither,
        # the AI layer runs in labelled demo mode.
        user_llm_config = await llm_service.resolve_default_runtime_config(db, current_user.id)
        agent_orchestrator = MultiAgentOrchestrator(user_llm_config)
        try:
            ai_findings = await agent_orchestrator.run_parallel_analysis(data.code, lang)
            raw_findings.extend(ai_findings)
        except Exception as e:  # noqa: BLE001 - an AI audit failure must not fail the analysis; deterministic findings still stand without it.

            logger.warning(f"AI review analysis failed: {e}")

        # Inject unique IDs
        for issue in raw_findings:
            if not issue.get("id"):
                raw_str = f"{issue.get('type')}:{issue.get('line')}:{issue.get('message')}"
                issue["id"] = hashlib.sha256(raw_str.encode()).hexdigest()[:12]

        # Normalise BEFORE calibration: LLM output is untrusted, and the
        # calibrator assumes string severity/message. Dedupe next so an
        # AI restatement of a verified finding can't double-count.
        normalised_findings = [
            normalised for finding in raw_findings
            if (normalised := normalize_finding(finding)) is not None
        ]
        normalised_findings = dedupe_findings(normalised_findings)

        # Dataflow-lite verification: stamp verifiable security findings with
        # a confirmed/sanitized/unconfirmed/unknown verdict. Enrichment only —
        # findings are never removed or re-severitised here.
        normalised_findings = verify_findings(data.code, lang, normalised_findings)

        # Calibrate & filter via Orchestrator
        orchestrator = SeverityOrchestrator(db)
        calibrated_findings = await orchestrator.calibrate(data.project_id, current_user.id, normalised_findings)

        # Historical-finding awareness: annotate repeats vs this user's
        # earlier scans of the same file (same project scope). Suppression
        # only when explicitly requested via options.suppress_repeats.
        suppressed_repeats = 0
        history_stmt = (
            select(Analysis.id, Analysis.issues, Analysis.created_at, Analysis.file_path)
            .where(Analysis.user_id == current_user.id, Analysis.id != analysis.id, Analysis.file_path == filepath)
            .order_by(Analysis.created_at.desc())
            .limit(50)
        )
        if data.project_id is not None:
            history_stmt = history_stmt.where(Analysis.project_id == data.project_id)
        else:
            history_stmt = history_stmt.where(Analysis.project_id.is_(None))
        history_rows = (await db.execute(history_stmt)).all()
        previous_issues = [(row.id, row.created_at, row.issues or []) for row in history_rows]
        calibrated_findings, _repeat_count = annotate_repeats(calibrated_findings, previous_issues)
        if bool((data.options or {}).get("suppress_repeats")):
            kept = [f for f in calibrated_findings if (f.get("history") or {}).get("status") != "repeat"]
            suppressed_repeats = len(calibrated_findings) - len(kept)
            calibrated_findings = kept

        # Generate File review overview
        generator = SuggestionGenerator(user_llm_config)
        try:
            overview = await generator.generate_general_review_async(data.code, calibrated_findings, lang)
            if overview:
                # Demo-labelled when no key is configured OR when the
                # provider call failed and canned text was substituted.
                is_demo = generator.is_demo_mode or generator.last_call_failed
                calibrated_findings.insert(0, {
                    "id": "ai-general-summary",
                    "type": "ai_overview",
                    "severity": "info",
                    "line": 0,
                    "message": "Executive AI File Review",
                    "suggestion": overview,
                    # Canned demo text must be machine-distinguishable,
                    # not just labelled inside the prose.
                    "source": "demo" if is_demo else "ai",
                    "confidence": 0.0 if is_demo else 0.8,
                    "rule_id": "ai_overview",
                })
        # The AI overview is best-effort; its failure must not fail
        # the analysis.
        except Exception:

            logger.warning("AI overview generation failed", exc_info=True)

        # Generate Auto-fixes
        auto_fixes = []
        criticals = [i for i in calibrated_findings if i.get("severity") in ["critical", "high"]]
        # In demo mode the "fix" is a canned comment, not a patch:
        # never append it to auto_fixes as if it were generated.
        if criticals and not generator.is_demo_mode and not generator.last_call_failed:
            try:
                fix_patch = await generator.generate_auto_fix_async(data.code, criticals, lang, filepath)
                if fix_patch:
                    auto_fixes.append(fix_patch)
            # Auto-fix generation is best-effort; its failure must not
            # fail the analysis.
            except Exception:

                logger.warning("Auto-fix generation failed", exc_info=True)

        # Save success values
        analysis.status = "SUCCESS"
        analysis.issues = calibrated_findings
        analysis.metrics = metrics_data
        analysis.processing_time = round(time.time() - start_time, 2)
        analysis.completed_at = datetime.now(UTC)
        
        await db.commit()
        await db.refresh(analysis)

        return AnalysisResponse(
            analysis_id=analysis.id,
            status="completed",
            language=lang,
            file_path=filepath,
            issues=[Issue(**i) for i in calibrated_findings],
            metrics=SchemaMetrics(**metrics_data),
            suggestions_count=len(calibrated_findings),
            analyzed_at=analysis.completed_at,
            processing_time=analysis.processing_time,
            auto_fixes=[AutoFix(**af) for af in auto_fixes],
            suppressed_repeats=suppressed_repeats,
            llm_source=generator.source_kind,
        )

    except Exception as e:
        logger.exception("Analysis pipeline failed")
        analysis.status = "FAILURE"
        await db.commit()
        raise HTTPException(status_code=500, detail=f"Analysis engine failed: {e!s}")


@router.post("/review/verify")
@limiter.limit(ANALYSIS_RATE_LIMIT)
async def verify_snippet(request: Request, data: AnalysisRequest, current_user: User = Depends(get_current_user)):
    """Run the deterministic security scanner and stamp verifiable findings
    with dataflow-lite verdicts. No LLM, no persistence — the same code path
    the evaluation corpus uses."""
    if len(data.code.splitlines()) > settings.MAX_FILE_SIZE_LINES:
        raise HTTPException(status_code=400, detail=f"File too large. Max supported is {settings.MAX_FILE_SIZE_LINES} lines.")
    if len(data.code.encode("utf-8")) > settings.MAX_FILE_SIZE_BYTES:
        raise HTTPException(status_code=400, detail=f"File too large. Max supported is {settings.MAX_FILE_SIZE_BYTES // 1024} KiB.")
    lang = data.language or "python"
    filepath = data.file_path or "snippet.py"
    findings = SecurityScanner().scan(data.code, filepath, lang)
    normalised = [n for f in findings if (n := normalize_finding(f)) is not None]
    enriched = verify_findings(data.code, lang, dedupe_findings(normalised))
    summary = {"confirmed": 0, "sanitized": 0, "unconfirmed": 0, "unknown": 0, "not_verified": 0}
    for finding in enriched:
        verdict = finding.get("verification")
        if verdict and verdict.get("status") in summary:
            summary[verdict["status"]] += 1
        else:
            summary["not_verified"] += 1
    return {"language": lang, "file_path": filepath, "findings": enriched, "verification_summary": summary}


@router.post("/review/better-fix")
@limiter.limit(ANALYSIS_RATE_LIMIT)
async def request_better_fix(request: Request, payload: dict[str, Any], current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_async_db)):
    """Request Better Fix - regenerates Monaco file text."""
    code = payload.get("code")
    message = payload.get("message")
    language = payload.get("language", "python")

    if not code or not message:
         raise HTTPException(status_code=400, detail="code and message parameters are required")
    if len(str(code).encode("utf-8")) > settings.MAX_FILE_SIZE_BYTES:
        raise HTTPException(status_code=400, detail="Code sample is too large")

    user_llm_config = await llm_service.resolve_default_runtime_config(db, current_user.id)
    generator = SuggestionGenerator(user_llm_config)
    corrected_code = await generator.generate_alternative_fix_async(code, message, language)
    # Demo output is canned example code: flag it machine-readably.
    return {"corrected_code": corrected_code, "demo": generator.is_demo_mode or generator.last_call_failed}


@router.post("/review/ignore-pattern")
async def ignore_pattern(payload: dict[str, Any], current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_async_db)):
    project_id = payload.get("project_id")
    rule_id = payload.get("rule_id")

    if not rule_id:
        raise HTTPException(status_code=400, detail="rule_id parameter is required")

    if project_id is not None:
        project_res = await db.execute(
            select(Project).where(Project.id == project_id, Project.user_id == current_user.id)
        )
        if project_res.scalar_one_or_none() is None:
            raise HTTPException(status_code=404, detail="Project not found")

    # Save to ignored rules
    ignore = IgnoredRule(
        user_id=current_user.id,
        project_id=project_id,
        rule_id=rule_id
    )
    db.add(ignore)
    await db.commit()

    return {"message": f"Rule {rule_id} is now ignored for future scans."}


@router.post("/review/feedback")
async def record_feedback(data: FeedbackCreate, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_async_db)):
    analysis_res = await db.execute(
        select(Analysis).where(Analysis.id == data.analysis_id, Analysis.user_id == current_user.id)
    )
    if analysis_res.scalar_one_or_none() is None:
        raise HTTPException(status_code=404, detail="Analysis not found")
    feedback = Feedback(
        user_id=current_user.id,
        analysis_id=data.analysis_id,
        rule_id=data.rule_id,
        feedback_type=data.feedback_type,
        suggested_fix=data.suggested_fix
    )
    db.add(feedback)
    await db.commit()
    return {"message": "Feedback recorded successfully."}


# =============================================================================
# RULES STUDIO
# =============================================================================

@router.post("/rules-studio/evaluate")
@limiter.limit(ANALYSIS_RATE_LIMIT)
async def evaluate_studio_rule(
    request: Request,
    payload: dict[str, str],
    current_user: User = Depends(get_current_user),
):
    yaml_def = payload.get("yaml_definition")
    code = payload.get("code")
    language = payload.get("language", "python")

    if not yaml_def or not code:
        raise HTTPException(status_code=400, detail="yaml_definition and code are required")
    if len(code.splitlines()) > settings.MAX_FILE_SIZE_LINES:
        raise HTTPException(status_code=400, detail="Code sample is too large")
    if len(code.encode("utf-8")) > settings.MAX_FILE_SIZE_BYTES:
        raise HTTPException(status_code=400, detail="Code sample is too large")
    if len(yaml_def.encode("utf-8")) > 64 * 1024:
        raise HTTPException(status_code=400, detail="Rule definition is too large")

    engine = CustomRuleEngine(rules_yaml=yaml_def)
    # The engine is deliberately tolerant (a bad stored rule must not break
    # analysis), but the interactive Studio must not report a false clean
    # "0 violations" for YAML that never parsed. Surface problems as 400 —
    # the frontend already renders detail as an error message.
    if engine.parse_error:
        raise HTTPException(status_code=400, detail=f"Invalid rule YAML: {engine.parse_error}")
    if not engine.rules or not all(isinstance(rule, dict) for rule in engine.rules):
        raise HTTPException(status_code=400, detail="No valid rules found in the YAML definition (expected a rule mapping or list of rule mappings).")
    _VALID_SEVERITIES = {"critical", "high", "medium", "low", "info"}
    problems: list[str] = []
    for rule in engine.rules:
        severity = str(rule.get("severity", "medium")).lower()
        if severity not in _VALID_SEVERITIES:
            problems.append(f"rule '{rule.get('name', 'custom-rule')}': invalid severity '{severity}'")
        patterns = CustomRuleEngine._normalise_patterns(rule)
        if not patterns:
            problems.append(f"rule '{rule.get('name', 'custom-rule')}': no pattern defined")
        for pattern_def in patterns:
            if pattern_def.get("type") == "regex":
                try:
                    regex.compile(pattern_def.get("value", ""))
                except (regex.error, TypeError):
                    problems.append(f"rule '{rule.get('name', 'custom-rule')}': invalid regex pattern")
    if problems:
        raise HTTPException(status_code=400, detail="Invalid rule definition: " + "; ".join(problems))
    findings = await asyncio.to_thread(engine.evaluate, code, "test_file", language)

    # Return matching lines
    matched_lines = [f.get("line") for f in findings]
    return {
        "findings": findings,
        "matched_lines": matched_lines
    }


# =============================================================================
# METRICS & RESEARCH
# =============================================================================

@router.get("/metrics/dashboard")
async def get_metrics_dashboard(project_id: int | None = None, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_async_db)):
    # Calculate global/project specific metrics
    stmt = select(Analysis).where(Analysis.user_id == current_user.id)
    if project_id:
        stmt = stmt.where(Analysis.project_id == project_id)
    
    res = await db.execute(stmt)
    analyses = res.scalars().all()

    total_scanned = len(analyses)
    total_issues = 0
    severities = {"critical": 0, "high": 0, "medium": 0, "low": 0, "info": 0}
    languages = {}

    for a in analyses:
        if a.issues:
            # Exclude overview
            issues_list = [i for i in a.issues if i.get("type") != "ai_overview"]
            total_issues += len(issues_list)
            for i in issues_list:
                sev = i.get("severity", "medium").lower()
                if sev in severities:
                    severities[sev] += 1
                else:
                    severities["medium"] += 1
                    
        lang = a.language or "unknown"
        languages[lang] = languages.get(lang, 0) + 1

    # Tech Debt Calculation (simplified version)
    # TDR = (Critical * 8h + High * 4h + Medium * 2h + Low * 0.5h) / LOC
    total_loc = sum([a.metrics.get("lines_of_code", 0) for a in analyses if a.metrics]) if analyses else 0
    remediation_hours = (
        severities["critical"] * 8.0 +
        severities["high"] * 4.0 +
        severities["medium"] * 2.0 +
        severities["low"] * 0.5
    )
    # TDR: ratio representation
    tdr_ratio = (remediation_hours * 60) / max(total_loc, 1) # minutes of debt per line of code

    return {
        "total_scanned": total_scanned,
        "total_issues": total_issues,
        "severity_spread": severities,
        "language_usage": languages,
        "total_loc": total_loc,
        "tech_debt_ratio": round(tdr_ratio, 2),
        "remediation_hours": remediation_hours
    }


@router.get("/research/threshold-sweep")
async def get_threshold_sweep(current_user: User = Depends(get_current_user)):
    sweep_data = []
    # Generates a standard precision recall sweep curve
    for i in range(11):
        t = i / 10.0
        # Precision goes up with threshold, recall goes down
        precision = 0.5 + (0.5 * (t ** 2))
        recall = 1.0 - (0.8 * (t ** 2))
        f1 = (2 * precision * recall) / (precision + recall) if (precision + recall) > 0 else 0
        sweep_data.append({
            "threshold": t,
            "precision": round(precision, 2),
            "recall": round(recall, 2),
            "f1": round(f1, 2)
        })
    return sweep_data


@router.get("/research/heatmap")
async def get_tech_debt_heatmap(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_async_db)):
    stmt = select(Analysis).where(Analysis.user_id == current_user.id)
    res = await db.execute(stmt)
    analyses = res.scalars().all()

    # Aggregate per file (repeated scans of the same path must not
    # appear as duplicate heatmap rows).
    by_file: dict[str, dict[str, Any]] = {}
    for a in analyses:
        if not a.issues:
            continue
        sec_count = len([i for i in a.issues if "sec-" in i.get("id", "") or "CWE" in i.get("type", "")])
        perf_count = len([i for i in a.issues if "perf" in i.get("id", "") or "performance" in i.get("type", "")])
        style_count = len([i for i in a.issues if "qual" in i.get("id", "") or "style" in i.get("type", "")])
        row = by_file.setdefault(a.file_path, {
            "file_path": a.file_path, "security": 0, "performance": 0, "style": 0, "debt_score": 0,
        })
        row["security"] += sec_count
        row["performance"] += perf_count
        row["style"] += style_count
        row["debt_score"] += sec_count * 10 + perf_count * 5 + style_count * 2

    heatmap = sorted(by_file.values(), key=lambda x: x["debt_score"], reverse=True)
    
    # No fabricated fallback rows: an empty heatmap means no analyses yet.

    return heatmap


@router.post("/research/hypothesize-fix", response_model=HypothesizeFixResponse)
@limiter.limit(ANALYSIS_RATE_LIMIT)
async def hypothesize_fix(request: Request, data: HypothesizeFixRequest, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_async_db)):
    user_llm_config = await llm_service.resolve_default_runtime_config(db, current_user.id)
    generator = SuggestionGenerator(user_llm_config)
    hypothesis = await generator.generate_architectural_hypothesis(data.problem_statement, data.context_code)

    if generator.is_demo_mode:
        # Canned text is not a measured hypothesis.
        return HypothesizeFixResponse(hypothesis=hypothesis, confidence=0.0, suggested_steps=[])

    return HypothesizeFixResponse(
        hypothesis=hypothesis,
        confidence=0.5,
        suggested_steps=[
            "Step 1: Extract dependency calls into Interface facades.",
            "Step 2: Wrap execution logic in async coroutines with timeout constraints.",
            "Step 3: Introduce central fallback managers to bypass third-party timeouts."
        ]
    )


@router.get("/research/deduced-patterns")
async def get_deduced_patterns(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_async_db)):
    learner = PatternLearner()
    summary = await learner.generate_deduced_rules_summary(db, user_id=current_user.id)
    stats = await learner.get_rule_statistics(db, user_id=current_user.id)
    
    return {
        "summary": summary,
        "statistics": stats
    }


# =============================================================================
# SCAN HISTORY
# =============================================================================

@router.get("/history")
async def get_history(
    project_id: int | None = None,
    limit: int = 50,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_db)
):
    stmt = select(Analysis).where(Analysis.user_id == current_user.id)
    if project_id:
        stmt = stmt.where(Analysis.project_id == project_id)
    stmt = stmt.order_by(Analysis.created_at.desc()).limit(max(1, min(limit, 200)))
    res = await db.execute(stmt)
    analyses = res.scalars().all()

    # original_code/metrics are included (owner-scoped above) so the
    # Review workspace can faithfully reopen a past scan.
    return [{
        "analysis_id": a.id,
        "project_id": a.project_id,
        "date": a.created_at.isoformat(),
        "file_path": a.file_path,
        "language": a.language,
        "status": a.status,
        "lines": a.metrics.get("lines_of_code", 0) if a.metrics else 0,
        "issues_count": len(a.issues) if a.issues else 0,
        "issues": a.issues or [],
        "metrics": a.metrics or {},
        "original_code": a.original_code or "",
        "processing_time": a.processing_time
    } for a in analyses]


@router.delete("/history/{analysis_id}")
async def delete_history_item(analysis_id: int, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_async_db)):
    stmt = delete(Analysis).where(Analysis.id == analysis_id, Analysis.user_id == current_user.id)
    await db.execute(stmt)
    await db.commit()
    return {"message": "Analysis record deleted successfully"}


# =============================================================================
# PROFILE & SETTINGS
# =============================================================================

@router.post("/profile/change-password")
@limiter.limit(AUTH_RATE_LIMIT)
async def change_password(request: Request, data: PasswordChange, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_async_db)):
    if not verify_password(data.old_password, current_user.hashed_password):
         raise HTTPException(status_code=400, detail="Incorrect old password")

    current_user.hashed_password = hash_password(data.new_password)
    await db.commit()
    return {"message": "Password changed successfully"}


@router.get("/profile/api-keys", response_model=list[ApiKeyResponse])
async def get_api_keys(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_async_db)):
    stmt = select(ApiKey).where(ApiKey.user_id == current_user.id).order_by(ApiKey.created_at.desc())
    res = await db.execute(stmt)
    return res.scalars().all()


@router.post("/profile/api-keys", response_model=ApiKeyResponse)
async def create_api_key(data: ApiKeyCreate, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_async_db)):
    raw_key = generate_raw_api_key()
    hashed = hash_api_key(raw_key)

    api_key = ApiKey(
        user_id=current_user.id,
        name=data.name,
        key_hash=hashed
    )
    db.add(api_key)
    await db.commit()
    await db.refresh(api_key)
    
    # Return raw key ONLY during creation
    response_data = ApiKeyResponse.model_validate(api_key)
    response_data.api_key = raw_key
    return response_data


@router.delete("/profile/api-keys/{key_id}")
async def delete_api_key(key_id: int, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_async_db)):
    stmt = delete(ApiKey).where(ApiKey.id == key_id, ApiKey.user_id == current_user.id)
    await db.execute(stmt)
    await db.commit()
    return {"message": "API key revoked successfully."}


# =============================================================================
# CUSTOM LLM PROVIDER CONFIGURATION (BYOK)
#
# Users save their own provider/base_url/model/key. Keys are encrypted at
# rest (backend/api/llm_crypto.py) and are NEVER returned by any endpoint —
# responses carry has_api_key + a last-4 mask only. The default config is
# resolved per-request by the analyze/better-fix/hypothesize routes and the
# background pipeline; with no saved config the server environment applies.
# =============================================================================

@router.get("/llm-configs")
async def list_llm_configs(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_async_db)):
    rows = await llm_service.list_configs(db, current_user.id)
    return [llm_service.serialize(row) for row in rows]


@router.post("/llm-configs", status_code=status.HTTP_201_CREATED)
@limiter.limit(ANALYSIS_RATE_LIMIT)
async def create_llm_config(request: Request, data: LlmConfigCreate, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_async_db)):
    try:
        row = await llm_service.create_config(
            db, current_user.id, label=data.label, provider=data.provider,
            base_url=data.base_url, model=data.model, api_key=data.api_key,
            make_default=data.make_default,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return llm_service.serialize(row)


@router.put("/llm-configs/{config_id}")
@limiter.limit(ANALYSIS_RATE_LIMIT)
async def update_llm_config(request: Request, config_id: int, data: LlmConfigUpdate, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_async_db)):
    try:
        row = await llm_service.update_config(
            db, current_user.id, config_id, label=data.label, provider=data.provider,
            base_url=data.base_url, model=data.model, api_key=data.api_key,
            clear_api_key=data.clear_api_key, make_default=data.make_default,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if row is None:
        raise HTTPException(status_code=404, detail="LLM configuration not found")
    return llm_service.serialize(row)


@router.delete("/llm-configs/{config_id}")
async def delete_llm_config(config_id: int, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_async_db)):
    deleted = await llm_service.delete_config(db, current_user.id, config_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="LLM configuration not found")
    return {"message": "LLM configuration deleted."}


@router.post("/llm-configs/{config_id}/default")
async def set_default_llm_config(config_id: int, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_async_db)):
    row = await llm_service.set_default(db, current_user.id, config_id)
    if row is None:
        raise HTTPException(status_code=404, detail="LLM configuration not found")
    return llm_service.serialize(row)


@router.post("/llm-configs/test")
@limiter.limit(ANALYSIS_RATE_LIMIT)
async def test_llm_config(request: Request, data: LlmTestRequest, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_async_db)):
    """Live-probe a provider configuration without saving it.

    Uses the supplied key, or the stored key when ``config_id`` is given
    and no key is supplied. Provider failures return ``ok: false`` with a
    sanitized detail (HTTP 200 — the probe itself succeeded at running);
    validation problems are 400. Key material appears nowhere in output.
    """
    stored = None
    if data.config_id is not None:
        stored = await llm_service.get_owned(db, current_user.id, data.config_id)
        if stored is None:
            raise HTTPException(status_code=404, detail="LLM configuration not found")
    try:
        config = llm_service.build_test_config(
            provider=data.provider or (stored.provider if stored else ""),
            base_url=data.base_url or (stored.base_url if stored else None),
            model=data.model or (stored.model_id if stored else None),
            api_key=data.api_key,
            stored=stored,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    result = await ping_llm(config)
    return {"provider": config.provider, "model": config.model, "base_url": config.base_url, **result}


# =============================================================================
# REPOSITORY INTELLIGENCE (deterministic, repo-wide)
# =============================================================================

@router.post("/repo-intel/analyze", response_model=RepoAnalyzeResponse)
@limiter.limit(ANALYSIS_RATE_LIMIT)
async def analyze_repository_snapshot(
    request: Request,
    data: RepoAnalyzeRequest,
    current_user: User = Depends(get_current_user),
):
    """Analyse a repository snapshot: impact, architecture smells and debt.

    Entirely deterministic: the same snapshot always produces the same report.
    AI commentary is deliberately not part of this endpoint.
    """
    try:
        report = analyze_repository(
            [SourceFile(path=item.path, content=item.content) for item in data.files],
            changed_paths=data.changed_paths,
            forbidden_layers=[(source, target) for source, target in data.forbidden_layers],
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return report.to_dict()


def _repo_files(items: list) -> list[SourceFile]:
    return [SourceFile(path=item.path, content=item.content) for item in items]


@router.post("/repo-intel/diff-review")
@limiter.limit(ANALYSIS_RATE_LIMIT)
async def diff_review(request: Request, data: RepoDiffReviewRequest, current_user: User = Depends(get_current_user)):
    """Review a unified diff: findings on added lines only, verified, with
    repository blast-radius context when a snapshot is supplied."""
    try:
        return analyze_diff(
            _repo_files(data.files),
            data.diff,
            forbidden_layers=[(source, target) for source, target in data.forbidden_layers],
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/repo-intel/explore")
@limiter.limit(ANALYSIS_RATE_LIMIT)
async def explore_repo_snapshot(request: Request, data: RepoExploreRequest, current_user: User = Depends(get_current_user)):
    """Lexical symbol/file search, per-file outline and import neighbours."""
    try:
        return explore_repository(_repo_files(data.files), query=data.query, path=data.path, limit=data.limit)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/repo-intel/git-history")
@limiter.limit(ANALYSIS_RATE_LIMIT)
async def repo_git_history(request: Request, data: GitHistoryRequest, current_user: User = Depends(get_current_user)):
    """Churn hotspots/author concentration from pasted ``git log`` text.

    Descriptive only (most-changed files), never a defect prediction.
    Optional snapshot files only annotate ``inSnapshot``; contents are
    not inspected here."""
    try:
        snapshot_paths = [item.path for item in data.files] if data.files else None
        return analyze_git_history(data.log, snapshot_paths)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/repo-intel/onboarding-brief")
@limiter.limit(ANALYSIS_RATE_LIMIT)
async def repo_onboarding_brief(request: Request, data: RepoFilesRequest, current_user: User = Depends(get_current_user)):
    """Deterministic onboarding brief + probable-orphan classification."""
    try:
        return analyze_onboarding(_repo_files(data.files))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/repo-intel/attack-surface")
@limiter.limit(ANALYSIS_RATE_LIMIT)
async def repo_attack_surface(request: Request, data: RepoFilesRequest, current_user: User = Depends(get_current_user)):
    """Entry-point/input-source/sink marker map over a snapshot (heuristic)."""
    try:
        return analyze_attack_surface(_repo_files(data.files))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/repo-intel/api-surface")
@limiter.limit(ANALYSIS_RATE_LIMIT)
async def repo_api_surface(request: Request, data: ApiSurfaceRequest, current_user: User = Depends(get_current_user)):
    """Public Python API diff between two module versions, with callers."""
    try:
        files = _repo_files(data.files) if data.files else None
        return compare_api_surface(data.path, data.before, data.after, files)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/repo-intel/reviewer-suggestions")
@limiter.limit(ANALYSIS_RATE_LIMIT)
async def repo_reviewer_suggestions(request: Request, data: ReviewerSuggestionsRequest, current_user: User = Depends(get_current_user)):
    """Rank likely reviewers from pasted git history (suggestion, with counts)."""
    try:
        files = _repo_files(data.files) if data.files else None
        return suggest_reviewers(data.log, data.changed_paths, files)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/repo-intel/manifest")
@limiter.limit(ANALYSIS_RATE_LIMIT)
async def repo_manifest_hygiene(request: Request, data: ManifestRequest, current_user: User = Depends(get_current_user)):
    """Dependency specifier hygiene for requirements.txt / package.json (not CVE)."""
    try:
        return analyze_manifest(data.filename, data.content)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/repo-intel/changelog")
@limiter.limit(ANALYSIS_RATE_LIMIT)
async def repo_changelog_draft(request: Request, data: ChangelogRequest, current_user: User = Depends(get_current_user)):
    """Template-only changelog draft traceable to diff hunks (review required)."""
    try:
        return draft_changelog(data.diff)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/repo-intel/test-suggestions")
@limiter.limit(ANALYSIS_RATE_LIMIT)
async def repo_test_suggestions(request: Request, data: TestSuggestionsRequest, current_user: User = Depends(get_current_user)):
    """Skeleton test suggestions for one snapshot file (review required)."""
    try:
        return suggest_tests(_repo_files(data.files), data.path)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/repo-intel/crossfile-verify")
@limiter.limit(ANALYSIS_RATE_LIMIT)
async def crossfile_verify(request: Request, data: CrossfileVerifyRequest, current_user: User = Depends(get_current_user)):
    """Scan one snapshot file and verify its security findings across
    function boundaries (Python call-graph summaries over the snapshot).
    Intra-file verdicts are kept where no cross-function hop exists."""
    files = _repo_files(data.files)
    try:
        from backend.repo_intel.graph import normalize_repo_path

        normalized = normalize_repo_path(data.path)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    target = next((f for f in files if f.path == normalized), None)
    if target is None:
        raise HTTPException(status_code=400, detail=f"path not in snapshot: {normalized}")
    normalised = [n for f in SecurityScanner().scan(target.content, normalized, target.language)
                  if (n := normalize_finding(f)) is not None]
    enriched = verify_findings(target.content, target.language, dedupe_findings(normalised))
    enriched = verify_crossfile_findings(files, normalized, enriched)
    summary = {"confirmed": 0, "sanitized": 0, "unconfirmed": 0, "unknown": 0, "not_verified": 0}
    for finding in enriched:
        verdict = finding.get("verification")
        if verdict and verdict.get("status") in summary:
            summary[verdict["status"]] += 1
        else:
            summary["not_verified"] += 1
    return {"path": normalized, "language": target.language, "findings": enriched, "verification_summary": summary}


@router.post("/repo-intel/gate")
@limiter.limit(ANALYSIS_RATE_LIMIT)
async def evaluate_repo_gate(request: Request, data: GateEvaluateRequest, current_user: User = Depends(get_current_user)):
    """Evaluate CI gate policy over a snapshot (and optional diff findings).

    Always HTTP 200 when the gate ran: branch on ``gate.passed`` /
    ``gate.verdict`` in the pipeline (documented exit-code contract)."""
    files = _repo_files(data.files)
    try:
        report = analyze_repository(files, changed_paths=data.changed_paths).to_dict()
        diff_report = analyze_diff(files, data.diff) if data.diff else None
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    thresholds = data.thresholds.model_dump() if data.thresholds else None
    # None threshold values mean "use default"; evaluate_gate filters them.
    if thresholds is not None:
        thresholds = {k: v for k, v in thresholds.items() if v is not None}
    gate = evaluate_gate(report, thresholds, diff_report)
    return {"gate": gate, "diffVerdict": (diff_report or {}).get("verdict"), "summary": report["summary"]}


def _serialize_snapshot(snapshot: RepoSnapshot, previous: RepoSnapshot | None = None) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "id": snapshot.id,
        "label": snapshot.label,
        "fileCount": snapshot.file_count,
        "averageDebt": snapshot.average_debt,
        "riskScore": snapshot.risk_score,
        "cycles": snapshot.cycles,
        "createdAt": snapshot.created_at.isoformat() if snapshot.created_at else None,
    }
    if previous is not None:
        payload["averageDebtDelta"] = round(snapshot.average_debt - previous.average_debt, 2)
        payload["riskDelta"] = snapshot.risk_score - previous.risk_score
    return payload


@router.post("/repo-intel/snapshots", status_code=status.HTTP_201_CREATED)
@limiter.limit(ANALYSIS_RATE_LIMIT)
async def create_repo_snapshot(
    request: Request,
    data: RepoSnapshotCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_db),
):
    """Analyse a snapshot and persist its headline metrics for trending."""
    if data.project_id is not None:
        project_res = await db.execute(
            select(Project).where(Project.id == data.project_id, Project.user_id == current_user.id)
        )
        if project_res.scalar_one_or_none() is None:
            raise HTTPException(status_code=404, detail="Project not found")
    try:
        report = analyze_repository(_repo_files(data.files), changed_paths=data.changed_paths).to_dict()
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    snapshot = RepoSnapshot(
        user_id=current_user.id,
        project_id=data.project_id,
        label=data.label,
        file_count=report["summary"]["files"],
        average_debt=float(report["debt"].get("averageScore") or 0),
        risk_score=int(report["impact"].get("riskScore") or 0),
        cycles=int(report["summary"].get("cycles") or 0),
        report=report,
    )
    db.add(snapshot)
    await db.commit()
    await db.refresh(snapshot)
    return _serialize_snapshot(snapshot)


@router.get("/repo-intel/snapshots")
async def list_repo_snapshots(
    project_id: int | None = None,
    limit: int = 50,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_db),
):
    """Owner-scoped snapshot history, oldest first, with deltas vs the
    previous snapshot (the trend series)."""
    stmt = select(RepoSnapshot).where(RepoSnapshot.user_id == current_user.id)
    if project_id is not None:
        stmt = stmt.where(RepoSnapshot.project_id == project_id)
    # id breaks created_at ties (second-resolution timestamps on SQLite).
    stmt = stmt.order_by(RepoSnapshot.created_at.desc(), RepoSnapshot.id.desc()).limit(max(1, min(limit, 200)))
    res = await db.execute(stmt)
    snapshots = list(reversed(res.scalars().all()))  # chronological for deltas
    return [
        _serialize_snapshot(snapshot, snapshots[idx - 1] if idx > 0 else None)
        for idx, snapshot in enumerate(snapshots)
    ]


@router.delete("/repo-intel/snapshots/{snapshot_id}")
async def delete_repo_snapshot(
    snapshot_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_db),
):
    stmt = delete(RepoSnapshot).where(RepoSnapshot.id == snapshot_id, RepoSnapshot.user_id == current_user.id)
    await db.execute(stmt)
    await db.commit()
    return {"message": "Snapshot deleted successfully"}
