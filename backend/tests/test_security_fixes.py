"""Regression tests for security and robustness fixes."""

import os

import pytest
from pydantic import ValidationError

from backend.analyzer.rules.custom_rules import CustomRuleEngine
from backend.api.auth import create_access_token, create_refresh_token, verify_token
from backend.api.main import resolve_within
from backend.api.routes import normalize_finding
from backend.config.settings import Settings


# ── Token types ──────────────────────────────────────────────────────────
def test_access_token_is_accepted():
    token = create_access_token("user@example.com")
    assert verify_token(token) == "user@example.com"


def test_refresh_token_is_rejected_as_access_token():
    token = create_refresh_token("user@example.com")
    assert verify_token(token) is None


# ── SPA path traversal ───────────────────────────────────────────────────
def test_resolve_within_blocks_traversal(tmp_path):
    root = tmp_path / "dist"
    root.mkdir()
    (root / "index.html").write_text("ok")
    assert resolve_within(str(root), "index.html") == str(root / "index.html")
    assert resolve_within(str(root), "../secret.txt") is None
    assert resolve_within(str(root), "assets/../../etc/passwd") is None


def test_resolve_within_allows_nested_file(tmp_path):
    root = tmp_path / "dist"
    (root / "assets").mkdir(parents=True)
    (root / "assets" / "app.js").write_text("js")
    resolved = resolve_within(str(root), "assets/app.js")
    assert resolved and os.path.isfile(resolved)


# ── SECRET_KEY validation ───────────────────────────────────────────────
@pytest.mark.parametrize(
    "bad_secret",
    [
        "default-insecure-secret-key-change-in-production-123456",
        "your-secret-key-change-in-production",
        "short",
        "x" * 32 + "change-me",
    ],
)
def test_placeholder_secret_keys_are_rejected(bad_secret):
    with pytest.raises(ValidationError):
        Settings(SECRET_KEY=bad_secret)


def test_strong_secret_key_is_accepted():
    settings = Settings(SECRET_KEY="9f2c1d7e4b8a4c6f9d0e1a2b3c4d5e6f")
    assert settings.SECRET_KEY.startswith("9f2c")


# ── Custom rules: flat Rules Studio schema ──────────────────────────────
FLAT_RULE = """
name: No eval
severity: high
pattern: "eval\\\\("
message: Avoid eval
"""


def test_flat_rule_schema_is_supported():
    engine = CustomRuleEngine(rules_yaml=FLAT_RULE)
    findings = engine.evaluate("result = eval('1+1')", "file.py", "python")
    assert findings
    assert findings[0]["severity"] == "high"
    assert findings[0]["line"] == 1


def test_list_rule_schema_still_supported():
    yaml_def = """
- name: No print
  severity: low
  patterns:
    - type: substring
      value: print(
"""
    engine = CustomRuleEngine(rules_yaml=yaml_def)
    assert engine.evaluate("print('hi')", "file.py", "python")


# ── LLM finding normalisation ───────────────────────────────────────────
def test_normalize_finding_coerces_bad_llm_output():
    result = normalize_finding(
        {"message": "Problem", "line": "12", "severity": "SEVERE", "type": None}
    )
    assert result is not None
    assert result["line"] == 12
    assert result["severity"] == "info"
    assert result["type"] == "general"


def test_normalize_finding_drops_unusable_output():
    assert normalize_finding("not a dict") is None
    assert normalize_finding({"line": 3}) is None  # no message
    assert normalize_finding({"message": "", "line": 3}) is None


def test_normalize_finding_handles_missing_line():
    result = normalize_finding({"message": "Oops", "severity": "high"})
    assert result is not None
    assert result["line"] == 0
