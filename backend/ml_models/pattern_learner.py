from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api.models import Feedback


class PatternLearner:
    """Analyzes user feedback telemetry to adjust rule severities and suggest new analysis rules."""

    def __init__(self):
        self.model_name = "Gemini-3.5-Flash"

    async def get_rule_statistics(self, db: AsyncSession, user_id: int | None = None) -> list[dict[str, Any]]:
        """Calculate acceptance rate for each rule from feedback telemetry.

        Scoped to one user when ``user_id`` is given — production callers
        must pass it: one user's rejects must never demote or ignore a
        rule for everyone else. ``None`` (all users) exists only for
        legacy tests/back-compat.
        """
        # Fetch feedback raw records and group in Python, to stay
        # compatible across SQL dialects.
        raw_stmt = select(Feedback)
        if user_id is not None:
            raw_stmt = raw_stmt.where(Feedback.user_id == user_id)
        result = await db.execute(raw_stmt)
        feedbacks = result.scalars().all()

        stats = {}
        for fb in feedbacks:
            r_id = fb.rule_id
            if r_id not in stats:
                stats[r_id] = {"accepted": 0, "rejected": 0}
            if fb.feedback_type == "ACCEPT":
                stats[r_id]["accepted"] += 1
            elif fb.feedback_type == "REJECT":
                stats[r_id]["rejected"] += 1

        rule_stats = []
        for r_id, counts in stats.items():
            total = counts["accepted"] + counts["rejected"]
            acc_rate = counts["accepted"] / total if total > 0 else 0.0
            
            # Status: IGNORED when consistently rejected, DEMOTED when often rejected
            status = "ACTIVE"
            if total >= 5 and acc_rate < 0.15:
                status = "IGNORED"
            elif total >= 3 and acc_rate < 0.3:
                status = "DEMOTED"

            rule_stats.append({
                "rule_id": r_id,
                "acceptance_rate": round(acc_rate, 2),
                "total_reviews": total,
                "status": status
            })

        return rule_stats

    async def should_demote_or_ignore(self, rule_id: str, db: AsyncSession, user_id: int | None = None) -> str:
        """Determines if a rule should be demoted or ignored based on feedback history."""
        stats = await self.get_rule_statistics(db, user_id=user_id)
        for s in stats:
            if s["rule_id"] == rule_id:
                return s["status"]
        return "ACTIVE"

    async def generate_deduced_rules_summary(self, db: AsyncSession, user_id: int | None = None) -> str:
        """Generates a text summary detailing user habits and auto-learned rules."""
        stats = await self.get_rule_statistics(db, user_id=user_id)
        if not stats:
            return "No feedback telemetry collected yet to deduce custom rules."

        demoted = [s["rule_id"] for s in stats if s["status"] == "DEMOTED"]
        ignored = [s["rule_id"] for s in stats if s["status"] == "IGNORED"]

        summary = "### Auto-Learned Rules from Feedback Telemetry\n\n"
        if demoted:
            summary += "**Demoted Rules (frequently rejected, severity lowered):**\n"
            for r in demoted:
                summary += f"- `{r}` (Lowered to Low/Info severity)\n"
        if ignored:
            summary += "\n**Ignored Rules (consistently rejected, skipped in scanning):**\n"
            for r in ignored:
                summary += f"- `{r}` (Automatically ignored during analysis runs)\n"
        if not demoted and not ignored:
            summary += "All scanners currently operate at nominal values. User reviews suggest code checks are aligned with quality baselines."
        return summary
