"""Tests for skeleton test suggestions (Slice C)."""

import pytest

from backend.repo_intel.graph import SourceFile
from backend.repo_intel.test_suggest import suggest_tests

PY_FILES = [
    SourceFile(path="app/pricing.py", content=(
        "def calculate_total(price, quantity):\n"
        "    \"\"\"Total for quantity items.\"\"\"\n"
        "    return price * quantity\n\n"
        "class Cart:\n"
        "    def add(self, item):\n"
        "        return item\n\n"
        "def _private_helper():\n"
        "    return 1\n"
    )),
    SourceFile(path="app/db.py", content=(
        "def fetch_user(conn, user_id):\n"
        "    return conn.execute('SELECT 1')\n"
    )),
]

JS_FILES = [
    SourceFile(path="src/label.js", content=(
        "function formatLabel(value) { return String(value); }\n"
    )),
]


def test_python_suggestions_cover_public_symbols_only():
    result = suggest_tests(PY_FILES, "app/pricing.py")
    symbols = {s["symbol"] for s in result["suggestions"]}
    assert "calculate_total" in symbols
    assert "Cart.add" in symbols
    assert "_private_helper" not in symbols
    code = result["generatedCode"]
    assert "def test_calculate_total_behaves_as_expected" in code
    assert "TODO" in code
    assert result["suggestedFilename"] == "app/test_pricing.py"


def test_python_mock_placeholder_and_import():
    result = suggest_tests(PY_FILES, "app/db.py")
    assert "Mock()" in result["generatedCode"]
    assert "from unittest.mock import Mock" in result["generatedCode"]
    assert "user_id=1" in result["generatedCode"]


def test_js_skeleton_generation():
    result = suggest_tests(JS_FILES, "src/label.js")
    assert result["suggestions"][0]["symbol"] == "formatLabel"
    assert 'describe("formatLabel"' in result["generatedCode"]
    assert result["suggestedFilename"] == "src/label.test.js"


def test_suggest_unknown_path_and_language_rejected():
    with pytest.raises(ValueError, match="not in snapshot"):
        suggest_tests(PY_FILES, "app/missing.py")
    with pytest.raises(ValueError, match="support Python and JS/TS"):
        suggest_tests([SourceFile(path="README.md", content="# hi\n")], "README.md")
