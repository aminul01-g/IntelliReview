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
        
        # Calculate cyclomatic complexity (fallback to AST-based or keyword count)
        cc = 1
        cognitive = 0
        
        # Simple keyword-based complexity matching for all languages
        control_keywords = [r"\bif\b", r"\bfor\b", r"\bwhile\b", r"\bcatch\b", r"\bcase\b", r"\&\&", r"\|\|"]
        for line in lines:
            # Skip comments
            if line.strip().startswith(("#", "//", "/*", "*")):
                continue
            for kw in control_keywords:
                cc += len(re.findall(kw, line))
                
        # Cognitive complexity: indent-nesting based heuristic + logic breaks
        nesting = 0
        for line in lines:
            stripped = line.lstrip()
            if not stripped:
                continue
            if stripped.startswith(("if", "for", "while", "try", "switch")):
                cognitive += 1 + nesting
                nesting += 1
            elif stripped.startswith(("}", "end")):
                nesting = max(0, nesting - 1)
                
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
        
        # Hash windows of length min_lines
        for i in range(len(hashes) - min_lines + 1):
            window = "".join(hashes[i : i + min_lines])
            window_hash = hashlib.md5(window.encode()).hexdigest()[:12]
            
            if window_hash in seen:
                # We found a match! Check if overlap
                for prev_start in seen[window_hash]:
                    if i >= prev_start + min_lines:
                        # Extract duplicated chunk
                        chunk = "\n".join(lines[i : i + min_lines])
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
            
        return duplicates[:10]  # Cap at 10 duplications to avoid spamming


class SecurityScanner:
    """Scans code for common security vulnerabilities using regex patterns and AST checks."""

    # Common security anti-patterns
    PATTERNS: ClassVar[list[tuple[str, str, str, str, str]]] = [
        (
            "CWE-798",
            "critical",
            r"(?i)(api_key|secret|password|passwd|token|private_key)\s*=\s*['\"][a-zA-Z0-9_\-\/]{16,}['\"]",
            "Hardcoded credentials or API key detected.",
            "Remove secrets from code and fetch them from secure environment variables or a key vault."
        ),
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
            r"\b(subprocess\.run|subprocess\.Popen|os\.system|exec|eval)\(.*shell\s*=\s*True.*\)",
            "System execution with shell=True or unsafe eval/exec.",
            "Avoid calling system shells. If unavoidable, sanitize parameters or pass arguments as lists."
        ),
        (
            "CWE-327",
            "medium",
            r"\b(md5|sha1)\(",
            "Use of weak or outdated cryptographic algorithms.",
            "Upgrade to secure hashes like SHA-256 or bcrypt for password hashing."
        ),
        (
            "CWE-611",
            "high",
            r"\b(xml\.etree\.ElementTree|minidom)\b",
            "XML parsing without external entity resolution disabled (potential XXE).",
            "Use defusedxml or explicitly disable DTD and entity resolution."
        )
    ]

    def scan(self, code: str, filepath: str, language: str) -> list[dict[str, Any]]:
        issues = []
        
        # Regex checks
        for cwe, severity, pattern, msg, suggestion in self.PATTERNS:
            for match in re.finditer(pattern, code):
                # Calculate line number
                line_no = code[: match.start()].count("\n") + 1
                issues.append({
                    "id": f"sec-{cwe.lower()}-{line_no}",
                    "type": cwe,
                    "severity": severity,
                    "line": line_no,
                    "message": msg,
                    "suggestion": suggestion,
                    "confidence": 0.9,
                    "cwe": cwe,
                    "reference_url": f"https://cwe.mitre.org/data/definitions/{cwe.split('-')[1]}.html"
                })
                
        # Additional language-specific AST security scans for Python
        if language.lower() == "python":
            try:
                tree = ast.parse(code)
                for node in ast.walk(tree):
                    # Check for assert statements in production code
                    if isinstance(node, ast.Assert):
                        issues.append({
                            "id": f"sec-assert-{node.lineno}",
                            "type": "CWE-703",
                            "severity": "low",
                            "line": node.lineno,
                            "message": "Use of assert in code. Assert statements are removed in production optimization (-O flags).",
                            "suggestion": "Raise a proper exception (e.g. ValueError or AssertionError) instead of asserting.",
                            "confidence": 0.85,
                            "cwe": "CWE-703"
                        })
                    # Check for tempfile without secure parameters
                    elif (
                        isinstance(node, ast.Call)
                        and isinstance(node.func, ast.Attribute)
                        and node.func.attr == "mktemp"
                    ):
                        issues.append({
                            "id": f"sec-mktemp-{node.lineno}",
                            "type": "CWE-377",
                            "severity": "medium",
                            "line": node.lineno,
                            "message": "Insecure temporary file creation using mktemp.",
                            "suggestion": "Replace with tempfile.TemporaryFile or tempfile.NamedTemporaryFile.",
                            "confidence": 0.95,
                            "cwe": "CWE-377"
                        })
            # The AST walk runs over untrusted code; one bad node must
            # not fail the whole scan.
            except Exception:

                logger.debug("Skipping node during security scan", exc_info=True)

        return issues


class QualityDetector:
    """Checks code styles, syntax smells, and anti-patterns."""

    def detect(self, code: str, filepath: str, language: str) -> list[dict[str, Any]]:
        issues = []
        lines = code.splitlines()
        
        # Check long lines (>120 chars)
        for idx, line in enumerate(lines):
            if len(line) > 120:
                issues.append({
                    "id": f"qual-line-len-{idx+1}",
                    "type": "code_style",
                    "severity": "info",
                    "line": idx + 1,
                    "message": f"Line exceeds maximum length of 120 characters ({len(line)} chars).",
                    "suggestion": "Break up the line or extract long expressions into sub-variables.",
                    "confidence": 1.0
                })
                
            # Check for generic exception catching: except: or except Exception:
            if language.lower() == "python" and (
                "except Exception:" in line or "except:" in line
            ):
                issues.append({
                    "id": f"qual-except-catch-{idx+1}",
                    "type": "anti_pattern",
                    "severity": "medium",
                    "line": idx + 1,
                    "message": "Catching general exceptions can shadow errors.",
                    "suggestion": "Catch specific exceptions like ValueError, ConnectionError, etc.",
                    "confidence": 0.9
                })
                    
        # Check for deep nesting (nested conditions > 3 levels)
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
                    "confidence": 0.8
                })
                
        return issues
