"""Attack-surface map over a snapshot (C2-04): where untrusted input enters.

Per file, deterministic markers only: HTTP route registrations (Python AST
decorators / JS `app.<verb>(` patterns), input sources (parameters are not
sources here — actual entry reads: `input()`, `request.*`, `sys.argv`,
environ access, `req.body|query|params`, `process.argv`), and the CWE sink
types the existing security scanner already fires on in that file. Every
marker carries its line so the map is auditable against the source.

This is a *marker* inventory, not reachability: a route marker proves a
handler is registered, not that it is reachable/exploitable. Framework
variance (decorator aliases, router objects) means the set is conservative
and labelled heuristic in the response.
"""

from __future__ import annotations

import ast
import re
from typing import Any

from backend.analyzer.detectors.scanners import SecurityScanner

from .graph import SourceFile, build_graph
from .service import _validate as validate_snapshot_files

_ROUTE_ATTRS = {"get", "post", "put", "patch", "delete", "head", "options", "route", "websocket", "api_route"}
_JS_ROUTE_RE = re.compile(r"\b(?:app|router|server)\.(get|post|put|patch|delete|websocket)\s*\(([^)]*)\)")
_JS_SOURCE_RE = re.compile(r"\b(req\.(?:body|query|params|headers|cookies)|process\.argv|request\.(?:body|query|params))\b")


def _python_markers(content: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]], str | None]:
    try:
        tree = ast.parse(content)
    except SyntaxError as exc:
        return [], [], f"{exc.msg} (line {exc.lineno})"
    routes: list[dict[str, Any]] = []
    sources: list[dict[str, Any]] = []

    def decorator_route_name(decorator: ast.expr) -> str | None:
        target = decorator.func if isinstance(decorator, ast.Call) else decorator
        if isinstance(target, ast.Attribute) and target.attr in _ROUTE_ATTRS:
            return target.attr
        if isinstance(target, ast.Name) and target.id in _ROUTE_ATTRS:
            return target.id
        return None

    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for decorator in node.decorator_list:
                verb = decorator_route_name(decorator)
                if verb:
                    routes.append({"line": node.lineno, "verb": verb, "handler": node.name})
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "input":
            sources.append({"line": node.lineno, "kind": "input()"})
        if isinstance(node, ast.Attribute):
            chain: list[str] = []
            cursor: ast.expr = node
            while isinstance(cursor, ast.Attribute):
                chain.append(cursor.attr)
                cursor = cursor.value
            if isinstance(cursor, ast.Name):
                chain.append(cursor.id)
            dotted = ".".join(reversed(chain))
            if dotted == "sys.argv" or dotted.startswith("request.") or "environ" in chain:
                sources.append({"line": node.lineno, "kind": dotted})
    return routes, sources, None


def _js_markers(content: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    routes: list[dict[str, Any]] = []
    sources: list[dict[str, Any]] = []
    for index, line in enumerate(content.splitlines(), start=1):
        for match in _JS_ROUTE_RE.finditer(line):
            routes.append({"line": index, "verb": match.group(1), "handler": match.group(2).strip()[:80]})
        for match in _JS_SOURCE_RE.finditer(line):
            sources.append({"line": index, "kind": match.group(1)})
    return routes, sources


def analyze_attack_surface(files: list[SourceFile]) -> dict[str, Any]:
    """Marker inventory of entry points, input sources, and sink CWEs."""
    validate_snapshot_files(files)
    build_graph(files)  # validate paths/sizes through the graph builder too
    scanner = SecurityScanner()
    per_file: list[dict[str, Any]] = []
    total_routes = 0
    total_sources = 0
    for source in sorted(files, key=lambda f: f.path):
        path = source.path
        if source.language == "python":
            routes, sources, parse_error = _python_markers(source.content)
        elif source.language in ("javascript", "typescript"):
            routes, sources = _js_markers(source.content)
            parse_error = None
        else:
            routes, sources, parse_error = [], [], None
        sink_types: dict[str, int] = {}
        if source.language in ("python", "javascript", "typescript"):
            for finding in scanner.scan(source.content, path, source.language):
                cwe = str(finding.get("type") or "")
                if cwe.startswith("CWE-"):
                    sink_types[cwe] = sink_types.get(cwe, 0) + 1
        total_routes += len(routes)
        total_sources += len(sources)
        per_file.append({
            "path": path,
            "language": source.language,
            "routes": routes,
            "inputSources": sources,
            "sinkTypes": sink_types,
            "parseError": parse_error,
        })
    return {
        "summary": {
            "files": len(per_file),
            "routeHandlers": total_routes,
            "inputSources": total_sources,
            "filesWithRoutes": sum(1 for f in per_file if f["routes"]),
            "filesWithSources": sum(1 for f in per_file if f["inputSources"]),
        },
        "files": per_file,
        "notes": (
            "Heuristic markers (route decorators/calls, entry input reads, "
            "scanner sink types). Presence proves registration/read, not "
            "reachability or exploitability."
        ),
    }
