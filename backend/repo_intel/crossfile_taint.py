"""Cross-file (interprocedural) taint verification over a snapshot.

Extends the intra-file verifier (`analyzer.detectors.verification`) across
function boundaries *within the supplied snapshot*:

- A call graph is built from Python ASTs. Calls resolve through same-file
  definitions, ``from module import func`` aliases, and qualified module
  paths (``svc.func(...)`` / ``app.services.func(...)``).
- Each function gets a summary, computed to a fixpoint: which parameters
  flow (unsanitised) to the return value, and which reach which sink CWEs.
  A local source (`input()`, request data, …) reaching a sink is recorded
  param-independently (token ``-1``).
- For a finding at a sink, the verifier traces *backwards* through callers
  (does a caller's parameter reach this sink's parameter?) and *forwards*
  through callees (does a tainted argument reach a sink inside the callee?),
  producing a human-readable hop chain.

Python only: JS cross-file analysis is not implemented and callers fall back
to the intra-file verdict. Unknown callees are treated as pass-through
(conservative), recognised sanitisers prune taint. This is a summary-based
approximation — no alias analysis, no dynamic dispatch resolution beyond
name/module matching — and verdicts say so (`method="crossfile-taint"`).
"""

from __future__ import annotations

import ast
import logging
from dataclasses import dataclass, field
from typing import Any

from backend.analyzer.detectors.verification import (
    VERIFIABLE_TYPES,
    _is_sanitizer_call,
    _is_source_expr,
    _qualified_name,
    _sink_match,
    stamp_evidence_strength,
)

from .graph import SourceFile

logger = logging.getLogger(__name__)

SOURCE_TOKEN = -1
MAX_TRACE_DEPTH = 3


def _module_of(path: str) -> str:
    module = path.removesuffix(".py")
    module = module.replace("/", ".")
    module = module.removesuffix(".__init__")
    return module


@dataclass
class FunctionInfo:
    key: tuple[str, str]  # (module, qualname)
    path: str
    name: str
    qualname: str
    params: list[str]
    node: ast.FunctionDef | ast.AsyncFunctionDef

    @property
    def label(self) -> str:
        return f"{self.key[0]}.{self.qualname}" if self.key[0] else self.qualname


@dataclass
class Summary:
    return_tokens: set[int] = field(default_factory=set)
    sink_tokens: dict[str, set[int]] = field(default_factory=dict)


@dataclass
class CallSite:
    caller_key: tuple[str, str] | None  # None = module level
    callee_key: tuple[str, str]
    node: ast.Call


class _Index:
    def __init__(self, files: list[SourceFile]) -> None:
        self.files = {f.path: f for f in files}
        self.functions: dict[tuple[str, str], FunctionInfo] = {}
        self.by_short_name: dict[str, list[tuple[str, str]]] = {}
        # per-file: local alias name -> ("func", key) | ("module", module)
        self.aliases: dict[str, dict[str, tuple[str, Any]]] = {}
        self.call_sites: list[CallSite] = []
        self._build()

    # -- inventory -----------------------------------------------------------
    def _build(self) -> None:
        for path, source in sorted(self.files.items()):
            if source.language != "python":
                continue
            try:
                tree = ast.parse(source.content)
            except SyntaxError:
                continue
            module = _module_of(path)
            package_parts = path.split("/")[:-1]
            file_aliases: dict[str, tuple[str, Any]] = {}
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        top = alias.name.split(".")[0]
                        if alias.asname:
                            file_aliases[alias.asname] = ("module", alias.name)
                        else:
                            file_aliases[top] = ("module", top)
                elif isinstance(node, ast.ImportFrom):
                    if node.level:
                        trim = max(0, node.level - 1)
                        base = package_parts[: len(package_parts) - trim] if trim else list(package_parts)
                    else:
                        base = []
                    base_module = ".".join(base + (node.module.split(".") if node.module else []))
                    for alias in node.names:
                        local = alias.asname or alias.name
                        file_aliases[local] = ("func", (base_module, alias.name))
            self.aliases[path] = file_aliases

            self._collect_functions(tree, path, module, prefix="")

        for key, info in self.functions.items():
            self.by_short_name.setdefault(info.name, []).append(key)

        for key, info in self.functions.items():
            for node in ast.walk(info.node):
                if isinstance(node, ast.Call):
                    target = self.resolve(info.path, node)
                    if target is not None:
                        self.call_sites.append(CallSite(key, target, node))
        # module-level calls
        for path, source in self.files.items():
            if source.language != "python":
                continue
            try:
                tree = ast.parse(source.content)
            except SyntaxError:
                continue
            for stmt in tree.body:
                if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    continue
                for node in ast.walk(stmt):
                    if isinstance(node, ast.Call):
                        target = self.resolve(path, node)
                        if target is not None:
                            self.call_sites.append(CallSite(None, target, node))

    def _collect_functions(self, node: ast.AST, path: str, module: str, prefix: str) -> None:
        for child in ast.iter_child_nodes(node):
            if isinstance(child, ast.ClassDef):
                self._collect_functions(child, path, module, f"{prefix}{child.name}.")
            elif isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                qualname = f"{prefix}{child.name}"
                args = child.args
                params = [a.arg for a in (*args.posonlyargs, *args.args, *args.kwonlyargs)]
                if args.vararg:
                    params.append(args.vararg.arg)
                if args.kwarg:
                    params.append(args.kwarg.arg)
                # drop self/cls for method params so indexes align with call args
                if prefix and params and params[0] in {"self", "cls"}:
                    params = params[1:]
                key = (module, qualname)
                self.functions[key] = FunctionInfo(key, path, child.name, qualname, params, child)
                # nested functions inside this one are not indexed (documented)

    # -- resolution ------------------------------------------------------------
    def resolve(self, caller_path: str, call: ast.Call) -> tuple[str, str] | None:
        func = call.func
        aliases = self.aliases.get(caller_path, {})
        if isinstance(func, ast.Name):
            alias = aliases.get(func.id)
            if alias and alias[0] == "func":
                return self._existing(alias[1])
            same_file = [k for k in self.functions if self.functions[k].path == caller_path and self.functions[k].name == func.id]
            if len(same_file) == 1:
                return same_file[0]
            candidates = self.by_short_name.get(func.id, [])
            return candidates[0] if len(candidates) == 1 else None
        if isinstance(func, ast.Attribute):
            dotted = _qualified_name(func)
            parts = dotted.split(".")
            # alias module: svc.func
            if parts and parts[0] in aliases and aliases[parts[0]][0] == "module" and len(parts) == 2:
                return self._existing((aliases[parts[0]][1], parts[1]))
            # fully qualified: app.services.func — try longest module prefixes
            for cut in range(len(parts) - 1, 0, -1):
                candidate = (".".join(parts[:cut]), ".".join(parts[cut:]))
                if candidate in self.functions:
                    return candidate
            # method-ish: obj.method — fall back to unique short name
            candidates = self.by_short_name.get(func.attr, [])
            return candidates[0] if len(candidates) == 1 else None
        return None

    def _existing(self, key: tuple[str, str]) -> tuple[str, str] | None:
        return key if key in self.functions else None


def _expr_tokens(
    node: ast.AST,
    env: dict[str, set[int]],
    summaries: dict[tuple[str, str], Summary],
    index: _Index,
    caller_path: str,
) -> set[int]:
    """Param-index tokens (or SOURCE_TOKEN) flowing unsanitised out of expr."""
    if _is_sanitizer_call(node):
        return set()
    if isinstance(node, ast.Name):
        return set(env.get(node.id, set()))
    if isinstance(node, ast.Call):
        tokens: set[int] = set()
        arg_tokens = [_expr_tokens(a, env, summaries, index, caller_path) for a in node.args]
        target = index.resolve(caller_path, node)
        if target is not None and target in summaries:
            summary = summaries[target]
            for pos, toks in enumerate(arg_tokens):
                if pos in summary.return_tokens:
                    tokens |= toks
            if SOURCE_TOKEN in summary.return_tokens:
                tokens.add(SOURCE_TOKEN)
            return tokens
        # Unknown callee: conservative pass-through of argument taint.
        for toks in arg_tokens:
            tokens |= toks
        return tokens
    tokens = set()
    for child in ast.iter_child_nodes(node):
        tokens |= _expr_tokens(child, env, summaries, index, caller_path)
    return tokens


def _function_env(
    info: FunctionInfo,
    summaries: dict[tuple[str, str], Summary],
    index: _Index,
) -> dict[str, set[int]]:
    env: dict[str, set[int]] = {name: {pos} for pos, name in enumerate(info.params)}
    assignments: dict[str, list[ast.expr]] = {}
    for node in ast.walk(info.node):
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name):
                    assignments.setdefault(target.id, []).append(node.value)
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and node.value is not None or isinstance(node, ast.AugAssign) and isinstance(node.target, ast.Name):
            assignments.setdefault(node.target.id, []).append(node.value)
    for _ in range(10):
        changed = False
        for name, exprs in assignments.items():
            merged = set(env.get(name, set()))
            for expr in exprs:
                merged |= _expr_tokens(expr, env, summaries, index, info.path)
                if _is_source_expr(expr):
                    merged.add(SOURCE_TOKEN)
            if merged != env.get(name, set()):
                env[name] = merged
                changed = True
        if not changed:
            break
    return env


def _analyze_function(info: FunctionInfo, summaries: dict, index: _Index) -> Summary:
    env = _function_env(info, summaries, index)
    summary = Summary()
    for node in ast.walk(info.node):
        if isinstance(node, ast.Return) and node.value is not None:
            summary.return_tokens |= _expr_tokens(node.value, env, summaries, index, info.path)
            if _is_source_expr(node.value):
                summary.return_tokens.add(SOURCE_TOKEN)
        if isinstance(node, ast.Call):
            qualified = _qualified_name(node.func)
            for cwe in VERIFIABLE_TYPES:
                if _sink_match(cwe, qualified):
                    toks: set[int] = set()
                    for arg in node.args:
                        toks |= _expr_tokens(arg, env, summaries, index, info.path)
                    for kw in node.keywords:
                        if kw.arg != "shell":
                            toks |= _expr_tokens(kw.value, env, summaries, index, info.path)
                    if toks:
                        summary.sink_tokens[cwe] = summary.sink_tokens.get(cwe, set()) | toks
            target = index.resolve(info.path, node)
            if target is not None and target in summaries:
                callee = summaries[target]
                for cwe, param_tokens in callee.sink_tokens.items():
                    reached: set[int] = set()
                    for pos, arg in enumerate(node.args):
                        if pos in param_tokens:
                            reached |= _expr_tokens(arg, env, summaries, index, info.path)
                    if SOURCE_TOKEN in param_tokens:
                        reached.add(SOURCE_TOKEN)
                    if reached:
                        summary.sink_tokens[cwe] = summary.sink_tokens.get(cwe, set()) | reached
    return summary


def _compute_summaries(index: _Index) -> dict[tuple[str, str], Summary]:
    summaries: dict[tuple[str, str], Summary] = {key: Summary() for key in index.functions}
    for _ in range(12):
        changed = False
        for key, info in index.functions.items():
            fresh = _analyze_function(info, summaries, index)
            if fresh.return_tokens != summaries[key].return_tokens or fresh.sink_tokens != summaries[key].sink_tokens:
                summaries[key] = fresh
                changed = True
        if not changed:
            break
    return summaries


def _find_sink_call(info: FunctionInfo, cwe: str, line: int) -> ast.Call | None:
    for node in ast.walk(info.node):
        if isinstance(node, ast.Call) and node.lineno == line and _sink_match(cwe, _qualified_name(node.func)):
            return node
    return None


def _function_at_line(index: _Index, path: str, line: int) -> FunctionInfo | None:
    best: FunctionInfo | None = None
    for info in index.functions.values():
        if info.path != path:
            continue
        start = info.node.lineno
        end = getattr(info.node, "end_lineno", start) or start
        if start <= line <= end and (best is None or start > best.node.lineno):
            best = info
    return best


def verify_crossfile(
    files: list[SourceFile],
    path: str,
    cwe: str,
    line: int,
) -> dict[str, Any] | None:
    """Cross-file verdict for one sink finding. Returns ``None`` when no
    cross-file hop exists (caller should use the intra-file verdict)."""
    index = _Index(files)
    if not index.functions:
        return None
    summaries = _compute_summaries(index)
    target = _function_at_line(index, path, line)
    if target is None:
        return None
    sink_call = _find_sink_call(target, cwe, line)
    if sink_call is None:
        return None

    env = _function_env(target, summaries, index)
    sink_tokens: set[int] = set()
    for arg in sink_call.args:
        sink_tokens |= _expr_tokens(arg, env, summaries, index, path)
    param_positions = {t for t in sink_tokens if t >= 0}
    if not param_positions and SOURCE_TOKEN not in sink_tokens:
        return None

    hops: list[str] = []
    confirmed = False

    # Forward: tainted argument reaches a sink inside a callee directly.
    for node in ast.walk(sink_call):
        if isinstance(node, ast.Call) and node is not sink_call:
            callee_key = index.resolve(path, node)
            if callee_key is not None and callee_key in summaries and summaries[callee_key].sink_tokens.get(cwe):
                confirmed = True
                hops.append(
                    f"tainted argument → {index.functions[callee_key].label}() "
                    f"({index.functions[callee_key].path}) → sink {cwe}"
                )

    # Backward: callers passing their own parameters into this function.
    frontier: list[tuple[tuple[str, str], set[int]]] = [(target.key, set(param_positions))]
    visited: set[tuple[tuple[str, str], int]] = set()
    for depth in range(MAX_TRACE_DEPTH):
        next_frontier: list[tuple[tuple[str, str], set[int]]] = []
        for fn_key, needed in frontier:
            if not needed:
                continue
            fn_info = index.functions.get(fn_key)
            if fn_info is None:
                continue
            for site in index.call_sites:
                if site.callee_key != fn_key or site.caller_key is None:
                    continue
                caller = index.functions.get(site.caller_key)
                if caller is None:
                    continue
                caller_env = _function_env(caller, summaries, index)
                caller_params: set[int] = set()
                for pos, arg in enumerate(site.node.args):
                    if pos in needed:
                        caller_params |= {t for t in _expr_tokens(arg, caller_env, summaries, index, caller.path) if t >= 0}
                new_positions = caller_params - {p for (k, p) in visited if k == caller.key}
                if caller_params:
                    confirmed = True
                    names = [caller.params[p] for p in sorted(caller_params) if p < len(caller.params)]
                    hops.append(
                        f"{', '.join(names) or 'parameter'} ({caller.label}, {caller.path}:{site.node.lineno}) "
                        f"→ {fn_info.label}({', '.join(fn_info.params[p] for p in sorted(needed) if p < len(fn_info.params))})"
                    )
                    for p in caller_params:
                        visited.add((caller.key, p))
                    if new_positions:
                        next_frontier.append((caller.key, new_positions))
        frontier = next_frontier
        if not frontier:
            break

    if not confirmed:
        return None
    return stamp_evidence_strength({
        "status": "confirmed",
        "confidence": 0.8,
        "method": "crossfile-taint",
        "evidence_chain": hops,
        "explanation": (
            f"Untrusted data crosses a function boundary into the {cwe} sink at "
            f"{path}:{line}: " + "; ".join(hops) + " (snapshot call-graph analysis)."
        ),
    })


def verify_crossfile_findings(
    files: list[SourceFile],
    path: str,
    findings: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Upgrade verifiable findings in ``path`` with cross-file verdicts where
    a cross-function hop is found; others keep their existing verdict."""
    index_paths = {f.path for f in files}
    if path not in index_paths:
        return findings
    enriched: list[dict[str, Any]] = []
    for finding in findings:
        cwe = str(finding.get("type") or "").upper()
        if cwe not in VERIFIABLE_TYPES:
            enriched.append(finding)
            continue
        try:
            verdict = verify_crossfile(files, path, cwe, int(finding.get("line") or 0))
        except Exception:
            logger.debug("crossfile verification failed for %s:%s", path, finding.get("line"), exc_info=True)
            verdict = None
        if verdict is not None:
            enriched.append({**finding, "verification": verdict})
        else:
            enriched.append(finding)
    return enriched
