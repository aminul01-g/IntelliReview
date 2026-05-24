import asyncio
import pytest
from backend.ml_models.pattern_learner import PatternLearner
from backend.api.database import Base
from backend.api.models import User, Feedback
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


def test_get_rule_statistics_and_status():
    async def inner(session):
        user = User(email="pattern@example.com", hashed_password=hash_password("pw"))
        session.add(user)
        await session.commit()
        await session.refresh(user)

        fb_entries = [
            Feedback(user_id=user.id, analysis_id=1, rule_id="R1", feedback_type="ACCEPT"),
            Feedback(user_id=user.id, analysis_id=2, rule_id="R1", feedback_type="ACCEPT"),
            Feedback(user_id=user.id, analysis_id=3, rule_id="R1", feedback_type="REJECT"),
            Feedback(user_id=user.id, analysis_id=4, rule_id="R2", feedback_type="REJECT"),
            Feedback(user_id=user.id, analysis_id=5, rule_id="R2", feedback_type="REJECT"),
            Feedback(user_id=user.id, analysis_id=6, rule_id="R2", feedback_type="REJECT"),
        ]
        for fb in fb_entries:
            session.add(fb)
        await session.commit()

        learner = PatternLearner()
        stats = await learner.get_rule_statistics(session)
        stats_map = {s['rule_id']: s for s in stats}
        assert 'R1' in stats_map
        assert 'R2' in stats_map
        assert stats_map['R1']['total_reviews'] == 3
        assert stats_map['R2']['total_reviews'] == 3
        assert stats_map['R2']['status'] in ("DEMOTED", "IGNORED")

    run_db(inner)
