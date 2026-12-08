"""Historical-finding awareness: mark findings already reported before.

The same deterministic finding tends to reappear on every re-scan of a file,
which trains developers to ignore the whole list. This module annotates
findings as ``repeat`` (with the earlier analysis that first/last reported
them in the searched window) or ``new``. Matching is deliberately
conservative — false *suppression* is worse than a missed match:

- Only ``deterministic``/``heuristic`` tiers are eligible (AI/demo text
  varies run to run and is never matched).
- Key = (rule type, normalised evidence line) when evidence exists, else
  (rule type, message prefix). Line numbers are *not* part of the key, so a
  finding that moved down three lines still matches — but the evidence text
  must be identical after whitespace normalisation.
- Matching is scoped by the caller (same user, same project scope, same
  file path, recent analyses only).

Annotation is the default behaviour; *removing* repeats only happens when
the caller explicitly opts in (`suppress_repeats`).
"""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any

_ELIGIBLE_SOURCES = {"deterministic", "heuristic"}


def _normalise_text(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip())[:160]


def finding_history_key(finding: dict[str, Any]) -> tuple[str, str] | None:
    """Stable identity for a finding across scans, or None if ineligible."""
    if str(finding.get("source") or "").lower() not in _ELIGIBLE_SOURCES:
        return None
    rule = str(finding.get("type") or finding.get("rule_id") or "").upper()
    if not rule:
        return None
    evidence = str(finding.get("evidence") or "").strip()
    if evidence:
        return (rule, f"ev:{_normalise_text(evidence)}")
    message = str(finding.get("message") or "").strip()
    if message:
        return (rule, f"msg:{_normalise_text(message)}")
    return None


def annotate_repeats(
    findings: list[dict[str, Any]],
    previous: list[tuple[int, datetime | None, list[dict[str, Any]]]],
) -> tuple[list[dict[str, Any]], int]:
    """Annotate eligible findings with repeat/new history.

    ``previous`` is a list of (analysis_id, created_at, issues) from earlier
    analyses, most recent first. Returns (annotated findings, repeat count).
    Input findings are not mutated when a history field is set (copies made).
    """
    seen: dict[tuple[str, str], tuple[int, datetime | None]] = {}
    for analysis_id, created_at, issues in previous:
        for issue in issues or []:
            key = finding_history_key(issue)
            if key is not None and key not in seen:
                seen[key] = (analysis_id, created_at)

    annotated: list[dict[str, Any]] = []
    repeats = 0
    for finding in findings:
        key = finding_history_key(finding)
        if key is None:
            annotated.append(finding)
            continue
        if key in seen:
            analysis_id, created_at = seen[key]
            repeats += 1
            annotated.append({**finding, "history": {
                "status": "repeat",
                "previous_analysis_id": analysis_id,
                "previous_seen_at": created_at.isoformat() if created_at else None,
            }})
        else:
            annotated.append({**finding, "history": {"status": "new"}})
    return annotated, repeats
