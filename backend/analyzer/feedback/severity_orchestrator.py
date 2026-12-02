import re
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api.models import IgnoredRule, Project
from backend.ml_models.pattern_learner import PatternLearner


class SeverityOrchestrator:
    """Combines static scanning results, filters ignored rules, and applies project severity overrides and telemetry rules."""

    def __init__(self, db: AsyncSession):
        self.db = db
        self.learner = PatternLearner()

    async def calibrate(self, project_id: int | None, user_id: int, raw_findings: list[dict[str, Any]]) -> list[dict[str, Any]]:
        # 1. Fetch ignored rules for the project/user
        ignored_rules: set[str] = set()
        if project_id:
            stmt = select(IgnoredRule).where(
                (IgnoredRule.project_id == project_id) | 
                ((IgnoredRule.project_id == None) & (IgnoredRule.user_id == user_id))
            )
        else:
            stmt = select(IgnoredRule).where(IgnoredRule.project_id == None, IgnoredRule.user_id == user_id)
            
        result = await self.db.execute(stmt)
        for row in result.scalars().all():
            ignored_rules.add(row.rule_id)

        # 2. Parse overrides from project's analysis plan_md
        overrides: dict[str, str] = {}
        if project_id:
            p_stmt = select(Project).where(Project.id == project_id)
            p_res = await self.db.execute(p_stmt)
            project = p_res.scalar_one_or_none()
            if project and project.plan_md:
                # Parse expressions like: rule:CWE-89=critical or severity:CWE-89=info
                matches = re.findall(r"severity:([\w\-]+)\s*=\s*(\w+)", project.plan_md)
                for rule_code, target_severity in matches:
                    overrides[rule_code.strip()] = target_severity.strip().lower()

        # 3. Process and calibrate findings
        calibrated_findings = []
        severity_ladder = ["info", "low", "medium", "high", "critical"]

        for issue in raw_findings:
            rule_id = issue.get("type", "unknown")
            
            # Skip if rules are ignored
            if rule_id in ignored_rules:
                continue

            # Check telemetry status
            telemetry_status = await self.learner.should_demote_or_ignore(rule_id, self.db)
            if telemetry_status == "IGNORED":
                continue

            # Copy finding to mutate
            calibrated_issue = dict(issue)
            current_severity = calibrated_issue.get("severity", "medium").lower()

            # Apply telemetry demotion
            if telemetry_status == "DEMOTED":
                try:
                    idx = severity_ladder.index(current_severity)
                    # Lower severity by one level
                    new_sev = severity_ladder[max(0, idx - 1)]
                    calibrated_issue["severity"] = new_sev
                    calibrated_issue["message"] += " (Demoted via feedback learning)"
                except ValueError:
                    pass

            # Apply project manual overrides (takes precedence over telemetry)
            if rule_id in overrides:
                calibrated_issue["severity"] = overrides[rule_id]
                calibrated_issue["message"] += " (Overridden by project analysis plan)"

            calibrated_findings.append(calibrated_issue)

        return calibrated_findings
