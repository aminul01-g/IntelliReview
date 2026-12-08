import ast
import hashlib
import logging
import re
from typing import Any, ClassVar

logger = logging.getLogger(__name__)


class ComplexityAnalyzer:
    """Calculates complexity metrics: lines of code, cyclomatic complexity, cognitive complexity."""

    def analyze(self, code: str, language: str) -> dict[str, Any]:
        lines = code.splitlines()
        loc = len(lines)

        # Calculate cyclomatic complexity (keyword count heuristic)
        cc = 1

        control_keywords = [r"\bif\b", r"\bfor\b", r"\bwhile\b", r"\bcatch\b", r"\bcase\b", r"\&\&", r"\|\|"]
        for line in lines:
            # Skip comments
            if line.strip().startswith(("#", "//", "/*", "*")):
                continue
            for kw in control_keywords:
                cc += len(re.findall(kw, line))

        # Cognitive complexity heuristic, per language family:
        # - indent-based languages (Python): nesting follows leading whitespace
        # - brace languages: nesting follows { } balance
        cognitive = 0
        is_python = language.lower() == "python"
        brace_depth = 0
        for line in lines:
            stripped = line.strip()
            if not stripped:
                continue
            if stripped.startswith(("if", "for", "while", "try", "switch", "catch")) and re.match(
                r"(if|for|while|try|switch|catch)\b", stripped
            ):
                nesting = (len(line) - len(line.lstrip())) // 4 if is_python else brace_depth
                cognitive += 1 + max(0, nesting)
            if not is_python:
                brace_depth = max(0, brace_depth + line.count("{") - line.count("}"))

        # Maintainability index helper
        mi = max(0, min(100, int(171 - 5.2 * (cc / max(loc, 1)) - 0.23 * loc)))

        return {
            "lines_of_code": loc,
            "complexity": round(float(cc), 2),
            "average_complexity": round(float(cc), 2),
            "cyclomatic_complexity": round(float(cc), 2),
            "cognitive_complexity": cognitive,
            "maintainability_index": mi
        }


class DuplicationDetector:
    """Finds duplicated blocks of code using line hashing."""

    def detect(self, code: str, min_lines: int = 5) -> list[dict[str, Any]]:
        lines = [line.strip() for line in code.splitlines()]
        hashes = [hashlib.md5(line.encode()).hexdigest()[:8] for line in lines]

        duplicates = []
        seen: dict[str, list[int]] = {}
        seen_pairs: set[tuple[int, int]] = set()

        for i in range(len(hashes) - min_lines + 1):
            window_lines = lines[i:i + min_lines]
            if all(not wl for wl in window_lines):
                continue  # blank runs are not duplicated logic
            window = "".join(hashes[i:i + min_lines])
            window_hash = hashlib.md5(window.encode()).hexdigest()[:12]

            if window_hash in seen:
                for prev_start in seen[window_hash]:
                    if i >= prev_start + min_lines and (prev_start, i) not in seen_pairs:
                        seen_pairs.add((prev_start, i))
                        chunk = "\n".join(window_lines)
                        duplicates.append({
                            "block1_start": prev_start + 1,
                            "block2_start": i + 1,
                            "lines_count": min_lines,
                            "similarity": 100.0,
                            "code_snippet": chunk
                        })
            else:
                seen[window_hash] = []
            seen[window_hash].append(i)

        return duplicates[:10]


# Pattern tuple: (cwe, severity, regex, message, suggestion)
_GENERIC_PATTERNS: list[tuple[str, str, str, str, str]] = [
    (
        "CWE-798",
        "critical",
        r"(?i)(api_key|secret|password|passwd|token|private_key)\s*=\s*['\"][a-zA-Z0-9_\-\/]{16,}['\"]",
        "Hardcoded credentials or API key detected.",
        "Remove secrets from code and fetch them from secure environment variables or a key vault."
    ),
    (
        "CWE-327",
        "medium",
        r"\b(md5|sha1)\(",
        "Use of weak or outdated cryptographic algorithms.",
        "Upgrade to secure hashes like SHA-256 or bcrypt for password hashing."
    ),
]

_PYTHON_PATTERNS: list[tuple[str, str, str, str, str]] = [
    (
        "CWE-89",
        "critical",
        r"(?i)(select|insert|update|delete|raw)\(.*%\s*\w+\)|execute\(.*f['\"].*\{\w+\}.*['\"]\)",
        "Potential SQL Injection vulnerability via raw string interpolation.",
        "Use parameterized queries / bind parameters instead of formatting parameters inside SQL statements."
    ),
    (
        "CWE-78",
        "high",
        r"\b(subprocess\.run|subprocess\.Popen|os\.system)\(.*shell\s*=\s*True.*\)",
        "System execution with shell=True or unsafe eval/exec.",
        "Avoid calling system shells. If unavoidable, sanitize parameters or pass arguments as lists."
    ),
    (
        "CWE-611",
        "high",
        r"\b(xml\.etree\.ElementTree|minidom)\b",
        "XML parsing without external entity resolution disabled (potential XXE).",
        "Use defusedxml or explicitly disable DTD and entity resolution."
    ),
    (
        "CWE-502",
        "high",
        r"\b(pickle\.loads?|yaml\.load)\s*\(",
        "Deserialization of untrusted data (pickle/yaml.load).",
        "Avoid pickle for untrusted input; use JSON or signed data. Use yaml.safe_load."
    ),
]

_JAVASCRIPT_PATTERNS: list[tuple[str, str, str, str, str]] = [
    (
        "CWE-95",
        "high",
        r"\beval\s*\(",
        "Use of eval() on potentially untrusted input.",
        "Avoid eval(); parse data explicitly or use a safe interpreter with restricted scope."
    ),
    (
        "CWE-95",
        "high",
        r"\bnew\s+Function\s*\(",
        "Dynamic code construction via the Function constructor.",
        "Avoid new Function(); restructure so behaviour is selected from fixed code paths."
    ),
    (
        "CWE-79",
        "medium",
        r"\.innerHTML\s*=",
        "Assignment to innerHTML can enable cross-site scripting if the value is untrusted.",
        "Use textContent or escape/sanitize HTML before insertion."
    ),
    (
        "CWE-79",
        "medium",
        r"\bdocument\.write\s*\(",
        "document.write() with dynamic content can enable XSS and blocks parsing.",
        "Build DOM nodes with textContent instead of document.write."
    ),
    (
        "CWE-89",
        "critical",
        r"(query|execute)\s*\([^)]*`[^`]*\$\{",
        "SQL query built with template-literal interpolation.",
        "Use parameterized queries/prepared statements; never interpolate values into SQL text."
    ),
    (
        "CWE-78",
        "high",
        r"\bexec\s*\([^)]*(\+|`[^`]*\$\{)",
        "Shell command built by string concatenation/interpolation.",
        "Use execFile/spawn with an argument array and a fixed binary path."
    ),
]

_JAVA_PATTERNS: list[tuple[str, str, str, str, str]] = [
    (
        "CWE-78",
        "high",
        r"Runtime\.getRuntime\(\)\.exec\s*\(",
        "Runtime.exec() executes an operating-system command.",
        "Avoid shell commands; if required, pass a fixed argument array and validate inputs."
    ),
    (
        "CWE-95",
        "medium",
        r"\.eval\s*\(",
        "ScriptEngine.eval() executes dynamically supplied script code.",
        "Avoid evaluating untrusted scripts; restrict engine scope and inputs."
    ),
    (
        "CWE-89",
        "critical",
        r"\.(executeQuery|executeUpdate|execute)\s*\([^;]*(\+|String\.format)",
        "SQL statement built by string concatenation/formatting.",
        "Use PreparedStatement with bound parameters."
    ),
    (
        "CWE-502",
        "high",
        r"\bnew\s+ObjectInputStream\s*\(",
        "Java deserialization (ObjectInputStream) of untrusted data.",
        "Do not deserialize untrusted data; use a data format like JSON and validate fields."
    ),
    (
        "CWE-327",
        "medium",
        r"(?i)MessageDigest\.getInstance\(\s*\"(md5|sha1)\"",
        "Weak hash algorithm (MD5/SHA1) requested.",
        "Use SHA-256 or stronger; use a password KDF (bcrypt/argon2) for credentials."
    ),
]

_CPP_PATTERNS: list[tuple[str, str, str, str, str]] = [
    (
        "CWE-120",
        "high",
        r"\b(strcpy|strcat|sprintf|gets)\s*\(",
        "Use of a buffer-overflow-prone C function (strcpy/strcat/sprintf/gets).",
        "Use sized alternatives (strncpy/snprintf/fgets with explicit bounds) or std::string."
    ),
    (
        "CWE-78",
        "high",
        r"\bsystem\s*\(",
        "system() executes a shell command string.",
        "Avoid system(); use exec-family calls with fixed argv and validate inputs."
    ),
]

_LANGUAGE_PATTERNS: dict[str, list[tuple[str, str, str, str, str]]] = {
    "python": _PYTHON_PATTERNS,
    "javascript": _JAVASCRIPT_PATTERNS,
    "typescript": _JAVASCRIPT_PATTERNS,
    "js": _JAVASCRIPT_PATTERNS,
    "ts": _JAVASCRIPT_PATTERNS,
    "jsx": _JAVASCRIPT_PATTERNS,
    "tsx": _JAVASCRIPT_PATTERNS,
    "java": _JAVA_PATTERNS,
    "cpp": _CPP_PATTERNS,
    "c": _CPP_PATTERNS,
    "c++": _CPP_PATTERNS,
}


class SecurityScanner:
    """Scans code for security anti-patterns.

    Two evidence tiers, stamped via the ``source`` field:
    - ``deterministic``: Python AST-verified call shapes and syntax checks.
    - ``heuristic``: regex pattern matches (may fire in comments/strings;
      confidence is capped accordingly and must not be read as proof of
      exploitability).
    """

    # Kept for backwards compatibility with older callers/tests.
    PATTERNS: ClassVar[list[tuple[str, str, str, str, str]]] = _GENERIC_PATTERNS + _PYTHON_PATTERNS

    def scan(self, code: str, filepath: str, language: str) -> list[dict[str, Any]]:
        issues: list[dict[str, Any]] = []
        lang = language.lower()
        lines = code.splitlines()

        patterns = _GENERIC_PATTERNS + _LANGUAGE_PATTERNS.get(lang, [])
        # Unknown languages still get the generic (secret/weak-hash) checks.
        for cwe, severity, pattern, msg, suggestion in patterns:
            for match in re.finditer(pattern, code):
                line_no = code[:match.start()].count("\n") + 1
                issues.append({
                    "id": f"sec-{cwe.lower()}-{line_no}",
                    "type": cwe,
                    "severity": severity,
                    "line": line_no,
                    "message": msg,
                    "suggestion": suggestion,
                    "confidence": 0.7,
                    "cwe": cwe,
                    "source": "heuristic",
                    "rule_id": cwe,
                    "evidence": lines[line_no - 1].strip()[:200] if line_no <= len(lines) else None,
                    "reference_url": f"https://cwe.mitre.org/data/definitions/{cwe.split('-')[1]}.html"
                })

        if lang in ("javascript", "js"):
            issues.extend(self._scan_javascript_syntax(code))

        if lang == "python":
            issues.extend(self._scan_python_ast(code))

        return issues

    def _scan_javascript_syntax(self, code: str) -> list[dict[str, Any]]:
        """Wire the esprima JS parser into the live path for syntax checks.

        TypeScript/JSX are deliberately excluded: esprima's parseScript
        cannot parse them, so they stay regex-only (documented honestly).
        """
        try:
            import esprima
        except Exception:
            logger.debug("esprima unavailable; skipping JS syntax check", exc_info=True)
            return []
        try:
            esprima.parseScript(code, {"loc": True, "tolerant": True})
            return []
        except Exception as exc:  # noqa: BLE001 - parse failure is reported as data
            return [{
                "id": "sec-syntax-error",
                "type": "syntax_error",
                "severity": "medium",
                "line": 1,
                "message": f"JavaScript syntax error: {exc}",
                "suggestion": "Fix the syntax error; analysis below is pattern-based only.",
                "confidence": 0.9,
                "source": "deterministic",
                "rule_id": "syntax_error",
            }]

    def _scan_python_ast(self, code: str) -> list[dict[str, Any]]:
        issues: list[dict[str, Any]] = []
        try:
            tree = ast.parse(code)
        except SyntaxError as exc:
            return [{
                "id": f"sec-syntax-{exc.lineno or 0}",
                "type": "syntax_error",
                "severity": "medium",
                "line": exc.lineno or 1,
                "message": f"Python syntax error: {exc.msg}",
                "suggestion": "Fix the syntax error so AST checks can run.",
                "confidence": 1.0,
                "source": "deterministic",
                "rule_id": "syntax_error",
                "evidence": (exc.text or "").strip()[:200] or None,
            }]
        for node in ast.walk(tree):
            if isinstance(node, ast.Assert):
                issues.append({
                    "id": f"sec-assert-{node.lineno}",
                    "type": "CWE-703",
                    "severity": "low",
                    "line": node.lineno,
                    "message": "Use of assert in code. Assert statements are removed in production optimization (-O flags).",
                    "suggestion": "Raise a proper exception (e.g. ValueError or AssertionError) instead of asserting.",
                    "confidence": 0.85,
                    "cwe": "CWE-703",
                    "source": "deterministic",
                    "rule_id": "CWE-703",
                })
            elif isinstance(node, ast.Call):
                func = node.func
                qualified = ""
                if isinstance(func, ast.Name):
                    qualified = func.id
                elif isinstance(func, ast.Attribute):
                    qualified = func.attr
                    if isinstance(func.value, ast.Name):
                        qualified = f"{func.value.id}.{func.attr}"
                if qualified in {"eval", "exec"}:
                    issues.append({
                        "id": f"sec-{qualified}-{node.lineno}",
                        "type": "CWE-95",
                        "severity": "high",
                        "line": node.lineno,
                        "message": f"Direct use of {qualified}() executes dynamically supplied code.",
                        "suggestion": "Avoid eval/exec; parse the input explicitly or use a restricted evaluator.",
                        "confidence": 0.9,
                        "cwe": "CWE-95",
                        "source": "deterministic",
                        "rule_id": "CWE-95",
                    })
                elif qualified in {"pickle.load", "pickle.loads"}:
                    issues.append({
                        "id": f"sec-pickle-{node.lineno}",
                        "type": "CWE-502",
                        "severity": "high",
                        "line": node.lineno,
                        "message": "pickle deserialization can execute arbitrary code if the data is untrusted.",
                        "suggestion": "Do not unpickle untrusted data; use JSON or authenticated serialization.",
                        "confidence": 0.9,
                        "cwe": "CWE-502",
                        "source": "deterministic",
                        "rule_id": "CWE-502",
                    })
                elif qualified.endswith("mktemp"):
                    issues.append({
                        "id": f"sec-mktemp-{node.lineno}",
                        "type": "CWE-377",
                        "severity": "medium",
                        "line": node.lineno,
                        "message": "Insecure temporary file creation using mktemp.",
                        "suggestion": "Replace with tempfile.TemporaryFile or tempfile.NamedTemporaryFile.",
                        "confidence": 0.95,
                        "cwe": "CWE-377",
                        "source": "deterministic",
                        "rule_id": "CWE-377",
                    })
                elif qualified.startswith("subprocess.") and any(
                    kw.arg == "shell" and isinstance(kw.value, ast.Constant) and kw.value.value is True
                    for kw in node.keywords
                ):
                    issues.append({
                        "id": f"sec-shell-{node.lineno}",
                        "type": "CWE-78",
                        "severity": "high",
                        "line": node.lineno,
                        "message": "subprocess invoked with shell=True.",
                        "suggestion": "Pass an argument list with shell=False and validate any dynamic arguments.",
                        "confidence": 0.9,
                        "cwe": "CWE-78",
                        "source": "deterministic",
                        "rule_id": "CWE-78",
                    })
        return issues


class QualityDetector:
    """Checks code styles, syntax smells, and anti-patterns."""

    def detect(self, code: str, filepath: str, language: str) -> list[dict[str, Any]]:
        issues = []
        lines = code.splitlines()
        is_python = language.lower() == "python"

        for idx, line in enumerate(lines):
            if len(line) > 120:
                issues.append({
                    "id": f"qual-line-len-{idx+1}",
                    "type": "code_style",
                    "severity": "info",
                    "line": idx + 1,
                    "message": f"Line exceeds maximum length of 120 characters ({len(line)} chars).",
                    "suggestion": "Break up the line or extract long expressions into sub-variables.",
                    "confidence": 0.9,
                    "source": "heuristic",
                    "rule_id": "line_too_long",
                })

            # Catch bare or overly broad exception handlers (incl. `as e`).
            if is_python and re.match(r"\s*except\s*(Exception)?\s*(as\s+\w+)?\s*:", line):
                issues.append({
                    "id": f"qual-except-catch-{idx+1}",
                    "type": "anti_pattern",
                    "severity": "medium",
                    "line": idx + 1,
                    "message": "Catching general exceptions can shadow errors.",
                    "suggestion": "Catch specific exceptions like ValueError, ConnectionError, etc.",
                    "confidence": 0.8,
                    "source": "heuristic",
                    "rule_id": "broad_except",
                    "evidence": line.strip()[:200],
                })

        for idx, line in enumerate(lines):
            stripped = line.lstrip()
            indent = len(line) - len(stripped)
            nesting_depth = indent // 4
            if nesting_depth > 4 and stripped.startswith(("if ", "for ", "while ")):
                issues.append({
                    "id": f"qual-deep-nesting-{idx+1}",
                    "type": "anti_pattern",
                    "severity": "medium",
                    "line": idx + 1,
                    "message": f"Deep nesting detected ({nesting_depth} levels).",
                    "suggestion": "Extract nested logic into helper methods or use guard clauses to return early.",
                    "confidence": 0.7,
                    "source": "heuristic",
                    "rule_id": "deep_nesting",
                })

        return issues
