"""Explainable technical-debt scoring per file.

The score is a documented weighted sum of size, decision complexity, coupling
(fan-in), cycle membership and duplication. It is a prioritisation heuristic,
not a measured probability of defects.
"""

from __future__ import annotations

import ast
import hashlib
import re
from dataclasses import dataclass, field

from .graph import DependencyGraph, SourceFile

LOC_DIVISOR = 12
COMPLEXITY_WEIGHT = 1.5
FAN_IN_WEIGHT = 2.5
CYCLE_PENALTY = 15
DUPLICATION_PENALTY = 20
MAX_SCORE = 100

DUPLICATE_MIN_CHARS = 400
HOTSPOT_LIMIT = 10

_JS_DECISION = re.compile(r"\b(if|for|while|case|catch)\b|&&|\|\||\?")


@dataclass(frozen=True)
class FileMetrics:
    path: str
    loc: int
    complexity: int
    functions: int
    classes: int
    fan_in: int
    fan_out: int
    in_cycle: bool
    duplicate_group: str | None
    debt_score: int
    factors: tuple[str, ...]

    def to_dict(self) -> dict:
        return {
            "path": self.path,
            "loc": self.loc,
            "complexity": self.complexity,
            "functions": self.functions,
            "classes": self.classes,
            "fanIn": self.fan_in,
            "fanOut": self.fan_out,
            "inCycle": self.in_cycle,
            "duplicateGroup": self.duplicate_group,
            "debtScore": self.debt_score,
            "factors": list(self.factors),
        }


@dataclass
class DebtReport:
    files: list[FileMetrics] = field(default_factory=list)
    total_loc: int = 0
    average_score: float = 0.0
    duplicate_groups: int = 0

    def to_dict(self) -> dict:
        return {
            "files": [item.to_dict() for item in self.files],
            "hotspots": [item.to_dict() for item in self.files[:HOTSPOT_LIMIT]],
            "totalLoc": self.total_loc,
            "averageScore": self.average_score,
            "duplicateGroups": self.duplicate_groups,
        }


def _python_metrics(content: str) -> tuple[int, int, int, int]:
    """Return (complexity, functions, classes, max_nesting) for Python."""
    try:
        tree = ast.parse(content)
    except SyntaxError:
        return 0, 0, 0, 0
    functions = sum(isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) for node in ast.walk(tree))
    classes = sum(isinstance(node, ast.ClassDef) for node in ast.walk(tree))
    decision_nodes = (ast.If, ast.For, ast.AsyncFor, ast.While, ast.Try, ast.With, ast.AsyncWith, ast.IfExp, ast.BoolOp)
    complexity = sum(isinstance(node, decision_nodes) for node in ast.walk(tree))
    complexity += sum(len(node.handlers) for node in ast.walk(tree) if isinstance(node, ast.Try))

    max_nesting = 0

    def walk(node: ast.AST, depth: int) -> None:
        nonlocal max_nesting
        max_nesting = max(max_nesting, depth)
        for child in ast.iter_child_nodes(node):
            nested = isinstance(child, (ast.If, ast.For, ast.AsyncFor, ast.While, ast.Try, ast.With, ast.AsyncWith))
            walk(child, depth + 1 if nested else depth)

    walk(tree, 0)
    return complexity, functions, classes, max_nesting


def _js_metrics(content: str) -> tuple[int, int, int, int]:
    functions = len(re.findall(r"\bfunction\b|=>", content))
    classes = len(re.findall(r"\bclass\s+\w+", content))
    complexity = len(_JS_DECISION.findall(content))
    depth = 0
    max_nesting = 0
    for character in content:
        if character == "{":
            depth += 1
            max_nesting = max(max_nesting, depth)
        elif character == "}":
            depth = max(0, depth - 1)
    return complexity, functions, classes, max_nesting


def _normalized_fingerprint(content: str) -> str | None:
    """Hash code with whitespace and comment noise removed, if substantial."""
    lines = []
    for line in content.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith(("#", "//", "/*", "*")):
            continue
        lines.append(stripped)
    normalized = "\n".join(lines)
    if len(normalized) < DUPLICATE_MIN_CHARS:
        return None
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()[:12]


def _score(
    *, loc: int, complexity: int, fan_in: int, in_cycle: bool, duplicate: bool
) -> tuple[int, tuple[str, ...]]:
    factors: list[str] = []
    score = 0.0
    size = min(30.0, loc / LOC_DIVISOR)
    if size:
        score += size
        factors.append(f"size {loc} LOC (+{size:.1f})")
    complexity_points = min(25.0, complexity * COMPLEXITY_WEIGHT)
    if complexity_points:
        score += complexity_points
        factors.append(f"decision complexity {complexity} (+{complexity_points:.1f})")
    coupling = min(20.0, fan_in * FAN_IN_WEIGHT)
    if coupling:
        score += coupling
        factors.append(f"fan-in {fan_in} (+{coupling:.1f})")
    if in_cycle:
        score += CYCLE_PENALTY
        factors.append(f"in a dependency cycle (+{CYCLE_PENALTY})")
    if duplicate:
        score += DUPLICATION_PENALTY
        factors.append(f"duplicated code (+{DUPLICATION_PENALTY})")
    return min(MAX_SCORE, round(score)), tuple(factors)


def analyze_debt(graph: DependencyGraph, files: list[SourceFile]) -> DebtReport:
    """Score every file and summarise the repository's debt profile."""
    fingerprints: dict[str, list[str]] = {}
    for source in files:
        fingerprint = _normalized_fingerprint(source.content)
        if fingerprint:
            fingerprints.setdefault(fingerprint, []).append(source.path)
    duplicate_of: dict[str, str] = {}
    for fingerprint, paths in fingerprints.items():
        if len(paths) > 1:
            for path in paths:
                duplicate_of[path] = fingerprint

    cycle_members = graph.cycle_members()
    report = DebtReport()
    for source in files:
        if source.language == "python":
            complexity, functions, classes, _nesting = _python_metrics(source.content)
        elif source.language in ("javascript", "typescript"):
            complexity, functions, classes, _nesting = _js_metrics(source.content)
        else:
            complexity, functions, classes = 0, 0, 0
        duplicate = source.path in duplicate_of
        in_cycle = source.path in cycle_members
        score, factors = _score(
            loc=source.lines,
            complexity=complexity,
            fan_in=graph.fan_in(source.path),
            in_cycle=in_cycle,
            duplicate=duplicate,
        )
        report.files.append(
            FileMetrics(
                path=source.path,
                loc=source.lines,
                complexity=complexity,
                functions=functions,
                classes=classes,
                fan_in=graph.fan_in(source.path),
                fan_out=graph.fan_out(source.path),
                in_cycle=in_cycle,
                duplicate_group=duplicate_of.get(source.path),
                debt_score=score,
                factors=factors,
            )
        )
    report.files.sort(key=lambda item: (-item.debt_score, item.path))
    report.total_loc = sum(item.loc for item in report.files)
    report.average_score = (
        round(sum(item.debt_score for item in report.files) / len(report.files), 2) if report.files else 0.0
    )
    report.duplicate_groups = len({group for group in duplicate_of.values()})
    return report
