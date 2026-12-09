import logging
import time
from typing import Any

import regex
import yaml

logger = logging.getLogger(__name__)

# User-supplied regexes are the ReDoS surface: patterns are matched with
# the `regex` module's per-call timeout under an overall per-rule deadline,
# and over-long patterns are rejected outright. Callers should still run
# evaluate() off the event loop (routes use asyncio.to_thread).
MAX_PATTERN_LENGTH = 1000
RULE_TIME_BUDGET_SECONDS = 2.0


def validate_rules_yaml(rules_yaml: str) -> list[str]:
    """Human-readable problems with a rule definition (empty list = valid).

    Shared by the interactive Rules Studio evaluate endpoint and the
    custom-rule creation endpoint. The analysis pipeline deliberately does
    NOT use this (bad stored rules are ignored there so one broken rule
    cannot break scans) — but a user explicitly saving/evaluating a rule
    must be told it is broken instead of being shown a false success.
    """
    engine = CustomRuleEngine(rules_yaml=rules_yaml)
    if engine.parse_error:
        return [f"Invalid rule YAML: {engine.parse_error}"]
    if not engine.rules or not all(isinstance(rule, dict) for rule in engine.rules):
        return ["No valid rules found in the YAML definition (expected a rule mapping or list of rule mappings)."]
    valid_severities = {"critical", "high", "medium", "low", "info"}
    problems: list[str] = []
    for rule in engine.rules:
        label = f"rule '{rule.get('name', 'custom-rule')}'"
        severity = str(rule.get("severity", "medium")).lower()
        if severity not in valid_severities:
            problems.append(f"{label}: invalid severity '{severity}'")
        patterns = CustomRuleEngine._normalise_patterns(rule)
        if not patterns:
            problems.append(f"{label}: no pattern defined")
        for pattern_def in patterns:
            if pattern_def.get("type") == "regex":
                try:
                    regex.compile(pattern_def.get("value", ""))
                except (regex.error, TypeError):
                    problems.append(f"{label}: invalid regex pattern")
    return problems


class CustomRuleEngine:
    """Compiles and executes custom YAML defined quality and security rules against code."""

    def __init__(self, rules_yaml: str = "", rules: list[dict[str, Any]] | None = None):
        self.rules = rules or []
        # Recorded (not raised) so tolerant callers (analysis pipeline) can
        # ignore bad stored rules, while interactive callers (Rules Studio
        # evaluate) can surface the problem to the user instead of
        # reporting a false "0 violations".
        self.parse_error: str | None = None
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
                elif parsed is not None:
                    self.parse_error = "YAML must be a rule mapping or a list of rules"
            except Exception as exc:
                self.parse_error = f"{type(exc).__name__}: {exc}"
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
                    if len(match_str) > MAX_PATTERN_LENGTH:
                        logger.warning(
                            "Skipping custom rule %s: pattern too long (%d chars)",
                            rule_id, len(match_str),
                        )
                        continue
                    try:
                        compiled = regex.compile(match_str)
                    except regex.error:
                        logger.warning("Skipping custom rule %s: invalid regex", rule_id, exc_info=True)
                        continue
                    # A bad user-supplied regex must not break evaluation
                    # of the remaining rules, nor hang the worker: the
                    # regex module enforces a timeout per search and the
                    # whole rule has a wall-clock budget.
                    deadline = time.monotonic() + RULE_TIME_BUDGET_SECONDS
                    timed_out = False
                    for idx, line in enumerate(lines):
                        remaining = deadline - time.monotonic()
                        if remaining <= 0:
                            timed_out = True
                            break
                        try:
                            matched = compiled.search(line, timeout=remaining)
                        except TimeoutError:
                            timed_out = True
                            break
                        except Exception:
                            logger.warning("Skipping custom rule %s: regex error", rule_id, exc_info=True)
                            timed_out = True
                            break
                        if matched:
                            findings.append({
                                "id": f"{rule_id}-{idx+1}",
                                "type": rule_id,
                                "severity": severity,
                                "line": idx + 1,
                                "message": f"Rule '{rule_name}' triggered: {message}",
                                "suggestion": suggestion,
                                "confidence": 0.9,
                                "cwe": rule.get("cwe"),
                                "source": "heuristic",
                                "rule_id": rule_id,
                                "evidence": line.strip()[:200],
                            })
                    if timed_out:
                        logger.warning(
                            "Custom rule %s exceeded its %.1fs evaluation budget; partial results kept",
                            rule_id, RULE_TIME_BUDGET_SECONDS,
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
                                "confidence": 0.9,
                                "cwe": rule.get("cwe"),
                                "source": "heuristic",
                                "rule_id": rule_id,
                                "evidence": line.strip()[:200],
                            })

        return findings
