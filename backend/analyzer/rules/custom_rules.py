import logging
import re
from typing import Any

import yaml

logger = logging.getLogger(__name__)


class CustomRuleEngine:
    """Compiles and executes custom YAML defined quality and security rules against code."""

    def __init__(self, rules_yaml: str = "", rules: list[dict[str, Any]] | None = None):
        self.rules = rules or []
        if rules_yaml:
            try:
                parsed = yaml.safe_load(rules_yaml)
                if isinstance(parsed, list):
                    self.rules.extend(parsed)
                elif isinstance(parsed, dict) and "rules" in parsed:
                    self.rules.extend(parsed["rules"])
                elif isinstance(parsed, dict):
                    # Rules Studio saves a single flat rule
                    # (name/severity/pattern/message); accept it too.
                    self.rules.append(parsed)
            # User-supplied rules YAML; invalid input is ignored rather
            # than breaking analysis.
            except Exception:

                logger.warning("Ignoring invalid custom rules YAML", exc_info=True)

    @staticmethod
    def _normalise_patterns(rule: dict[str, Any]) -> list[dict[str, str]]:
        raw = rule.get("patterns")
        if raw is None and rule.get("pattern"):
            raw = [{"type": rule.get("pattern_type", "regex"), "value": rule["pattern"]}]
        patterns: list[dict[str, str]] = []
        for item in raw or []:
            if isinstance(item, str):
                patterns.append({"type": "regex", "value": item})
            elif isinstance(item, dict) and item.get("value"):
                patterns.append({"type": item.get("type", "regex"), "value": item["value"]})
        return patterns

    def evaluate(self, code: str, filepath: str, language: str) -> list[dict[str, Any]]:
        findings = []
        lines = code.splitlines()

        for rule in self.rules:
            if not isinstance(rule, dict):
                continue
            rule_id = rule.get("id") or rule.get("name") or "custom-rule"
            rule_name = rule.get("name", "Custom Rule")
            severity = str(rule.get("severity", "medium")).lower()
            message = rule.get("message", "Custom rule triggered")
            suggestion = rule.get("suggestion", "Fix the matching logic")

            # Filter by language
            target_langs = rule.get("languages", [])
            if target_langs and language.lower() not in [l.lower() for l in target_langs]:
                continue

            # Perform patterns checks
            for pattern_def in self._normalise_patterns(rule):
                pattern_type = pattern_def.get("type", "regex")
                match_str = pattern_def.get("value", "")
                
                if not match_str:
                    continue
                    
                if pattern_type == "regex":
                    try:
                        for idx, line in enumerate(lines):
                            if re.search(match_str, line):
                                findings.append({
                                    "id": f"{rule_id}-{idx+1}",
                                    "type": rule_id,
                                    "severity": severity,
                                    "line": idx + 1,
                                    "message": f"Rule '{rule_name}' triggered: {message}",
                                    "suggestion": suggestion,
                                    "confidence": 1.0,
                                    "cwe": rule.get("cwe")
                                })
                    # A bad user-supplied regex must not break evaluation
                    # of the remaining rules.
                    except Exception:

                        logger.warning(
                            "Skipping custom rule %s: invalid regex",
                            rule_id,
                            exc_info=True,
                        )
                elif pattern_type == "substring":
                    for idx, line in enumerate(lines):
                        if match_str in line:
                            findings.append({
                                "id": f"{rule_id}-{idx+1}",
                                "type": rule_id,
                                "severity": severity,
                                "line": idx + 1,
                                "message": f"Rule '{rule_name}' triggered: {message}",
                                "suggestion": suggestion,
                                "confidence": 1.0,
                                "cwe": rule.get("cwe")
                            })

        return findings
