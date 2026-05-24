import pytest
from backend.analyzer.rules.custom_rules import CustomRuleEngine

def test_custom_rule_engine_initialization_with_yaml():
    yaml_data = """
rules:
  - id: test-rule
    name: Test Rule
    severity: high
    languages:
      - python
    patterns:
      - type: regex
        value: 'print\\(.*\\)'
"""
    engine = CustomRuleEngine(rules_yaml=yaml_data)
    assert len(engine.rules) == 1
    assert engine.rules[0]["id"] == "test-rule"

def test_custom_rule_engine_initialization_with_yaml_list():
    yaml_data = """
- id: test-rule-2
  name: Test Rule 2
  severity: medium
  patterns:
    - type: substring
      value: "eval("
"""
    engine = CustomRuleEngine(rules_yaml=yaml_data)
    assert len(engine.rules) == 1
    assert engine.rules[0]["id"] == "test-rule-2"

def test_custom_rule_engine_invalid_yaml():
    engine = CustomRuleEngine(rules_yaml="invalid: yaml: :")
    assert len(engine.rules) == 0

def test_custom_rule_evaluate_regex():
    engine = CustomRuleEngine(rules=[{
        "id": "no-print",
        "name": "No Print",
        "severity": "low",
        "message": "Do not use print",
        "suggestion": "Use logging instead",
        "patterns": [
            {"type": "regex", "value": "print\\(.*\\)"}
        ]
    }])
    code = "def foo():\n    print('hello')\n    x = 1"
    findings = engine.evaluate(code, "test.py", "python")
    assert len(findings) == 1
    assert findings[0]["id"] == "no-print-2"
    assert findings[0]["line"] == 2
    assert findings[0]["severity"] == "low"

def test_custom_rule_evaluate_substring():
    engine = CustomRuleEngine(rules=[{
        "id": "no-eval",
        "name": "No Eval",
        "severity": "high",
        "patterns": [
            {"type": "substring", "value": "eval("}
        ]
    }])
    code = "x = eval('1 + 1')"
    findings = engine.evaluate(code, "test.py", "python")
    assert len(findings) == 1
    assert findings[0]["id"] == "no-eval-1"

def test_custom_rule_evaluate_language_filter():
    engine = CustomRuleEngine(rules=[{
        "id": "python-only",
        "languages": ["python"],
        "patterns": [{"type": "substring", "value": "foo"}]
    }])
    # Should not trigger for javascript
    js_findings = engine.evaluate("foo = 1;", "test.js", "javascript")
    assert len(js_findings) == 0
    
    # Should trigger for python
    py_findings = engine.evaluate("foo = 1", "test.py", "python")
    assert len(py_findings) == 1

def test_custom_rule_evaluate_invalid_regex():
    engine = CustomRuleEngine(rules=[{
        "id": "bad-regex",
        "patterns": [{"type": "regex", "value": "["}]
    }])
    findings = engine.evaluate("test", "test.py", "python")
    assert len(findings) == 0
