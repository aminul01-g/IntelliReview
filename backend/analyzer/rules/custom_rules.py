import re
from typing import Any, Dict, List
import yaml


class CustomRuleEngine:
    """Compiles and executes custom YAML defined quality and security rules against code."""

    def __init__(self, rules_yaml: str = "", rules: List[Dict[str, Any]] = None):
        self.rules = rules or []
        if rules_yaml:
            try:
                parsed = yaml.safe_load(rules_yaml)
                if isinstance(parsed, list):
                    self.rules.extend(parsed)
                elif isinstance(parsed, dict) and "rules" in parsed:
                    self.rules.extend(parsed["rules"])
            except Exception:
                pass

    def evaluate(self, code: str, filepath: str, language: str) -> List[Dict[str, Any]]:
        findings = []
        lines = code.splitlines()

        for rule in self.rules:
            rule_id = rule.get("id", "custom-rule")
            rule_name = rule.get("name", "Custom Rule")
            severity = rule.get("severity", "medium").lower()
            message = rule.get("message", "Custom rule triggered")
            suggestion = rule.get("suggestion", "Fix the matching logic")
            
            # Filter by language
            target_langs = rule.get("languages", [])
            if target_langs and language.lower() not in [l.lower() for l in target_langs]:
                continue
                
            # Perform patterns checks
            for pattern_def in rule.get("patterns", []):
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
                    except Exception:
                        pass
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
