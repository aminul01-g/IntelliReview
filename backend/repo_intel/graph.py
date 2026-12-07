"""Repository-wide dependency graph built from uploaded source files.

The graph is the foundation for change-impact analysis, architecture checks
and technical-debt scoring. It is deterministic and needs no external
services: Python files are parsed with :mod:`ast`, JavaScript/TypeScript files
with a conservative import regex. Only imports that resolve to a file inside
the repository become edges; everything else is recorded as unresolved.
"""

from __future__ import annotations

import ast
import posixpath
import re
from collections import defaultdict, deque
from dataclasses import dataclass, field

MAX_PATH_LENGTH = 300
MAX_FILE_BYTES = 400_000

PYTHON_EXTENSIONS = (".py",)
JS_EXTENSIONS = (".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs")

_JS_IMPORT_PATTERNS = (
    re.compile(r"""import\s+(?:[^'"]*?\s+from\s+)?['"]([^'"]+)['"]"""),
    re.compile(r"""export\s+[^'"]*?\s+from\s+['"]([^'"]+)['"]"""),
    re.compile(r"""require\(\s*['"]([^'"]+)['"]\s*\)"""),
    re.compile(r"""import\(\s*['"]([^'"]+)['"]\s*\)"""),
)


@dataclass(frozen=True)
class SourceFile:
    """One text file of the repository."""

    path: str
    content: str

    @property
    def lines(self) -> int:
        return len(self.content.splitlines())

    @property
    def language(self) -> str:
        suffix = posixpath.splitext(self.path)[1].lower()
        if suffix in PYTHON_EXTENSIONS:
            return "python"
        if suffix in JS_EXTENSIONS:
            return "typescript" if suffix in (".ts", ".tsx") else "javascript"
        return "other"


def normalize_repo_path(path: str) -> str:
    """Validate and normalise a repository-relative path.

    Rejects absolute paths, drive letters and ``..`` traversal so uploaded
    paths can never escape the virtual repository root.
    """
    cleaned = (path or "").replace("\\", "/").strip()
    if not cleaned:
        raise ValueError("empty path")
    if len(cleaned) > MAX_PATH_LENGTH:
        raise ValueError(f"path longer than {MAX_PATH_LENGTH} characters")
    if cleaned.startswith("/") or re.match(r"^[A-Za-z]:", cleaned):
        raise ValueError("absolute paths are not allowed")
    parts: list[str] = []
    for part in cleaned.split("/"):
        if part in ("", "."):
            continue
        if part == "..":
            raise ValueError("parent traversal is not allowed")
        parts.append(part)
    if not parts:
        raise ValueError("empty path")
    return "/".join(parts)


def _python_parent_packages(path: str) -> list[str]:
    """``__init__.py`` files executed when importing *path*."""
    parts = path.split("/")[:-1]
    packages: list[str] = []
    for index in range(1, len(parts) + 1):
        candidate = "/".join(parts[:index]) + "/__init__.py"
        packages.append(candidate)
    return packages


def _resolve_module(module_parts: list[str], known: set[str]) -> list[str]:
    """Resolve a dotted module to existing files (module, package, parents)."""
    base = "/".join(module_parts)
    if not base:
        return []
    resolved: list[str] = []
    module_file = f"{base}.py"
    package_file = f"{base}/__init__.py"
    if module_file in known:
        resolved.append(module_file)
    elif package_file in known:
        resolved.append(package_file)
    else:
        return []
    resolved.extend(parent for parent in _python_parent_packages(resolved[0]) if parent in known)
    return resolved


def _python_specifiers(path: str, content: str) -> list[tuple[list[str], bool]]:
    """Return ``(dotted module, record-if-unresolved)`` for each Python import.

    Alias expansions (``from pkg import submodule``) are best-effort: they are
    only used for resolution and never reported as unresolved noise.
    """
    try:
        tree = ast.parse(content)
    except SyntaxError:
        return []
    package_parts = path.split("/")[:-1]
    statements: list[tuple[list[str], bool]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                statements.append((alias.name.split("."), True))
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                trim = max(0, node.level - 1)
                base = package_parts[: len(package_parts) - trim] if trim else list(package_parts)
            else:
                base = []
            module = node.module.split(".") if node.module else []
            # A bare ``from . import x`` refers to submodules of the package;
            # its primary statement would be the package itself, which may be
            # a namespace package without __init__.py. Skip it.
            if module or node.level == 0:
                statements.append((base + module, True))
            for alias in node.names:
                if alias.name != "*":
                    statements.append((base + module + [alias.name], False))
    return [(statement, record) for statement, record in statements if statement]


def _resolve_js(specifier: str, importer: str, known: set[str]) -> list[str]:
    """Resolve a relative JS/TS import against the repository file set."""
    if not specifier.startswith("."):
        return []
    base = posixpath.normpath(posixpath.join(posixpath.dirname(importer), specifier))
    if base.startswith(".."):
        return []
    candidates = [base]
    for extension in JS_EXTENSIONS + (".json",):
        candidates.append(base + extension)
    for extension in JS_EXTENSIONS:
        candidates.append(f"{base}/index{extension}")
    return [candidate for candidate in candidates if candidate in known]


def _js_specifiers(content: str) -> list[str]:
    specifiers: list[str] = []
    for pattern in _JS_IMPORT_PATTERNS:
        specifiers.extend(pattern.findall(content))
    return specifiers


@dataclass
class DependencyGraph:
    """Internal import graph of a repository."""

    nodes: set[str] = field(default_factory=set)
    edges: dict[str, set[str]] = field(default_factory=lambda: defaultdict(set))
    unresolved: dict[str, set[str]] = field(default_factory=lambda: defaultdict(set))
    _reverse: dict[str, set[str]] = field(default_factory=lambda: defaultdict(set), repr=False)

    def finalize(self) -> "DependencyGraph":
        self._reverse = defaultdict(set)
        for importer, imported in self.edges.items():
            for target in imported:
                self._reverse[target].add(importer)
        return self

    def imports_of(self, path: str) -> set[str]:
        return set(self.edges.get(path, set()))

    def importers_of(self, path: str) -> set[str]:
        return set(self._reverse.get(path, set()))

    @property
    def edge_count(self) -> int:
        return sum(len(targets) for targets in self.edges.values())

    def reverse_reachability(self, seeds: list[str]) -> set[str]:
        """Every module that transitively imports one of *seeds*."""
        seen: set[str] = set()
        queue: deque[str] = deque(seed for seed in seeds if seed in self.nodes)
        while queue:
            current = queue.popleft()
            for importer in self._reverse.get(current, set()):
                if importer not in seen:
                    seen.add(importer)
                    queue.append(importer)
        return seen

    def cycles(self) -> list[list[str]]:
        """Strongly connected components that contain a real cycle."""
        index_of: dict[str, int] = {}
        low: dict[str, int] = {}
        stack: list[str] = []
        on_stack: set[str] = set()
        components: list[list[str]] = []
        counter = 0

        for start in sorted(self.nodes):
            if start in index_of:
                continue
            # Iterative Tarjan to stay safe on deep graphs.
            work: list[tuple[str, iter]] = [(start, iter(sorted(self.edges.get(start, set()))))]
            index_of[start] = low[start] = counter
            counter += 1
            stack.append(start)
            on_stack.add(start)
            while work:
                node, children = work[-1]
                advanced = False
                for child in children:
                    if child not in index_of:
                        index_of[child] = low[child] = counter
                        counter += 1
                        stack.append(child)
                        on_stack.add(child)
                        work.append((child, iter(sorted(self.edges.get(child, set())))))
                        advanced = True
                        break
                    if child in on_stack:
                        low[node] = min(low[node], index_of[child])
                if advanced:
                    continue
                work.pop()
                if work:
                    parent = work[-1][0]
                    low[parent] = min(low[parent], low[node])
                if low[node] == index_of[node]:
                    component: list[str] = []
                    while True:
                        member = stack.pop()
                        on_stack.discard(member)
                        component.append(member)
                        if member == node:
                            break
                    has_self_loop = len(component) == 1 and node in self.edges.get(node, set())
                    if len(component) > 1 or has_self_loop:
                        components.append(sorted(component))
        components.sort(key=lambda component: (-len(component), component))
        return components

    def cycle_members(self) -> set[str]:
        return {member for component in self.cycles() for member in component}

    def fan_out(self, path: str) -> int:
        return len(self.edges.get(path, set()))

    def fan_in(self, path: str) -> int:
        return len(self._reverse.get(path, set()))

    def instability(self, path: str) -> float:
        """Martin's instability: 0 = maximally stable, 1 = maximally unstable."""
        ce = self.fan_out(path)
        ca = self.fan_in(path)
        return ce / (ce + ca) if (ce + ca) else 0.0


def build_graph(files: list[SourceFile]) -> DependencyGraph:
    """Build the internal import graph for a set of source files."""
    normalized: dict[str, SourceFile] = {}
    for source in files:
        path = normalize_repo_path(source.path)
        if path in normalized:
            raise ValueError(f"duplicate path: {path}")
        if len(source.content.encode("utf-8")) > MAX_FILE_BYTES:
            raise ValueError(f"file too large: {path}")
        normalized[path] = SourceFile(path=path, content=source.content)

    known = set(normalized)
    graph = DependencyGraph(nodes=set(known))
    for path, source in sorted(normalized.items()):
        language = source.language
        if language == "python":
            for statement, record_unresolved in _python_specifiers(path, source.content):
                resolved = _resolve_module(statement, known)
                if resolved:
                    graph.edges[path].update(resolved)
                elif record_unresolved:
                    graph.unresolved[path].add(".".join(statement))
        elif language in ("javascript", "typescript"):
            for specifier in _js_specifiers(source.content):
                resolved = _resolve_js(specifier, path, known)
                if resolved:
                    graph.edges[path].update(resolved)
                else:
                    graph.unresolved[path].add(specifier)
    return graph.finalize()
