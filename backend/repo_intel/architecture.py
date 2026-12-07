"""Deterministic architecture smells for a repository snapshot.

Every finding is rule-based and reproducible. No LLM participates, so the
result can be used as a quality gate; AI commentary, if any, belongs in a
separate, clearly labelled layer.
"""

from __future__ import annotations

import posixpath
from dataclasses import dataclass, field

from .graph import DependencyGraph, SourceFile

GOD_MODULE_LOC = 600
GOD_MODULE_DEGREE = 25
UNSTABLE_MARGIN = 0.2
MIN_FAN_IN_FOR_STABILITY = 2

SEVERITY_HIGH = "high"
SEVERITY_MEDIUM = "medium"
SEVERITY_LOW = "low"

_ENTRY_NAMES = {
    "main.py", "app.py", "server.py", "cli.py", "manage.py", "conftest.py",
    "index.ts", "index.tsx", "main.ts", "main.tsx", "index.js", "main.js",
    "vite.config.ts", "next.config.js", "setup.py",
}


@dataclass(frozen=True)
class ArchitectureFinding:
    kind: str
    severity: str
    message: str
    paths: tuple[str, ...]
    evidence: str

    def to_dict(self) -> dict:
        return {
            "kind": self.kind,
            "severity": self.severity,
            "message": self.message,
            "paths": list(self.paths),
            "evidence": self.evidence,
        }


def _is_entry_point(path: str) -> bool:
    return posixpath.basename(path) in _ENTRY_NAMES


def find_cycles(graph: DependencyGraph) -> list[ArchitectureFinding]:
    findings: list[ArchitectureFinding] = []
    for component in graph.cycles():
        severity = SEVERITY_HIGH if len(component) >= 3 else SEVERITY_MEDIUM
        findings.append(
            ArchitectureFinding(
                kind="circular_dependency",
                severity=severity,
                message=f"Circular dependency across {len(component)} modules.",
                paths=tuple(component),
                evidence=" → ".join(component + [component[0]]),
            )
        )
    return findings


def find_unstable_dependencies(graph: DependencyGraph) -> list[ArchitectureFinding]:
    """A stable module (many importers) should not depend on an unstable one."""
    findings: list[ArchitectureFinding] = []
    for importer in sorted(graph.nodes):
        if graph.fan_in(importer) < MIN_FAN_IN_FOR_STABILITY:
            continue
        importer_instability = graph.instability(importer)
        for target in sorted(graph.imports_of(importer)):
            target_instability = graph.instability(target)
            if importer_instability + UNSTABLE_MARGIN < target_instability:
                findings.append(
                    ArchitectureFinding(
                        kind="unstable_dependency",
                        severity=SEVERITY_MEDIUM,
                        message=(
                            f"Stable module '{importer}' depends on less stable '{target}'."
                        ),
                        paths=(importer, target),
                        evidence=(
                            f"instability({importer})={importer_instability:.2f} < "
                            f"instability({target})={target_instability:.2f}"
                        ),
                    )
                )
    return findings


def find_orphans(graph: DependencyGraph) -> list[ArchitectureFinding]:
    findings: list[ArchitectureFinding] = []
    for path in sorted(graph.nodes):
        if _is_entry_point(path) or posixpath.basename(path) == "__init__.py":
            continue
        if graph.importers_of(path):
            continue
        findings.append(
            ArchitectureFinding(
                kind="orphan_module",
                severity=SEVERITY_LOW,
                message=f"'{path}' is not imported by any other module.",
                paths=(path,),
                evidence="fan-in = 0 (may be an entry point, script or dead code)",
            )
        )
    return findings


def find_god_modules(graph: DependencyGraph, files: list[SourceFile]) -> list[ArchitectureFinding]:
    findings: list[ArchitectureFinding] = []
    lines_by_path = {source.path: source.lines for source in files}
    for path in sorted(graph.nodes):
        loc = lines_by_path.get(path, 0)
        degree = graph.fan_in(path) + graph.fan_out(path)
        if loc > GOD_MODULE_LOC or degree > GOD_MODULE_DEGREE:
            findings.append(
                ArchitectureFinding(
                    kind="god_module",
                    severity=SEVERITY_MEDIUM,
                    message=f"'{path}' is a high-risk hub ({loc} lines, degree {degree}).",
                    paths=(path,),
                    evidence=f"loc={loc} (>{GOD_MODULE_LOC}) or degree={degree} (>{GOD_MODULE_DEGREE}), "
                    f"fan-in={graph.fan_in(path)}, fan-out={graph.fan_out(path)}",
                )
            )
    return findings


def find_layer_violations(
    graph: DependencyGraph, forbidden: list[tuple[str, str]]
) -> list[ArchitectureFinding]:
    """Report imports that cross a forbidden layer boundary.

    *forbidden* is a list of ``(from_prefix, to_prefix)`` pairs supplied by the
    caller, e.g. ``[("api", "analyzer")]``.
    """
    findings: list[ArchitectureFinding] = []
    for importer in sorted(graph.nodes):
        for target in sorted(graph.imports_of(importer)):
            for from_prefix, to_prefix in forbidden:
                if importer.startswith(from_prefix) and target.startswith(to_prefix):
                    findings.append(
                        ArchitectureFinding(
                            kind="layer_violation",
                            severity=SEVERITY_HIGH,
                            message=f"'{importer}' must not import from '{target}'.",
                            paths=(importer, target),
                            evidence=f"forbidden boundary {from_prefix} → {to_prefix}",
                        )
                    )
    return findings


def analyze_architecture(
    graph: DependencyGraph,
    files: list[SourceFile],
    forbidden_layers: list[tuple[str, str]] | None = None,
) -> list[ArchitectureFinding]:
    """Run every architecture check and return findings, worst first."""
    findings: list[ArchitectureFinding] = []
    findings.extend(find_cycles(graph))
    findings.extend(find_layer_violations(graph, forbidden_layers or []))
    findings.extend(find_unstable_dependencies(graph))
    findings.extend(find_god_modules(graph, files))
    findings.extend(find_orphans(graph))
    order = {SEVERITY_HIGH: 0, SEVERITY_MEDIUM: 1, SEVERITY_LOW: 2}
    findings.sort(key=lambda item: (order.get(item.severity, 3), item.kind, item.paths))
    return findings


def severity_counts(findings: list[ArchitectureFinding]) -> dict[str, int]:
    counts = {SEVERITY_HIGH: 0, SEVERITY_MEDIUM: 0, SEVERITY_LOW: 0}
    for finding in findings:
        counts[finding.severity] = counts.get(finding.severity, 0) + 1
    return counts
