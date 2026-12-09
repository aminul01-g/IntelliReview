"""Tests for the dataflow-lite finding verifier (Slice A)."""

from backend.analyzer.detectors.scanners import SecurityScanner
from backend.analyzer.detectors.verification import (
    evidence_strength,
    verify_finding,
    verify_findings,
)


def _scan_and_verify(code: str, language: str, filename: str) -> list[dict]:
    findings = SecurityScanner().scan(code, filename, language)
    return verify_findings(code, language, findings)


def test_python_fstring_sqli_from_parameter_is_confirmed():
    code = (
        "def find_user(name, conn):\n"
        "    cursor = conn.cursor()\n"
        "    cursor.execute(f\"SELECT * FROM users WHERE name = '{name}'\")\n"
    )
    findings = _scan_and_verify(code, "python", "x.py")
    sqli = [f for f in findings if f["type"] == "CWE-89"]
    assert len(sqli) == 1
    verdict = sqli[0]["verification"]
    assert verdict["status"] == "confirmed"
    assert verdict["evidence_chain"] == ["name"]
    assert verdict["method"] == "python-ast-taint-lite"


def test_python_indirect_variable_flow_is_confirmed():
    # The regex tier does not fire here (no interpolation at the sink), so the
    # verifier is exercised directly with a synthetic finding.
    code = (
        "def find_user(name, conn):\n"
        "    query = f\"SELECT * FROM users WHERE name = '{name}'\"\n"
        "    conn.execute(query)\n"
    )
    verdict = verify_finding(code, "python", {"type": "CWE-89", "line": 3})
    assert verdict is not None
    assert verdict["status"] == "confirmed"
    assert verdict["evidence_chain"] == ["query"] or "name" in verdict["evidence_chain"]


def test_python_sanitised_sink_is_marked_sanitized():
    code = (
        "def find_user(name, conn):\n"
        "    conn.execute(f\"SELECT * FROM users WHERE name = '{escape(name)}'\")\n"
    )
    verdict = verify_finding(code, "python", {"type": "CWE-89", "line": 2})
    assert verdict is not None
    assert verdict["status"] == "sanitized"


def test_python_literal_sink_is_unconfirmed():
    code = (
        "def find_all(conn):\n"
        "    conn.execute(\"SELECT * FROM users\")\n"
    )
    verdict = verify_finding(code, "python", {"type": "CWE-89", "line": 2})
    assert verdict is not None
    assert verdict["status"] == "unconfirmed"


def test_python_eval_of_parameter_is_confirmed():
    code = "def run(expr):\n    return eval(expr)\n"
    findings = _scan_and_verify(code, "python", "x.py")
    eval_findings = [f for f in findings if f["type"] == "CWE-95"]
    assert len(eval_findings) == 1
    assert eval_findings[0]["verification"]["status"] == "confirmed"


def test_python_syntax_error_yields_unknown_not_exception():
    verdict = verify_finding("def broken(:\n", "python", {"type": "CWE-89", "line": 1})
    assert verdict is not None
    assert verdict["status"] == "unknown"


def test_js_innerhtml_from_parameter_is_confirmed():
    code = (
        "function render(userHtml) {\n"
        "  document.getElementById(\"out\").innerHTML = userHtml;\n"
        "}\n"
    )
    findings = _scan_and_verify(code, "javascript", "x.js")
    xss = [f for f in findings if f["type"] == "CWE-79"]
    assert len(xss) == 1
    assert xss[0]["verification"]["status"] == "confirmed"
    assert xss[0]["verification"]["method"] == "js-line-taint-lite"


def test_js_sanitised_innerhtml_is_marked_sanitized():
    code = (
        "function render(userHtml) {\n"
        "  el.innerHTML = DOMPurify.sanitize(userHtml);\n"
        "}\n"
    )
    findings = _scan_and_verify(code, "javascript", "x.js")
    xss = [f for f in findings if f["type"] == "CWE-79"]
    assert len(xss) == 1
    assert xss[0]["verification"]["status"] == "sanitized"


def test_js_template_sqli_from_parameter_is_confirmed():
    code = (
        "function find(db, id) {\n"
        "  db.query(`SELECT * FROM t WHERE id = ${id}`);\n"
        "}\n"
    )
    findings = _scan_and_verify(code, "javascript", "x.js")
    sqli = [f for f in findings if f["type"] == "CWE-89"]
    assert len(sqli) == 1
    assert sqli[0]["verification"]["status"] == "confirmed"


def test_non_verifiable_type_is_left_unenriched():
    code = "api_key = \"sk-live-9f8e7d6c5b4a39281706\"\n"
    findings = _scan_and_verify(code, "python", "x.py")
    secrets = [f for f in findings if f["type"] == "CWE-798"]
    assert secrets, "expected the hardcoded-secret heuristic to fire"
    assert "verification" not in secrets[0]
    assert verify_finding(code, "python", {"type": "CWE-798", "line": 1}) is None


def test_unsupported_language_yields_unknown():
    verdict = verify_finding("void f(char* x) { system(x); }", "cpp", {"type": "CWE-78", "line": 1})
    assert verdict is not None
    assert verdict["status"] == "unknown"
    assert verdict["method"] == "unsupported-language"


def test_verify_findings_does_not_mutate_input():
    code = "def f(name, conn):\n    conn.execute(f\"SELECT '{name}'\")\n"
    findings = SecurityScanner().scan(code, "x.py", "python")
    before = [dict(f) for f in findings]
    verify_findings(code, "python", findings)
    assert findings == before


def test_evidence_strength_labels_follow_method_and_status():
    # Python-AST / cross-file confirmations are the strongest evidence the
    # verifier produces; the JS line approximation is deliberately weaker,
    # and "unknown" carries no evidence either way. These are ordinal
    # labels, not calibrated probabilities (see verification docstring).
    py = verify_finding(
        "def f(name, conn):\n    conn.execute(f\"SELECT '{name}'\")\n",
        "python", {"type": "CWE-89", "line": 2},
    )
    assert py is not None and py["evidence_strength"] == "strong"

    js = verify_finding(
        "function render(userHtml) {\n  el.innerHTML = userHtml;\n}\n",
        "javascript", {"type": "CWE-79", "line": 2},
    )
    assert js is not None and js["status"] == "confirmed" and js["evidence_strength"] == "weak"

    sanitized = verify_finding(
        "def f(name, conn):\n    conn.execute(f\"SELECT '{escape(name)}'\")\n",
        "python", {"type": "CWE-89", "line": 2},
    )
    assert sanitized is not None and sanitized["evidence_strength"] == "moderate"

    unknown = verify_finding("void f(char* x) { system(x); }", "cpp", {"type": "CWE-78", "line": 1})
    assert unknown is not None and unknown["evidence_strength"] == "none"

    assert evidence_strength({"status": "confirmed", "method": "crossfile-taint"}) == "strong"
    assert evidence_strength(None) == "none"
    assert evidence_strength({"status": "unknown", "method": "python-ast-taint-lite"}) == "none"
