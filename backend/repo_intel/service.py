"""Composition of the repository-intelligence analyses."""

from __future__ import annotations

from dataclasses import dataclass, field

from .architecture import ArchitectureFinding, analyze_architecture, severity_counts
from .debt import DebtReport, analyze_debt
from .graph import SourceFile, build_graph
from .impact import ImpactReport, analyze_impact

MAX_FILES = 60
MAX_TOTAL_BYTES = 2_000_000
MAX_UNRESOLVED_PATHS = 50
MAX_UNRESOLVED_PER_PATH = 10


@dataclass
class RepositoryReport:
    file_count: int = 0
    total_loc: int = 0
    edge_count: int = 0
    cycle_count: int = 0
    unresolved: dict[str, list[str]] = field(default_factory=dict)
    impact: ImpactReport = field(default_factory=ImpactReport)
    architecture: list[ArchitectureFinding] = field(default_factory=list)
    architecture_counts: dict[str, int] = field(default_factory=dict)
    debt: DebtReport = field(default_factory=DebtReport)

    def to_dict(self) -> dict:
        return {
            "summary": {
                "files": self.file_count,
                "totalLoc": self.total_loc,
                "importEdges": self.edge_count,
                "cycles": self.cycle_count,
                "architectureFindings": len(self.architecture),
                "architectureBySeverity": self.architecture_counts,
            },
            "impact": self.impact.to_dict(),
            "architecture": [finding.to_dict() for finding in self.architecture],
            "debt": self.debt.to_dict(),
            "unresolvedImports": self.unresolved,
        }


def _validate(files: list[SourceFile]) -> None:
    if not files:
        raise ValueError("at least one file is required")
    if len(files) > MAX_FILES:
        raise ValueError(f"at most {MAX_FILES} files are allowed")
    total = 0
    for source in files:
        if "\x00" in source.content:
            raise ValueError(f"binary content is not supported: {source.path}")
        total += len(source.content.encode("utf-8"))
    if total > MAX_TOTAL_BYTES:
        raise ValueError(f"repository payload exceeds {MAX_TOTAL_BYTES} bytes")


def analyze_repository(
    files: list[SourceFile],
    changed_paths: list[str] | None = None,
    forbidden_layers: list[tuple[str, str]] | None = None,
) -> RepositoryReport:
    """Run graph, impact, architecture and debt analyses over a snapshot."""
    _validate(files)
    graph = build_graph(files)
    architecture = analyze_architecture(graph, files, forbidden_layers)
    cycles = graph.cycles()
    unresolved = {
        path: sorted(specifiers)[:MAX_UNRESOLVED_PER_PATH]
        for path, specifiers in sorted(graph.unresolved.items())[:MAX_UNRESOLVED_PATHS]
    }
    return RepositoryReport(
        file_count=len(graph.nodes),
        total_loc=sum(source.lines for source in files),
        edge_count=graph.edge_count,
        cycle_count=len(cycles),
        unresolved=unresolved,
        impact=analyze_impact(graph, changed_paths or []),
        architecture=architecture,
        architecture_counts=severity_counts(architecture),
        debt=analyze_debt(graph, files),
    )
