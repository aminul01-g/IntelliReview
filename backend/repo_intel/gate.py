"""CI quality-gate evaluation over a repository report.

A gate is a *policy* over already-computed deterministic numbers: risk score,
cycles, average debt, high-severity architecture findings, and (when a diff
is supplied) critical/high findings on added lines. Every check reports its
threshold, actual value and verdict so a CI log line is self-explaining.

Defaults are intentionally conservative but documented; callers should pin
thresholds in their pipeline config rather than rely on defaults drifting.
Exit-code contract for CI: HTTP 200 with ``passed=false`` means "gate ran,
policy failed" — pipelines should branch on the JSON field (see docs).
"""

from __future__ import annotations

from typing import Any

DEFAULT_THRESHOLDS: dict[str, Any] = {
    "max_risk_score": 70,
    "max_cycles": 0,
    "max_average_debt": 40.0,
    "max_high_architecture_findings": 0,
    "fail_on_critical_findings": True,
    "fail_on_high_findings": False,
}


def _check(name: str, threshold: Any, actual: Any, passed: bool, message: str) -> dict[str, Any]:
    return {
        "name": name, "threshold": threshold, "actual": actual,
        "passed": passed, "message": message,
    }


def evaluate_gate(
    report: dict[str, Any],
    thresholds: dict[str, Any] | None = None,
    diff_report: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Evaluate gate policy over ``analyze_repository(...).to_dict()`` output."""
    effective = {**DEFAULT_THRESHOLDS, **{k: v for k, v in (thresholds or {}).items() if v is not None}}
    # Explicit booleans must survive the None-filter above.
    for key in ("fail_on_critical_findings", "fail_on_high_findings"):
        if thresholds and key in thresholds:
            effective[key] = bool(thresholds[key])

    summary = report.get("summary") or {}
    impact = report.get("impact") or {}
    debt = report.get("debt") or {}
    arch_by_sev = summary.get("architectureBySeverity") or {}

    checks: list[dict[str, Any]] = []

    risk = impact.get("riskScore", 0)
    checks.append(_check(
        "max_risk_score", effective["max_risk_score"], risk,
        risk <= effective["max_risk_score"],
        f"Change risk {risk}/100 vs threshold {effective['max_risk_score']}."
        + ("" if impact.get("changed") else " (no changed paths supplied, so risk is 0 by construction)"),
    ))
    cycles = summary.get("cycles", 0)
    checks.append(_check(
        "max_cycles", effective["max_cycles"], cycles,
        cycles <= effective["max_cycles"],
        f"{cycles} dependency cycle(s) vs threshold {effective['max_cycles']}.",
    ))
    avg_debt = debt.get("averageScore", 0)
    checks.append(_check(
        "max_average_debt", effective["max_average_debt"], avg_debt,
        avg_debt <= effective["max_average_debt"],
        f"Average debt score {avg_debt} vs threshold {effective['max_average_debt']}.",
    ))
    high_arch = arch_by_sev.get("high", 0)
    checks.append(_check(
        "max_high_architecture_findings", effective["max_high_architecture_findings"], high_arch,
        high_arch <= effective["max_high_architecture_findings"],
        f"{high_arch} high-severity architecture finding(s) vs threshold "
        f"{effective['max_high_architecture_findings']}.",
    ))

    if diff_report is not None:
        by_sev = (diff_report.get("summary") or {}).get("findingsBySeverity") or {}
        critical = by_sev.get("critical", 0)
        high = by_sev.get("high", 0)
        if effective["fail_on_critical_findings"]:
            checks.append(_check(
                "no_critical_findings_on_added_lines", 0, critical,
                critical == 0,
                f"{critical} critical finding(s) on added lines must be 0.",
            ))
        if effective["fail_on_high_findings"]:
            checks.append(_check(
                "no_high_findings_on_added_lines", 0, high,
                high == 0,
                f"{high} high finding(s) on added lines must be 0.",
            ))
        if (diff_report.get("summary") or {}).get("unparseable"):
            checks.append(_check(
                "diff_parseable", True, False, False,
                "A diff was supplied but no reviewable file hunks could be "
                "parsed from it; nothing was verified, so the gate cannot pass.",
            ))

    passed = all(check["passed"] for check in checks)
    return {
        "passed": passed,
        "verdict": "pass" if passed else "fail",
        "checks": checks,
        "thresholdsUsed": effective,
    }
