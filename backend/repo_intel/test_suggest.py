"""Skeleton test suggestions from parsed symbols.

Generates *starting points*, not passing tests: arrange/act/assert-shaped
stubs with explicit TODOs where a human must supply realistic inputs and
expected outcomes. Nothing generated here is ever applied to a codebase by
IntelliReview — the developer copies/downloads, reviews, and owns the result.
"""

from __future__ import annotations

import ast
import re
from typing import Any

from .explorer import extract_js_symbols
from .graph import SourceFile, normalize_repo_path
from .service import _validate as validate_snapshot_files

_MOCK_HINTS = ("conn", "cursor", "db", "session", "client", "request", "response", "adapter")


def _placeholder_for(param: str) -> str:
    lowered = param.lower()
    if lowered in _MOCK_HINTS or lowered.endswith(("_conn", "_db", "_session", "_client")):
        return "Mock()"
    if lowered.startswith(("is_", "has_", "should_")):
        return "True"
    if lowered in {"age", "count", "limit", "size", "timeout"} or lowered.endswith("_id") or lowered == "id":
        return "1"
    if lowered in {"items", "values", "records", "rows"} or lowered.endswith("s") and lowered[:-1] in {"item", "value"}:
        return "[]  # TODO: realistic elements"
    if lowered in {"name", "title", "path", "url", "text", "query"}:
        return '"example"  # TODO: realistic value'
    return 'None  # TODO: supply a realistic input'


def _python_function_test(func: ast.FunctionDef | ast.AsyncFunctionDef, indent: str = "") -> str:
    params = [a.arg for a in (*func.args.posonlyargs, *func.args.args)]
    params = [p for p in params if p not in {"self", "cls"}]
    call_args = ", ".join(f"{p}={_placeholder_for(p)}" for p in params)
    is_async = isinstance(func, ast.AsyncFunctionDef)
    name = func.name
    lines = []
    if is_async:
        lines.append(f"{indent}import pytest  # TODO: needs pytest-asyncio for async tests")
        lines.append(f"{indent}@pytest.mark.asyncio")
        lines.append(f"{indent}async def test_{name}_behaves_as_expected():")
        lines.append(f"{indent}    # TODO: arrange inputs")
        lines.append(f"{indent}    result = await {name}({call_args})")
    else:
        lines.append(f"{indent}def test_{name}_behaves_as_expected():")
        lines.append(f"{indent}    # TODO: arrange inputs")
        lines.append(f"{indent}    result = {name}({call_args})")
    lines.append(f"{indent}    # TODO: assert the expected outcome for this case")
    lines.append(f"{indent}    assert result is not None")
    return "\n".join(lines)


def _python_suggestions(source: SourceFile) -> list[dict[str, Any]]:
    try:
        tree = ast.parse(source.content)
    except SyntaxError as exc:
        raise ValueError(f"cannot parse Python file {source.path}: {exc.msg}") from exc
    suggestions: list[dict[str, Any]] = []
    needs_mock = False
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and not node.name.startswith("_"):
            code = _python_function_test(node)
            needs_mock = needs_mock or "Mock()" in code
            suggestions.append({
                "symbol": node.name, "kind": "function", "line": node.lineno,
                "code": code,
                "rationale": "Top-level public function; skeleton covers arrange/act/assert shape only.",
            })
        elif isinstance(node, ast.ClassDef) and not node.name.startswith("_"):
            for child in node.body:
                if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)) and not child.name.startswith("_"):
                    code = _python_function_test(child)
                    needs_mock = needs_mock or "Mock()" in code
                    suggestions.append({
                        "symbol": f"{node.name}.{child.name}", "kind": "method", "line": child.lineno,
                        "code": code,
                        "rationale": (
                            f"Method of {node.name}: instantiate the class first "
                            "(constructor arguments are TODO review work)."),
                    })
    if needs_mock:
        header = "from unittest.mock import Mock\n\n\n"
        return [{**s, "code": header + s["code"]} if i == 0 else s for i, s in enumerate(suggestions)]
    return suggestions


_JS_SUGGESTION_NOTES = (
    "Jest-style skeleton (describe/it). Replace TODO comments with real inputs "
    "and assertions before use; nothing here is executed by IntelliReview."
)


def _js_suggestions(source: SourceFile) -> list[dict[str, Any]]:
    suggestions: list[dict[str, Any]] = []
    for symbol in extract_js_symbols(source):
        if symbol.kind != "function" or symbol.name.startswith("_"):
            continue
        code = (
            f'describe("{symbol.name}", () => {{\n'
            f'  it("behaves as expected for representative input", () => {{\n'
            f"    // TODO: arrange inputs for {symbol.signature}\n"
            f"    const result = {symbol.name}(/* TODO: arguments */);\n"
            f"    // TODO: expect(result).toBe(...)\n"
            f"  }});\n"
            f"}});"
        )
        suggestions.append({
            "symbol": symbol.name, "kind": "function", "line": symbol.line,
            "code": code,
            "rationale": "Function declaration/arrow found by pattern extraction; Jest skeleton only.",
        })
    return suggestions


def suggest_tests(files: list[SourceFile], path: str) -> dict[str, Any]:
    """Generate skeleton test suggestions for one file in the snapshot."""
    validate_snapshot_files(files)
    normalized_path = normalize_repo_path(path)
    by_path = {normalize_repo_path(f.path): f for f in files}
    source = by_path.get(normalized_path)
    if source is None:
        raise ValueError(f"path not in snapshot: {normalized_path}")
    source = SourceFile(path=normalized_path, content=source.content)

    notes: list[str] = [
        "Generated skeletons require developer review: supply realistic inputs and assertions.",
        "IntelliReview never writes these files into your project; copy/download is manual.",
    ]
    if source.language == "python":
        suggestions = _python_suggestions(source)
        generated = "\n\n\n".join(s["code"] for s in suggestions)
        suggested_filename = _test_filename_python(normalized_path)
    elif source.language in {"javascript", "typescript"}:
        suggestions = _js_suggestions(source)
        generated = "\n\n".join(s["code"] for s in suggestions)
        notes.append(_JS_SUGGESTION_NOTES)
        suffix_match = re.search(r"\.(tsx?|jsx?|mjs|cjs)$", normalized_path)
        suggested_filename = (
            f"{normalized_path[:suffix_match.start()]}.test.{suffix_match.group(1)}"
            if suffix_match else f"{normalized_path}.test.js"
        )
    else:
        raise ValueError(
            f"test suggestions support Python and JS/TS files, not '{normalized_path}'")

    return {
        "path": normalized_path,
        "language": source.language,
        "suggestedFilename": suggested_filename,
        "suggestions": suggestions,
        "generatedCode": generated,
        "notes": notes,
    }


def _test_filename_python(path: str) -> str:
    directory, _, name = path.rpartition("/")
    if name.startswith("test_"):
        suggested = name
    elif name == "__init__.py":
        suggested = "test_package_init.py"
    else:
        suggested = f"test_{name}"
    return f"{directory}/{suggested}" if directory else suggested
