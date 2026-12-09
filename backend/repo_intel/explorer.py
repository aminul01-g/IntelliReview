"""Codebase knowledge exploration over a repository snapshot.

Lexical retrieval v1 — deliberately *not* embeddings: symbols are extracted
with the language parser (Python AST) or conservative patterns (JS/TS),
queries are tokenised (camelCase/snake_case/kebab split), and results are
ranked by transparent token-overlap scores that are returned with every hit.
The same scores mean the same thing on every run, and the ranking factors
are visible in the response so a developer can see *why* something matched.

Also provides the per-file outline (top symbols) and import-graph neighbours
used for repository onboarding.
"""

from __future__ import annotations

import ast
import re
from collections import Counter
from dataclasses import dataclass
from typing import Any

from .graph import SourceFile, build_graph, normalize_repo_path
from .service import _validate as validate_snapshot_files

MAX_RESULTS = 100

_JS_FUNCTION_RE = re.compile(r"\bfunction\s+([A-Za-z_$][\w$]*)\s*\(([^)]*)\)")
_JS_CLASS_RE = re.compile(r"\bclass\s+([A-Za-z_$][\w$]*)")
_JS_ARROW_RE = re.compile(r"(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=\s*(?:async\s+)?\(([^)]*)\)\s*=>")
_JS_FUNCTION_EXPR_RE = re.compile(r"(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=\s*(?:async\s+)?function\s*\(([^)]*)\)")


@dataclass
class Symbol:
    path: str
    name: str
    kind: str  # function | method | class
    line: int
    signature: str = ""
    docstring: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "path": self.path, "name": self.name, "kind": self.kind,
            "line": self.line, "signature": self.signature, "docstring": self.docstring,
        }


def tokenize(text: str) -> list[str]:
    """Split identifiers/paths/text into lowercase search tokens."""
    spaced = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", text or "")
    spaced = spaced.replace("_", " ").replace("-", " ").replace("/", " ").replace(".", " ")
    return [token for token in re.findall(r"[a-z0-9]+", spaced.lower()) if len(token) > 1]


def _python_signature(node: ast.FunctionDef | ast.AsyncFunctionDef) -> str:
    args = [a.arg for a in (*node.args.posonlyargs, *node.args.args)]
    if node.args.vararg:
        args.append("*" + node.args.vararg.arg)
    args.extend(a.arg for a in node.args.kwonlyargs)
    if node.args.kwarg:
        args.append("**" + node.args.kwarg.arg)
    prefix = "async " if isinstance(node, ast.AsyncFunctionDef) else ""
    return f"{prefix}def {node.name}({', '.join(args)})"


def extract_python_symbols(source: SourceFile) -> list[Symbol]:
    try:
        tree = ast.parse(source.content)
    except SyntaxError:
        return []
    symbols: list[Symbol] = []

    def visit(node: ast.AST, inside_class: bool) -> None:
        for child in ast.iter_child_nodes(node):
            if isinstance(child, ast.ClassDef):
                doc = ast.get_docstring(child)
                symbols.append(Symbol(source.path, child.name, "class", child.lineno,
                                      f"class {child.name}", doc.splitlines()[0] if doc else None))
                visit(child, True)
            elif isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                doc = ast.get_docstring(child)
                kind = "method" if inside_class else "function"
                symbols.append(Symbol(source.path, child.name, kind, child.lineno,
                                      _python_signature(child), doc.splitlines()[0] if doc else None))
            else:
                visit(child, inside_class)

    visit(tree, False)
    return symbols


def extract_js_symbols(source: SourceFile) -> list[Symbol]:
    symbols: list[Symbol] = []
    seen: set[tuple[str, int]] = set()
    for pattern, kind in ((_JS_FUNCTION_RE, "function"), (_JS_ARROW_RE, "function"),
                          (_JS_FUNCTION_EXPR_RE, "function"), (_JS_CLASS_RE, "class")):
        for match in pattern.finditer(source.content):
            line = source.content[:match.start()].count("\n") + 1
            key = (match.group(1), line)
            if key in seen:
                continue
            seen.add(key)
            args = match.group(2).strip() if match.lastindex and match.lastindex >= 2 else ""
            signature = f"{kind} {match.group(1)}({args})" if kind == "function" else f"class {match.group(1)}"
            symbols.append(Symbol(source.path, match.group(1), kind, line, signature))
    return sorted(symbols, key=lambda s: (s.line, s.name))


def extract_symbols(source: SourceFile) -> list[Symbol]:
    if source.language == "python":
        return extract_python_symbols(source)
    if source.language in {"javascript", "typescript"}:
        return extract_js_symbols(source)
    return []


def _score_symbol(symbol: Symbol, query_tokens: set[str], path_tokens: set[str]) -> tuple[int, list[str]]:
    score = 0
    matched: list[str] = []
    name_tokens = set(tokenize(symbol.name))
    if symbol.name.lower() in query_tokens:
        score += 10
        matched.append(f"exact symbol name '{symbol.name}'")
    overlap = query_tokens & name_tokens
    if overlap:
        score += 6 * len(overlap)
        matched.append(f"symbol name token(s): {', '.join(sorted(overlap))}")
    if symbol.docstring:
        doc_overlap = query_tokens & set(tokenize(symbol.docstring))
        if doc_overlap:
            score += 2 * min(len(doc_overlap), 3)
            matched.append(f"docstring token(s): {', '.join(sorted(doc_overlap))}")
    path_overlap = query_tokens & path_tokens
    if path_overlap:
        score += len(path_overlap)
        matched.append(f"path token(s): {', '.join(sorted(path_overlap))}")
    return score, matched


def explore_repository(
    files: list[SourceFile],
    query: str | None = None,
    path: str | None = None,
    limit: int = 20,
) -> dict[str, Any]:
    """Search symbols/files and/or describe one file's neighbourhood."""
    validate_snapshot_files(files)
    limit = max(1, min(limit, MAX_RESULTS))
    normalized_files = [SourceFile(path=normalize_repo_path(f.path), content=f.content) for f in files]

    symbols_by_path = {source.path: extract_symbols(source) for source in normalized_files}
    all_symbols = [symbol for symbols in symbols_by_path.values() for symbol in symbols]

    result: dict[str, Any] = {
        "summary": {
            "files": len(normalized_files),
            "symbols": len(all_symbols),
            "languages": Counter(source.language for source in normalized_files),
        },
        "outline": [
            {
                "path": source.path,
                "language": source.language,
                "lines": source.lines,
                "symbols": [s.to_dict() for s in symbols_by_path[source.path]],
            }
            for source in sorted(normalized_files, key=lambda s: s.path)
        ],
    }
    result["summary"]["languages"] = dict(result["summary"]["languages"])

    if query:
        query_tokens = set(tokenize(query))
        scored_symbols: list[tuple[int, Symbol, list[str]]] = []
        for symbol in all_symbols:
            score, factors = _score_symbol(symbol, query_tokens, set(tokenize(symbol.path)))
            if score > 0:
                scored_symbols.append((score, symbol, factors))
        scored_symbols.sort(key=lambda item: (-item[0], item[1].path, item[1].line, item[1].name))
        result["symbolResults"] = [
            {**symbol.to_dict(), "score": score, "matchedOn": factors}
            for score, symbol, factors in scored_symbols[:limit]
        ]

        scored_files: list[tuple[int, SourceFile, list[str]]] = []
        for source in normalized_files:
            path_tokens = set(tokenize(source.path))
            score = 0
            factors: list[str] = []
            overlap = query_tokens & path_tokens
            if overlap:
                score += 5 * len(overlap)
                factors.append(f"path token(s): {', '.join(sorted(overlap))}")
            content_tokens = Counter(tokenize(source.content))
            hits = {token: content_tokens[token] for token in query_tokens if content_tokens.get(token)}
            if hits:
                content_score = sum(min(count, 5) for count in hits.values())
                score += content_score
                factors.append(f"content token(s): {', '.join(sorted(hits))}")
            if score > 0:
                scored_files.append((score, source, factors))
        scored_files.sort(key=lambda item: (-item[0], item[1].path))
        result["fileResults"] = [
            {"path": source.path, "language": source.language, "score": score, "matchedOn": factors}
            for score, source, factors in scored_files[:limit]
        ]
        result["queryTokens"] = sorted(query_tokens)

    if path is not None:
        normalized_path = normalize_repo_path(path)
        graph = build_graph(normalized_files)
        if normalized_path not in graph.nodes:
            raise ValueError(f"path not in snapshot: {normalized_path}")
        result["neighbors"] = {
            "path": normalized_path,
            "imports": sorted(graph.imports_of(normalized_path)),
            "importedBy": sorted(graph.importers_of(normalized_path)),
            "fanIn": graph.fan_in(normalized_path),
            "fanOut": graph.fan_out(normalized_path),
            "instability": round(graph.instability(normalized_path), 4),
        }
    return result
