import asyncio
import pytest
from backend.analyzer.feedback.severity_orchestrator import SeverityOrchestrator
from backend.api.database import Base
from backend.api.models import User, IgnoredRule, Project, Feedback
from backend.api.auth import hash_password
import conftest


def run_async(coro):
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


def run_db(coro):
    async def _inner():
        async with conftest.test_engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

        try:
            async with conftest.test_async_session_maker() as session:
                return await coro(session)
        finally:
            async with conftest.test_engine.begin() as conn:
                await conn.run_sync(Base.metadata.drop_all)

    return run_async(_inner())


def test_ignored_rules_are_filtered():
    async def inner(session):
        user = User(email="ignoretester@example.com", hashed_password=hash_password("pw"))
        session.add(user)
        await session.commit()
        await session.refresh(user)

        ignore = IgnoredRule(user_id=user.id, project_id=None, rule_id="CWE-89")
        session.add(ignore)
        await session.commit()

        raw_findings = [
            {"type": "CWE-89", "severity": "high", "line": 10, "message": "SQLi"},
            {"type": "CWE-78", "severity": "medium", "line": 5, "message": "Shell"},
        ]

        orchestrator = SeverityOrchestrator(session)
        calibrated = await orchestrator.calibrate(None, user.id, raw_findings)
        types = [c["type"] for c in calibrated]
        assert "CWE-89" not in types
        assert "CWE-78" in types

    run_db(inner)


def test_project_overrides_apply():
    async def inner(session):
        user = User(email="overridetest@example.com", hashed_password=hash_password("pw"))
        session.add(user)
        await session.commit()
        await session.refresh(user)

        project = Project(user_id=user.id, name="Proj", plan_md="severity:CWE-78=info")
        session.add(project)
        await session.commit()
        await session.refresh(project)

        raw_findings = [{"type": "CWE-78", "severity": "high", "line": 20, "message": "Subprocess"}]

        orchestrator = SeverityOrchestrator(session)
        calibrated = await orchestrator.calibrate(project.id, user.id, raw_findings)
        assert calibrated[0]["severity"] == "info"
        assert "Overridden by project analysis plan" in calibrated[0]["message"]

    run_db(inner)


def test_telemetry_demotes_based_on_feedback():
    async def inner(session):
        user = User(email="telemetry@example.com", hashed_password=hash_password("pw"))
        session.add(user)
        await session.commit()
        await session.refresh(user)

        for _ in range(3):
            fb = Feedback(user_id=user.id, analysis_id=0, rule_id="CWE-100", feedback_type="REJECT")
            session.add(fb)
        await session.commit()

        raw_findings = [{"type": "CWE-100", "severity": "high", "line": 1, "message": "Example"}]
        orchestrator = SeverityOrchestrator(session)
        calibrated = await orchestrator.calibrate(None, user.id, raw_findings)
        assert calibrated[0]["severity"] == "medium"
        assert "Demoted via feedback learning" in calibrated[0]["message"]

    run_db(inner)
