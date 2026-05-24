import json
from typing import Dict, Any, List
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from backend.api.models import Feedback


class PatternLearner:
    """Analyzes user feedback telemetry to adjust rule severities and suggest new analysis rules."""

    def __init__(self):
        self.model_name = "Gemini-3.5-Flash"

    async def get_rule_statistics(self, db: AsyncSession) -> List[Dict[str, Any]]:
        """Calculate acceptance rate for each rule from the feedback table."""
        # Query: Count accept vs reject per rule_id
        stmt = (
            select(
                Feedback.rule_id,
                func.sum(
                    Feedback.feedback_type.label("accept_count")  # We will evaluate feedback_type in python to be simple and DB agnostic
                ).label("dummy"),
            )
            .group_by(Feedback.rule_id)
        )
        # To be fully compatible across SQL dialects, fetch feedback raw records and group in Python
        raw_stmt = select(Feedback)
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
            
            # Status: DEMOTED if rejected often, ACTIVE otherwise
            status = "ACTIVE"
            if total >= 3 and acc_rate < 0.3:
                status = "DEMOTED"
            elif total >= 5 and acc_rate < 0.15:
                status = "IGNORED"

            rule_stats.append({
                "rule_id": r_id,
                "acceptance_rate": round(acc_rate, 2),
                "total_reviews": total,
                "status": status
            })

        return rule_stats

    async def should_demote_or_ignore(self, rule_id: str, db: AsyncSession) -> str:
        """Determines if a rule should be demoted or ignored based on feedback history."""
        stats = await self.get_rule_statistics(db)
        for s in stats:
            if s["rule_id"] == rule_id:
                return s["status"]
        return "ACTIVE"

    async def generate_deduced_rules_summary(self, db: AsyncSession) -> str:
        """Generates a text summary detailing user habits and auto-learned rules."""
        stats = await self.get_rule_statistics(db)
        if not stats:
            return "No feedback telemetry collected yet to deduce custom rules."

        demoted = [s["rule_id"] for s in stats if s["status"] == "DEMOTED"]
        ignored = [s["rule_id"] for s in stats if s["status"] == "IGNORED"]
        active = [s["rule_id"] for s in stats if s["status"] == "ACTIVE"]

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
