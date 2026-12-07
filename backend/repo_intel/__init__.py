"""Repository-wide code intelligence for IntelliReview.

Deterministic analyses (import graph, change impact, architecture smells and
technical-debt scoring) that operate on a whole repository snapshot instead
of a single snippet. AI-generated commentary, when added, must stay clearly
separated from these reproducible findings.
"""

from .architecture import ArchitectureFinding, analyze_architecture, severity_counts
from .debt import DebtReport, FileMetrics, analyze_debt
from .graph import DependencyGraph, SourceFile, build_graph, normalize_repo_path
from .impact import ImpactReport, analyze_impact, is_test_path
from .service import MAX_FILES, MAX_TOTAL_BYTES, RepositoryReport, analyze_repository

__all__ = [
    "ArchitectureFinding",
    "DebtReport",
    "DependencyGraph",
    "FileMetrics",
    "ImpactReport",
    "MAX_FILES",
    "MAX_TOTAL_BYTES",
    "RepositoryReport",
    "SourceFile",
    "analyze_architecture",
    "analyze_debt",
    "analyze_impact",
    "analyze_repository",
    "build_graph",
    "is_test_path",
    "normalize_repo_path",
    "severity_counts",
]
