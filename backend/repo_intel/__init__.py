"""Repository-wide code intelligence for IntelliReview.

Deterministic analyses (import graph, change impact, architecture smells and
technical-debt scoring) that operate on a whole repository snapshot instead
of a single snippet. AI-generated commentary, when added, must stay clearly
separated from these reproducible findings.
"""

from .api_surface import compare_api_surface
from .architecture import ArchitectureFinding, analyze_architecture, severity_counts
from .attack_surface import analyze_attack_surface
from .changelog import draft_changelog
from .crossfile_taint import verify_crossfile, verify_crossfile_findings
from .debt import DebtReport, FileMetrics, analyze_debt
from .diff_intel import FileDiff, Hunk, ParsedDiff, analyze_diff, parse_unified_diff
from .explorer import Symbol, explore_repository, extract_symbols, tokenize
from .gate import DEFAULT_THRESHOLDS, evaluate_gate
from .git_history import (
    MAX_GIT_LOG_BYTES,
    MAX_GIT_LOG_COMMITS,
    analyze_git_history,
    suggest_reviewers,
)
from .graph import DependencyGraph, SourceFile, build_graph, normalize_repo_path
from .impact import ImpactReport, analyze_impact, is_test_path
from .manifests import analyze_manifest
from .onboarding import analyze_onboarding
from .service import MAX_FILES, MAX_TOTAL_BYTES, RepositoryReport, analyze_repository
from .test_suggest import suggest_tests

__all__ = [
    "DEFAULT_THRESHOLDS",
    "MAX_FILES",
    "MAX_GIT_LOG_BYTES",
    "MAX_GIT_LOG_COMMITS",
    "MAX_TOTAL_BYTES",
    "ArchitectureFinding",
    "DebtReport",
    "DependencyGraph",
    "FileDiff",
    "FileMetrics",
    "Hunk",
    "ImpactReport",
    "ParsedDiff",
    "RepositoryReport",
    "SourceFile",
    "Symbol",
    "analyze_architecture",
    "analyze_attack_surface",
    "analyze_debt",
    "analyze_diff",
    "analyze_git_history",
    "analyze_impact",
    "analyze_manifest",
    "analyze_onboarding",
    "analyze_repository",
    "build_graph",
    "compare_api_surface",
    "draft_changelog",
    "evaluate_gate",
    "explore_repository",
    "extract_symbols",
    "is_test_path",
    "normalize_repo_path",
    "parse_unified_diff",
    "severity_counts",
    "suggest_reviewers",
    "suggest_tests",
    "tokenize",
    "verify_crossfile",
    "verify_crossfile_findings",
]
