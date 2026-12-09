"""Slice C engine regressions: language-aware security patterns,
Python AST rules, syntax-error findings, provenance stamps."""

from backend.analyzer.detectors.scanners import SecurityScanner


def _types(issues):
    return {(i["type"], i.get("source")) for i in issues}


def test_javascript_eval_and_template_sql_detected():
    code = (
        "const x = eval(userInput);\n"
        "db.query(`SELECT * FROM t WHERE id=${id}`);\n"
        "el.innerHTML = userHtml;\n"
    )
    scanner = SecurityScanner()
    issues = scanner.scan(code, "a.js", "javascript")
    types = _types(issues)
    assert ("CWE-95", "heuristic") in types
    assert ("CWE-89", "heuristic") in types
    assert ("CWE-79", "heuristic") in types
    assert all(i["confidence"] <= 0.7 for i in issues if i["source"] == "heuristic")


def test_javascript_syntax_error_reported():
    issues = SecurityScanner().scan("const x = ;\n", "a.js", "javascript")
    assert any(i["type"] == "syntax_error" and i["source"] == "deterministic" for i in issues)


def test_typescript_is_regex_only_without_syntax_finding():
    # esprima cannot parse TS: no crash, and no fake syntax_error finding.
    code = "const x: number = eval(y) as any;\n"
    issues = SecurityScanner().scan(code, "a.ts", "typescript")
    assert ("CWE-95", "heuristic") in types_of(issues)
    assert not any(i["type"] == "syntax_error" for i in issues)


def types_of(issues):
    return {(i["type"], i.get("source")) for i in issues}


def test_python_ast_eval_pickle_shell_are_deterministic():
    code = (
        "import pickle, subprocess\n"
        "eval(user)\n"
        "data = pickle.loads(blob)\n"
        "subprocess.run(cmd, shell=True)\n"
    )
    issues = SecurityScanner().scan(code, "a.py", "python")
    det = {i["type"] for i in issues if i["source"] == "deterministic"}
    assert {"CWE-95", "CWE-502", "CWE-78"} <= det


def test_python_syntax_error_is_a_finding_not_silent_skip():
    issues = SecurityScanner().scan("def broken(:\n", "a.py", "python")
    assert any(i["type"] == "syntax_error" for i in issues)


def test_java_and_cpp_patterns():
    java = 'Runtime.getRuntime().exec(cmd);\nstmt.executeQuery("SELECT " + col);\n'
    java_issues = SecurityScanner().scan(java, "A.java", "java")
    assert {"CWE-78", "CWE-89"} <= {i["type"] for i in java_issues}

    cpp = "strcpy(dst, src);\nsystem(cmd.c_str());\n"
    cpp_issues = SecurityScanner().scan(cpp, "a.cpp", "cpp")
    assert {"CWE-120", "CWE-78"} <= {i["type"] for i in cpp_issues}


def test_clean_python_produces_no_security_findings():
    code = "def add(a, b):\n    return a + b\n"
    assert SecurityScanner().scan(code, "a.py", "python") == []
