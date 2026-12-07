"""Change-impact analysis: what breaks if these files change?

Given a dependency graph and a set of changed paths, the impacted set is the
reverse-reachable closure (everything that transitively imports a changed
file). Tests inside that closure are the tests most likely to catch the
regression. The risk score is a transparent, capped sum of documented factors
- never a model output pretending to be a probability.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .graph import DependencyGraph, normalize_repo_path

BREADTH_POINTS_PER_MODULE = 4
BREADTH_CAP = 40
DIRECT_POINTS_PER_DEPENDENT = 2
DIRECT_CAP = 20
NO_TEST_PENALTY = 25
THIN_TEST_PENALTY = 10
THIN_TEST_RATIO = 0.15
CYCLE_PENALTY = 15
UNKNOWN_PATH_PENALTY = 5
UNKNOWN_PATH_CAP = 10
MAX_RISK = 100

_TEST_MARKERS = ("/tests/", "/test/", "/__tests__/")
_TEST_SUFFIXES = (".test.ts", ".test.tsx", ".test.js", ".test.jsx", ".spec.ts", ".spec.tsx", ".spec.js", ".spec.jsx")


def is_test_path(path: str) -> bool:
    """Heuristic test-file detection shared by impact and architecture."""
    name = path.rsplit("/", 1)[-1]
    if name.startswith("test_") or name.endswith("_test.py") or name == "conftest.py":
        return True
    if name.endswith(_TEST_SUFFIXES):
        return True
    return any(marker in f"/{path}" for marker in _TEST_MARKERS)


@dataclass
class ImpactReport:
    changed: list[str] = field(default_factory=list)
    unknown_changed: list[str] = field(default_factory=list)
    impacted_modules: list[str] = field(default_factory=list)
    impacted_tests: list[str] = field(default_factory=list)
    direct_dependents: int = 0
    transitive_dependents: int = 0
    risk_score: int = 0
    risk_factors: list[str] = field(default_factory=list)
    risk_band: str = "low"

    def to_dict(self) -> dict:
        return {
            "changed": self.changed,
            "unknownChanged": self.unknown_changed,
            "impactedModules": self.impacted_modules,
            "impactedTests": self.impacted_tests,
            "directDependents": self.direct_dependents,
            "transitiveDependents": self.transitive_dependents,
            "riskScore": self.risk_score,
            "riskBand": self.risk_band,
            "riskFactors": self.risk_factors,
        }


def _risk_band(score: int) -> str:
    if score >= 70:
        return "high"
    if score >= 40:
        return "medium"
    return "low"


def analyze_impact(graph: DependencyGraph, changed_paths: list[str]) -> ImpactReport:
    """Compute the blast radius and a documented risk score for a change set."""
    report = ImpactReport()
    if not changed_paths:
        return report

    known: list[str] = []
    for raw in changed_paths:
        try:
            path = normalize_repo_path(raw)
        except ValueError:
            report.unknown_changed.append(raw)
            continue
        if path in graph.nodes:
            known.append(path)
        else:
            report.unknown_changed.append(path)

    report.changed = sorted(set(known))
    if not report.changed:
        report.risk_factors.append("None of the changed paths exist in the repository snapshot.")
        return report

    reachable = graph.reverse_reachability(report.changed)
    direct: set[str] = set()
    for path in report.changed:
        direct.update(graph.importers_of(path))

    report.impacted_modules = sorted(reachable - set(report.changed))
    report.impacted_tests = sorted(path for path in reachable if is_test_path(path))
    report.direct_dependents = len(direct)
    report.transitive_dependents = len(report.impacted_modules)

    score = 0
    breadth = min(BREADTH_CAP, BREADTH_POINTS_PER_MODULE * report.transitive_dependents)
    if breadth:
        score += breadth
        report.risk_factors.append(
            f"{report.transitive_dependents} module(s) transitively depend on the change (+{breadth})."
        )

    direct_points = min(DIRECT_CAP, DIRECT_POINTS_PER_DEPENDENT * report.direct_dependents)
    if direct_points:
        score += direct_points
        report.risk_factors.append(
            f"{report.direct_dependents} direct importer(s) (+{direct_points})."
        )

    if report.impacted_modules and not report.impacted_tests:
        score += NO_TEST_PENALTY
        report.risk_factors.append(
            f"No affected tests detected for {len(report.impacted_modules)} impacted module(s) (+{NO_TEST_PENALTY})."
        )
    elif report.impacted_modules:
        ratio = len(report.impacted_tests) / len(report.impacted_modules)
        if ratio < THIN_TEST_RATIO:
            score += THIN_TEST_PENALTY
            report.risk_factors.append(
                f"Thin test coverage of the blast radius ({len(report.impacted_tests)} test file(s) "
                f"for {len(report.impacted_modules)} module(s), +{THIN_TEST_PENALTY})."
            )
        else:
            report.risk_factors.append(
                f"{len(report.impacted_tests)} affected test file(s) can verify the change."
            )

    cycle_members = graph.cycle_members()
    if cycle_members & (set(report.changed) | reachable):
        score += CYCLE_PENALTY
        report.risk_factors.append(f"The change touches a dependency cycle (+{CYCLE_PENALTY}).")

    if report.unknown_changed:
        penalty = min(UNKNOWN_PATH_CAP, UNKNOWN_PATH_PENALTY * len(report.unknown_changed))
        score += penalty
        report.risk_factors.append(
            f"{len(report.unknown_changed)} changed path(s) are not in the snapshot, so their impact is unknown (+{penalty})."
        )

    report.risk_score = min(MAX_RISK, score)
    report.risk_band = _risk_band(report.risk_score)
    return report
