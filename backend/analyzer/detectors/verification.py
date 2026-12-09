"""Dataflow-lite verification of heuristic security findings.

The regex security scanner reports *pattern* matches: a SQL string built with
an f-string looks suspicious whether or not any untrusted value actually
reaches it. This module adds a small, deterministic intra-file dataflow check
on top of those findings and stamps each verifiable one with a verdict:

- ``confirmed``   — an untrusted value (function parameter, ``input()``,
  request/environ/argv source, or a variable derived from one) reaches the
  sink without passing through a recognised sanitiser.
- ``sanitized``   — tainted values reach the sink only inside sanitiser calls.
- ``unconfirmed`` — the sink argument is a literal/constant expression; no
  untrusted flow was found.
- ``unknown``     — the verifier could not decide (unsupported shape/language,
  sink not located, or analysis failure). Never presented as proof.

Scope is deliberately narrow and honest: single file, Python via :mod:`ast`,
JavaScript via a line-oriented approximation. It is *not* interprocedural,
not alias-aware, and JS results carry lower confidence. Verdicts enrich
findings; they never delete them and never change severity by themselves.

Each verdict also carries a categorical ``evidence_strength``
(``strong`` / ``moderate`` / ``weak`` / ``none``) summarising how much
trust the *method* behind the status deserves: a Python-AST or
cross-file ``confirmed`` is strong, a JS line-oriented ``confirmed`` is
weak, ``unknown`` is none. This is an ordinal label for presentation —
**not** a calibrated probability (idea N31): the labelled corpus is far
too small (11 checks) to estimate calibration error honestly, so no
percentage is attached to it.
"""

from __future__ import annotations

import ast
import logging
import re
from typing import Any

logger = logging.getLogger(__name__)

# Finding types (CWEs) this verifier understands. All others are left
# unenriched rather than stamped with a meaningless "unknown".
VERIFIABLE_TYPES = {"CWE-89", "CWE-78", "CWE-95", "CWE-79", "CWE-502"}

_SANITIZER_NAMES = {
    "escape", "quote", "quote_plus", "sanitize", "sanitise", "sanitize_html",
    "escape_html", "escapehtml", "parameterize", "parameterise", "validate",
    "int", "float", "bool", "encodeURIComponent", "escapeHtml",
    "DOMPurify.sanitize", "sanitizeHtml",
}

_SOURCE_CALLS = {"input", "getuserinputs"}  # bare-name source calls (Python)


def _qualified_name(func: ast.expr) -> str:
    if isinstance(func, ast.Name):
        return func.id
    if isinstance(func, ast.Attribute):
        base = _qualified_name(func.value)
        return f"{base}.{func.attr}" if base else func.attr
    return ""


def _is_sanitizer_call(node: ast.AST) -> bool:
    if not isinstance(node, ast.Call):
        return False
    qualified = _qualified_name(node.func)
    tail = qualified.rsplit(".", 1)[-1]
    return qualified in _SANITIZER_NAMES or tail in _SANITIZER_NAMES


def _contains_unsanitized_taint(node: ast.AST, tainted: set[str]) -> set[str]:
    """Tainted names used outside any sanitiser call subtree."""
    hits: set[str] = set()

    def visit(current: ast.AST) -> None:
        if _is_sanitizer_call(current):
            return  # sanitised subtree: do not descend
        if isinstance(current, ast.Name) and current.id in tainted:
            hits.add(current.id)
        for child in ast.iter_child_nodes(current):
            visit(child)

    visit(node)
    return hits


def _mentions_sanitized_taint(node: ast.AST, tainted: set[str]) -> set[str]:
    hits: set[str] = set()

    def visit(current: ast.AST) -> None:
        if _is_sanitizer_call(current):
            for sub in ast.walk(current):
                if isinstance(sub, ast.Name) and sub.id in tainted:
                    hits.add(sub.id)
            return
        for child in ast.iter_child_nodes(current):
            visit(child)

    visit(node)
    return hits


class _Scope:
    __slots__ = ("assignments", "params", "tainted")

    def __init__(self, params: set[str]) -> None:
        self.params = set(params)
        self.assignments: dict[str, list[ast.stmt]] = {}
        self.tainted: set[str] = set(params)


def _is_source_expr(node: ast.AST) -> bool:
    """Values that are untrusted by origin: input(), request.*, sys.argv, environ."""
    for sub in ast.walk(node):
        if isinstance(sub, ast.Call):
            qualified = _qualified_name(sub.func)
            if qualified in _SOURCE_CALLS or qualified.endswith(".getenv"):
                return True
            if ".environ" in qualified or qualified.startswith("request."):
                return True
        elif isinstance(sub, ast.Attribute):
            qualified = _qualified_name(sub)
            if qualified in {"sys.argv", "request.args", "request.form", "request.values", "request.data", "request.json", "request.query_params"}:
                return True
            if "environ" in qualified.split("."):
                return True
    return False


def _collect_scope(body: list[ast.stmt], params: set[str]) -> _Scope:
    scope = _Scope(params)
    for stmt in body:
        for node in ast.walk(stmt):
            targets: list[str] = []
            value: ast.expr | None = None
            if isinstance(node, ast.Assign):
                targets = [t.id for t in node.targets if isinstance(t, ast.Name)]
                value = node.value
            elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and node.value is not None or isinstance(node, ast.AugAssign) and isinstance(node.target, ast.Name):
                targets = [node.target.id]
                value = node.value
            if targets and value is not None:
                for name in targets:
                    scope.assignments.setdefault(name, []).append(node)
    # Fixpoint taint propagation through assignments (bounded iterations).
    for _ in range(10):
        changed = False
        for name, stmts in scope.assignments.items():
            if name in scope.tainted:
                continue
            for stmt in stmts:
                value = getattr(stmt, "value", None)
                if value is None:
                    continue
                if _is_source_expr(value) or _contains_unsanitized_taint(value, scope.tainted):
                    scope.tainted.add(name)
                    changed = True
                    break
        if not changed:
            break
    return scope


def _sink_match(cwe: str, qualified: str) -> bool:
    tail = qualified.rsplit(".", 1)[-1]
    if cwe == "CWE-89":
        return qualified.endswith(("execute", "executemany", "executescript", "raw")) or tail in {"executeQuery", "executeUpdate"}
    if cwe == "CWE-78":
        return qualified.startswith("subprocess.") or qualified in {"os.system", "exec", "execFile", "spawn", "popen"}
    if cwe == "CWE-95":
        return qualified in {"eval", "exec", "Function"} or tail == "eval"
    if cwe == "CWE-502":
        return qualified in {"yaml.load", "pickle.load", "pickle.loads", "yaml.unsafe_load"}
    return False


def _verify_python(code: str, cwe: str, line: int) -> dict[str, Any] | None:
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return {"status": "unknown", "confidence": 0.3, "method": "python-ast-taint-lite",
                "explanation": "Python source does not parse, so no dataflow verification was possible."}

    # Map every Call node to its enclosing scope (module scope = no params).
    module_scope = _collect_scope(tree.body, set())
    scopes_by_node: dict[int, _Scope] = {}

    def index_calls(node: ast.AST, scope: _Scope) -> None:
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                args = child.args
                params = {a.arg for a in (*args.posonlyargs, *args.args, *args.kwonlyargs)}
                if args.vararg:
                    params.add(args.vararg.arg)
                if args.kwarg:
                    params.add(args.kwarg.arg)
                child_scope = _collect_scope(child.body, params)
                index_calls(child, child_scope)
            elif isinstance(child, ast.Call):
                scopes_by_node[id(child)] = scope
                index_calls(child, scope)
            else:
                index_calls(child, scope)

    index_calls(tree, module_scope)

    sink_calls = [
        node for node in ast.walk(tree)
        if isinstance(node, ast.Call) and node.lineno == line and _sink_match(cwe, _qualified_name(node.func))
    ]
    # CWE-79 is a JS/DOM rule; no Python sink exists for it.
    if cwe == "CWE-79":
        return {"status": "unknown", "confidence": 0.3, "method": "python-ast-taint-lite",
                "explanation": "CWE-79 verification applies to JavaScript DOM sinks, not Python."}
    if not sink_calls:
        return {"status": "unknown", "confidence": 0.3, "method": "python-ast-taint-lite",
                "explanation": "AST verifier did not locate a matching sink call on the finding line."}

    call = sink_calls[0]
    scope = scopes_by_node.get(id(call), module_scope)
    args_to_check = list(call.args) + [kw.value for kw in call.keywords if kw.arg not in {"shell"}]
    if not args_to_check:
        return {"status": "unknown", "confidence": 0.3, "method": "python-ast-taint-lite",
                "explanation": "Sink call has no positional argument to inspect."}

    unsanitized: set[str] = set()
    sanitized: set[str] = set()
    has_literal_only = True
    for arg in args_to_check:
        unsanitized |= _contains_unsanitized_taint(arg, scope.tainted)
        sanitized |= _mentions_sanitized_taint(arg, scope.tainted)
        if not isinstance(arg, ast.Constant):
            has_literal_only = False

    sinks_name = _qualified_name(call.func)
    if unsanitized:
        chain = sorted(unsanitized)
        return {
            "status": "confirmed", "confidence": 0.85, "method": "python-ast-taint-lite",
            "evidence_chain": chain,
            "explanation": (
                f"Untrusted value(s) {', '.join(chain)} reach {sinks_name}() "
                "without a recognised sanitiser (intra-file AST taint)."),
        }
    if sanitized:
        chain = sorted(sanitized)
        return {
            "status": "sanitized", "confidence": 0.75, "method": "python-ast-taint-lite",
            "evidence_chain": chain,
            "explanation": (
                f"Tainted value(s) {', '.join(chain)} reach {sinks_name}() only inside "
                "recognised sanitiser calls."),
        }
    if has_literal_only:
        return {
            "status": "unconfirmed", "confidence": 0.75, "method": "python-ast-taint-lite",
            "evidence_chain": [],
            "explanation": f"Sink argument to {sinks_name}() is a literal; no untrusted flow found in this file.",
        }
    return {
        "status": "unknown", "confidence": 0.4, "method": "python-ast-taint-lite",
        "evidence_chain": [],
        "explanation": (
            f"Sink argument to {sinks_name}() could not be traced to a parameter or known "
            "source within this file (single-file analysis)."),
    }


# --- JavaScript line-oriented approximation ---------------------------------

_JS_SANITIZER_RE = re.compile(r"(?:encodeURIComponent|escapeHtml|sanitize\w*|DOMPurify\.sanitize|Number|parseInt|parseFloat)\s*\(")
_JS_PARAM_RES = (
    re.compile(r"function\s+\w*\s*\(([^)]*)\)"),
    re.compile(r"\(([^)]*)\)\s*=>"),
    re.compile(r"\b([A-Za-z_$][\w$]*)\s*=>"),
)
_JS_ASSIGN_RE = re.compile(r"(?:const|let|var)?\s*([A-Za-z_$][\w$]*)\s*=(?!=)\s*(.+?);?\s*$")


def _js_identifiers(text: str) -> set[str]:
    # Template interpolations plus bare identifiers, excluding keywords/calls.
    idents = set(re.findall(r"\$\{\s*([A-Za-z_$][\w$]*)", text))
    if not idents:
        idents = set(re.findall(r"\b([A-Za-z_$][\w$]*)\b(?!\s*\()", text))
    keywords = {"return", "true", "false", "null", "undefined", "typeof", "new", "const", "let", "var"}
    return idents - keywords


def _js_sink_expression(cwe: str, line_text: str) -> str | None:
    if cwe == "CWE-95":
        match = re.search(r"\beval\s*\((.*)\)", line_text) or re.search(r"new\s+Function\s*\((.*)\)", line_text)
        return match.group(1) if match else None
    if cwe == "CWE-79":
        match = re.search(r"\.innerHTML\s*=\s*(.+);?\s*$", line_text) or re.search(r"document\.write\s*\((.*)\)", line_text)
        return match.group(1) if match else None
    if cwe == "CWE-89":
        match = re.search(r"\b(?:query|execute)\s*\((.*)\)", line_text)
        return match.group(1) if match else None
    if cwe == "CWE-78":
        match = re.search(r"\bexec\s*\((.*)\)", line_text)
        return match.group(1) if match else None
    return None


def _verify_javascript(code: str, cwe: str, line: int) -> dict[str, Any]:
    lines = code.splitlines()
    if line < 1 or line > len(lines):
        return {"status": "unknown", "confidence": 0.3, "method": "js-line-taint-lite",
                "explanation": "Finding line is outside the submitted source."}
    params: set[str] = set()
    for pattern in _JS_PARAM_RES:
        for match in pattern.finditer(code):
            params |= {p.strip().split("=")[0].strip() for p in match.group(1).split(",") if p.strip()}
    params.discard("")

    assignments: dict[str, list[str]] = {}
    for raw in lines:
        match = _JS_ASSIGN_RE.match(raw.strip())
        if match and "==" not in raw:
            assignments.setdefault(match.group(1), []).append(match.group(2))
    tainted = set(params)
    for _ in range(10):
        changed = False
        for name, exprs in assignments.items():
            if name in tainted:
                continue
            if any(_js_identifiers(expr) & tainted for expr in exprs):
                tainted.add(name)
                changed = True
        if not changed:
            break

    sink_text = _js_sink_expression(cwe, lines[line - 1])
    if sink_text is None:
        return {"status": "unknown", "confidence": 0.3, "method": "js-line-taint-lite",
                "explanation": "Line-oriented verifier did not locate a recognisable sink expression on the finding line."}
    idents = _js_identifiers(sink_text)
    is_sanitized_occurrence = bool(_JS_SANITIZER_RE.search(sink_text))
    unsanitized = idents & tainted
    if unsanitized and not is_sanitized_occurrence:
        return {"status": "confirmed", "confidence": 0.6, "method": "js-line-taint-lite",
                "evidence_chain": sorted(unsanitized),
                "explanation": (
                    f"Untrusted value(s) {', '.join(sorted(unsanitized))} reach the sink on this line "
                    "without a recognised sanitiser (line-oriented approximation; lower confidence).")}
    if unsanitized and is_sanitized_occurrence:
        return {"status": "sanitized", "confidence": 0.55, "method": "js-line-taint-lite",
                "evidence_chain": sorted(unsanitized),
                "explanation": "A sanitiser call appears in the sink expression; treated as sanitised (line-oriented approximation)."}
    if not idents:
        return {"status": "unconfirmed", "confidence": 0.6, "method": "js-line-taint-lite",
                "evidence_chain": [],
                "explanation": "Sink expression contains no variable flow; no untrusted value found on this line."}
    return {"status": "unknown", "confidence": 0.35, "method": "js-line-taint-lite",
            "evidence_chain": [],
            "explanation": "Sink variables could not be traced to a function parameter within this file."}


def evidence_strength(verdict: dict[str, Any] | None) -> str:
    """Categorical strength of a verdict's evidence (see module docstring).

    Ordinal presentation label only — never a probability. ``unknown``
    (and missing verdicts) carry no evidence either way.
    """
    if not verdict:
        return "none"
    status = str(verdict.get("status") or "")
    method = str(verdict.get("method") or "")
    if status == "confirmed":
        if method in {"python-ast-taint-lite", "crossfile-taint"}:
            return "strong"
        if method == "js-line-taint-lite":
            return "weak"
        return "moderate"
    if status in {"sanitized", "unconfirmed"}:
        # A negative verdict is only as good as sanitiser/source
        # recognition; the JS approximation recognises less, so weaker.
        return "weak" if method == "js-line-taint-lite" else "moderate"
    return "none"


def stamp_evidence_strength(verdict: dict[str, Any]) -> dict[str, Any]:
    """Copy of ``verdict`` with ``evidence_strength`` filled in."""
    return {**verdict, "evidence_strength": evidence_strength(verdict)}


def _verify_finding_unstamped(code: str, language: str, finding: dict[str, Any]) -> dict[str, Any] | None:
    """Return a verification verdict for one finding, or ``None`` if the
    finding's type has no verifier. Never raises."""
    cwe = str(finding.get("type") or finding.get("rule_id") or "").upper()
    if cwe not in VERIFIABLE_TYPES:
        return None
    line = finding.get("line") or 0
    try:
        line_no = int(line)
    except (TypeError, ValueError):
        line_no = 0
    try:
        if language.lower() == "python":
            return _verify_python(code, cwe, line_no)
        if language.lower() in {"javascript", "js", "typescript", "ts", "jsx", "tsx"}:
            return _verify_javascript(code, cwe, line_no)
    except Exception:
        logger.debug("verification failed for %s@%s", cwe, line_no, exc_info=True)
        return {"status": "unknown", "confidence": 0.3, "method": "verifier-error",
                "explanation": "Verifier failed to analyse this finding; the original finding is unchanged."}
    return {"status": "unknown", "confidence": 0.3, "method": "unsupported-language",
            "explanation": f"Dataflow verification is not implemented for language '{language}'."}


def verify_finding(code: str, language: str, finding: dict[str, Any]) -> dict[str, Any] | None:
    """Verification verdict with ``evidence_strength`` stamped (see
    :func:`evidence_strength`). ``None`` when no verifier applies."""
    verdict = _verify_finding_unstamped(code, language, finding)
    return None if verdict is None else stamp_evidence_strength(verdict)


def verify_findings(code: str, language: str, findings: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Enrich copies of ``findings`` with a ``verification`` field where a
    verifier exists. Input findings are not mutated."""
    enriched: list[dict[str, Any]] = []
    for finding in findings:
        verdict = verify_finding(code, language, finding)
        if verdict is None:
            enriched.append(finding)
        else:
            enriched.append({**finding, "verification": verdict})
    return enriched
