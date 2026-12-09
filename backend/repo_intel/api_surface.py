"""Public API-surface change detection between two versions of a module (C2-03).

Compares public Python symbols (top-level functions/classes and public
methods) by AST signature and classifies each difference as breaking or
non-breaking with reasons, e.g. a removed symbol, a removed/renamed/
reordered parameter, a newly required parameter, or a lost default.
Callers are the snapshot files that import the module (existing import
graph), so a breaking change arrives with its blast radius attached.

Scope is deliberately Python-only (``supportedLanguages`` says so in every
response): JS/TS signature semantics via regex would be guesswork. Dynamic
dispatch, `*args` forwarding, and monkey-patching are invisible to this
static comparison — stated in the response notes, never hidden.
"""

from __future__ import annotations

import ast
from dataclasses import dataclass
from typing import Any

from .graph import SourceFile, build_graph, normalize_repo_path


@dataclass(frozen=True)
class _Param:
    name: str
    kind: str  # posonly | posorkw | kwonly | vararg | kwarg
    has_default: bool


@dataclass
class _Symbol:
    qualified: str  # "func" or "Class.method"
    kind: str  # function | method | class
    params: tuple[_Param, ...] = ()


def _params_of(node: ast.FunctionDef | ast.AsyncFunctionDef, skip_first: bool) -> tuple[_Param, ...]:
    args = node.args
    positional = list(args.posonlyargs) + list(args.args)
    defaults: dict[str, bool] = {}
    defaulted = positional[len(positional) - len(args.defaults):] if args.defaults else []
    for arg in defaulted:
        defaults[arg.arg] = True
    params: list[_Param] = []
    for index, arg in enumerate(positional):
        if skip_first and index == 0 and arg.arg in {"self", "cls"}:
            continue
        kind = "posonly" if index < len(args.posonlyargs) else "posorkw"
        params.append(_Param(arg.arg, kind, defaults.get(arg.arg, False)))
    if args.vararg:
        params.append(_Param(args.vararg.arg, "vararg", True))
    for arg, default in zip(args.kwonlyargs, args.kw_defaults, strict=True):
        params.append(_Param(arg.arg, "kwonly", default is not None))
    if args.kwarg:
        params.append(_Param(args.kwarg.arg, "kwarg", True))
    return tuple(params)


def _public_symbols(content: str) -> tuple[dict[str, _Symbol], str | None]:
    """(symbols by qualified name, parse error). ``_``-names are private."""
    try:
        tree = ast.parse(content)
    except SyntaxError as exc:
        return {}, f"{exc.msg} (line {exc.lineno})"
    symbols: dict[str, _Symbol] = {}
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and not node.name.startswith("_"):
            symbols[node.name] = _Symbol(node.name, "function", _params_of(node, skip_first=False))
        elif isinstance(node, ast.ClassDef) and not node.name.startswith("_"):
            symbols[node.name] = _Symbol(node.name, "class")
            for child in node.body:
                if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)) and not child.name.startswith("_"):
                    qualified = f"{node.name}.{child.name}"
                    symbols[qualified] = _Symbol(qualified, "method", _params_of(child, skip_first=True))
    return symbols, None


def _classify(before: _Symbol, after: _Symbol) -> tuple[bool, list[str]]:
    """(breaking, reasons) for a symbol present in both versions."""
    reasons: list[str] = []
    breaking = False
    if before.kind != after.kind:
        return True, [f"kind changed ({before.kind} -> {after.kind})"]
    if before.kind == "class":
        return False, []
    b_params = list(before.params)
    a_params = list(after.params)
    b_by_name = {p.name: p for p in b_params}
    a_names = [p.name for p in a_params]
    for param in b_params:
        if param.name not in a_names:
            reasons.append(f"parameter '{param.name}' removed")
            breaking = True
    # Same position, different name (both positional-or-keyword): keyword
    # callers break even though positional callers survive.
    for b_param, a_param in zip(b_params, a_params, strict=False):
        if (
            b_param.name != a_param.name
            and b_param.kind == a_param.kind == "posorkw"
            and "parameter renamed" not in " ".join(reasons)
        ):
            reasons.append(
                f"parameter '{b_param.name}' renamed to '{a_param.name}' at the same position"
            )
            breaking = True
    b_pos_names = [p.name for p in b_params if p.kind in {"posonly", "posorkw"}]
    a_pos_names = [p.name for p in a_params if p.kind in {"posonly", "posorkw"}]
    if set(b_pos_names) == set(a_pos_names) and b_pos_names != a_pos_names:
        reasons.append("positional parameters reordered")
        breaking = True
    for param in a_params:
        if param.name not in b_by_name:
            if param.has_default or param.kind in {"vararg", "kwarg"}:
                reasons.append(f"optional parameter '{param.name}' added")
            else:
                reasons.append(f"required parameter '{param.name}' added")
                breaking = True
        elif b_by_name[param.name].has_default and not param.has_default:
            reasons.append(f"parameter '{param.name}' lost its default (now required)")
            breaking = True
        elif b_by_name[param.name].kind != param.kind:
            reasons.append(f"parameter '{param.name}' kind changed ({b_by_name[param.name].kind} -> {param.kind})")
            breaking = True
    return breaking, reasons


def compare_api_surface(
    path: str,
    before: str,
    after: str,
    files: list[SourceFile] | None = None,
) -> dict[str, Any]:
    """Diff the public API of one Python module between two versions."""
    normalized = normalize_repo_path(path)
    before_symbols, before_error = _public_symbols(before)
    after_symbols, after_error = _public_symbols(after)

    callers: list[str] = []
    if files:
        try:
            graph = build_graph(files)
            if normalized in graph.nodes:
                callers = sorted(graph.importers_of(normalized))
        except ValueError:
            callers = []

    changes: list[dict[str, Any]] = []
    for name in sorted(set(before_symbols) | set(after_symbols)):
        if name not in after_symbols:
            changes.append({
                "symbol": name, "kind": before_symbols[name].kind,
                "change": "removed", "breaking": True,
                "reasons": ["public symbol removed"],
                "callers": callers,
            })
        elif name not in before_symbols:
            changes.append({
                "symbol": name, "kind": after_symbols[name].kind,
                "change": "added", "breaking": False,
                "reasons": ["public symbol added"], "callers": [],
            })
        else:
            breaking, reasons = _classify(before_symbols[name], after_symbols[name])
            if reasons:
                changes.append({
                    "symbol": name, "kind": after_symbols[name].kind,
                    "change": "changed", "breaking": breaking,
                    "reasons": reasons,
                    "callers": callers if breaking else [],
                })

    return {
        "path": normalized,
        "supportedLanguages": ["python"],
        "parseErrors": {"before": before_error, "after": after_error},
        "summary": {
            "beforeSymbols": len(before_symbols),
            "afterSymbols": len(after_symbols),
            "breakingChanges": sum(1 for c in changes if c["breaking"]),
            "nonBreakingChanges": sum(1 for c in changes if not c["breaking"]),
            "callersInSnapshot": len(callers),
        },
        "changes": changes,
        "notes": (
            "Python AST signatures only. Annotations, dynamic dispatch, and "
            "*args forwarding are not modelled; a 'non-breaking' verdict "
            "means no signature break was detected, not proof of safety."
        ),
    }
