"""Diff-aware change intelligence: review a unified diff in repo context.

Given a git-style unified diff and (optionally) the post-change repository
snapshot, this module:

1. Parses the diff into per-file hunks with exact new-file line numbers for
   every added line. Untrusted diff paths go through the same traversal
   rejection as snapshot paths; invalid ones are reported, never followed.
2. Runs the deterministic security scanner and keeps only findings whose
   line was actually added by the diff — a pre-existing ``eval`` on an
   untouched line is not attributed to this change.
3. Verifies verifiable security findings with the dataflow-lite verifier.
4. When a snapshot is supplied, reuses repository impact analysis so the
   verdict accounts for blast radius, not just the changed text.
5. Emits a deterministic verdict (``block`` / ``warn`` / ``pass``) from
   documented thresholds — a policy summary, not a model judgement.
   Non-empty input that parses to zero reviewable files is ``warn``
   (``summary.unparseable``) rather than a silent pass; truly empty
   input passes with ``summary.emptyInput`` set.

Known limitation: when no snapshot file exists for a path, findings are
produced by scanning hunk text with context/removed lines blanked, so
multi-line patterns spanning context lines may be missed. Line numbers are
still exact for the lines that are scanned.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from typing import Any

from backend.analyzer.detectors.scanners import SecurityScanner
from backend.analyzer.detectors.verification import verify_findings

from .crossfile_taint import verify_crossfile_findings
from .graph import SourceFile, normalize_repo_path
from .service import analyze_repository

logger = logging.getLogger(__name__)

MAX_DIFF_BYTES = 1_000_000
MAX_DIFF_FILES = 60

_HUNK_RE = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")


@dataclass
class Hunk:
    new_start: int
    added: list[tuple[int, str]] = field(default_factory=list)  # (new line no, text)
    context_and_added: list[tuple[int | None, str]] = field(default_factory=list)


@dataclass
class FileDiff:
    path: str
    old_path: str | None = None
    status: str = "modified"  # added | modified | deleted | renamed
    hunks: list[Hunk] = field(default_factory=list)
    additions: int = 0
    deletions: int = 0

    @property
    def added_line_numbers(self) -> set[int]:
        return {line_no for hunk in self.hunks for line_no, _ in hunk.added}


@dataclass
class ParsedDiff:
    files: list[FileDiff] = field(default_factory=list)
    skipped: list[dict[str, str]] = field(default_factory=list)


def _clean_diff_path(raw: str) -> str:
    cleaned = raw.strip()
    if cleaned == "/dev/null":
        return cleaned
    # `a/path` / `b/path` prefixes in git diffs; also strip trailing tab+timestamp (non-git diffs).
    cleaned = cleaned.split("\t")[0]
    if cleaned[:2] in {"a/", "b/"}:
        cleaned = cleaned[2:]
    return cleaned


def parse_unified_diff(diff: str) -> ParsedDiff:
    """Parse a git-style unified diff. Raises ``ValueError`` only on hard caps."""
    if len(diff.encode("utf-8")) > MAX_DIFF_BYTES:
        raise ValueError(f"diff exceeds {MAX_DIFF_BYTES} bytes")
    result = ParsedDiff()
    current: FileDiff | None = None
    current_hunk: Hunk | None = None
    new_counter = 0
    pending_old: str | None = None
    pending_new: str | None = None
    skip_current = False

    def flush_pending() -> None:
        nonlocal current, pending_old, pending_new, skip_current
        if pending_new is None and pending_old is None:
            return
        old_raw, new_raw = pending_old, pending_new
        pending_old = pending_new = None
        # A section may start at `diff --git` with headers seen so far but no
        # `+++` yet (binary/mode-only changes): nothing to review there.
        if old_raw is None or new_raw is None:
            return
        if new_raw == "/dev/null":
            status, display_path, old_path = "deleted", old_raw, old_raw
        elif old_raw == "/dev/null":
            status, display_path, old_path = "added", new_raw, None
        else:
            status, display_path, old_path = "modified", new_raw, old_raw
        try:
            normalized = normalize_repo_path(display_path)
        except ValueError as exc:
            result.skipped.append({"path": display_path, "reason": str(exc)})
            skip_current = True
            current = None
            return
        if status == "modified" and old_path is not None:
            try:
                if normalize_repo_path(old_path) != normalized:
                    status = "renamed"
            except ValueError:
                pass
        if len(result.files) >= MAX_DIFF_FILES:
            raise ValueError(f"diff touches more than {MAX_DIFF_FILES} files")
        safe_old_path = old_path
        if old_path and status in {"renamed", "deleted"}:
            try:
                safe_old_path = normalize_repo_path(old_path)
            except ValueError:
                safe_old_path = old_path
        current = FileDiff(path=normalized, old_path=safe_old_path, status=status)
        result.files.append(current)
        skip_current = False

    for raw_line in diff.splitlines():
        if raw_line.startswith("diff --git "):
            flush_pending()
            current = None
            current_hunk = None
            continue
        if raw_line.startswith("--- "):
            flush_pending()
            pending_old = _clean_diff_path(raw_line[4:])
            continue
        if raw_line.startswith("+++ "):
            pending_new = _clean_diff_path(raw_line[4:])
            flush_pending()
            continue
        hunk_match = _HUNK_RE.match(raw_line)
        if hunk_match:
            if skip_current or current is None:
                current_hunk = None
                continue
            new_counter = int(hunk_match.group(3))
            current_hunk = Hunk(new_start=new_counter)
            current.hunks.append(current_hunk)
            continue
        if current is None or current_hunk is None:
            continue
        if raw_line.startswith("\\"):
            continue  # "\ No newline at end of file"
        marker = raw_line[:1]
        text = raw_line[1:]
        if marker == "+":
            current.additions += 1
            current_hunk.added.append((new_counter, text))
            current_hunk.context_and_added.append((new_counter, text))
            new_counter += 1
        elif marker == "-":
            current.deletions += 1
            current_hunk.context_and_added.append((None, ""))
        elif marker == " ":
            current_hunk.context_and_added.append((new_counter, text))
            new_counter += 1
        else:
            current_hunk.context_and_added.append((None, ""))

    flush_pending()
    return result


def _scan_snapshot_file(content: str, path: str, language: str, added_lines: set[int]) -> list[dict[str, Any]]:
    findings = SecurityScanner().scan(content, path, language)
    kept = [f for f in findings if int(f.get("line") or 0) in added_lines]
    return verify_findings(content, language, kept)


def _scan_hunk_text(file_diff: FileDiff, language: str) -> list[dict[str, Any]]:
    """No snapshot file: scan hunk reconstructions, mapping lines exactly.

    Each hunk is scanned as standalone text with removed lines blanked
    (preserving positions), then finding lines are mapped back to true
    new-file line numbers. Verification runs against the same reconstruction
    using the relative line, so its verdicts stay consistent.
    """
    scanner = SecurityScanner()
    verified: list[dict[str, Any]] = []
    for hunk in file_diff.hunks:
        lines: list[str] = []
        mapping: list[int] = []
        for line_no, text in hunk.context_and_added:
            if line_no is None:
                lines.append("")
                mapping.append(-1)
            else:
                lines.append(text)
                mapping.append(line_no)
        reconstructed = "\n".join(lines)
        raw = scanner.scan(reconstructed, file_diff.path, language)
        kept = [f for f in raw if 1 <= int(f.get("line") or 0) <= len(mapping) and mapping[int(f["line"]) - 1] > 0]
        for finding in verify_findings(reconstructed, language, kept):
            rel = int(finding.get("line") or 0)
            verified.append({**finding, "line": mapping[rel - 1]})
    return verified


def analyze_diff(
    files: list[SourceFile],
    diff: str,
    forbidden_layers: list[tuple[str, str]] | None = None,
) -> dict[str, Any]:
    """Produce the change-intelligence report for ``diff`` over ``files``."""
    parsed = parse_unified_diff(diff)
    snapshot = {normalize_repo_path(f.path): f.content for f in files}

    file_results: list[dict[str, Any]] = []
    severity_counts: dict[str, int] = {}
    confirmed = 0
    for file_diff in parsed.files:
        language = SourceFile(path=file_diff.path, content="").language
        if file_diff.status == "deleted":
            findings: list[dict[str, Any]] = []
        elif file_diff.path in snapshot:
            content = snapshot[file_diff.path]
            added = file_diff.added_line_numbers
            # The snapshot should normally be post-change content. If it lags
            # the diff (added lines beyond its length — e.g. an older stub),
            # snapshot scanning would silently miss those lines, so fall back
            # to hunk scanning for this file.
            if added and max(added) > len(content.splitlines()):
                findings = _scan_hunk_text(file_diff, language) if language != "other" else []
            else:
                findings = _scan_snapshot_file(
                    content, file_diff.path, language or "python", added,
                )
            # Upgrade with cross-function/cross-file flow evidence when the
            # snapshot lets us trace callers/callees into the sink.
            try:
                findings = verify_crossfile_findings(files, file_diff.path, findings)
            except Exception:
                logger.debug("crossfile upgrade failed for %s", file_diff.path, exc_info=True)
        else:
            findings = _scan_hunk_text(file_diff, language) if language != "other" else []
        for finding in findings:
            severity = str(finding.get("severity") or "info").lower()
            severity_counts[severity] = severity_counts.get(severity, 0) + 1
            if (finding.get("verification") or {}).get("status") == "confirmed":
                confirmed += 1
        file_results.append({
            "path": file_diff.path,
            "oldPath": file_diff.old_path,
            "status": file_diff.status,
            "additions": file_diff.additions,
            "deletions": file_diff.deletions,
            "hunks": len(file_diff.hunks),
            "findings": findings,
        })

    impact: dict[str, Any] | None = None
    reasons: list[str] = []
    if files:
        report = analyze_repository(
            files,
            changed_paths=[f.path for f in parsed.files if f.status != "deleted"],
            forbidden_layers=forbidden_layers,
        )
        impact = report.impact.to_dict()

    critical_high = severity_counts.get("critical", 0) + severity_counts.get("high", 0)
    medium = severity_counts.get("medium", 0)
    is_empty_input = not diff.strip()
    unparseable = bool(diff.strip()) and not parsed.files
    if unparseable:
        # Non-empty input that yielded no reviewable file hunks (not a
        # unified diff, binary/mode-only changes this parser cannot review,
        # or every path rejected) must not silently "pass": nothing was
        # verified. Truly empty input, by contrast, genuinely has nothing
        # to review and passes below.
        verdict = "warn"
        reasons.append(
            "No reviewable file hunks could be parsed from this input "
            "(not a unified diff, a binary/mode-only change, or all paths "
            "rejected); nothing was verified."
        )
        if parsed.skipped:
            reasons.append(f"{len(parsed.skipped)} diff path(s) were rejected as invalid.")
    elif is_empty_input:
        verdict = "pass"
        reasons.append("Empty diff — nothing to review.")
    elif critical_high:
        verdict = "block"
        reasons.append(f"{critical_high} critical/high finding(s) on added lines.")
    elif impact and impact.get("riskBand") == "high":
        verdict = "block"
        reasons.append(f"Change risk is high ({impact.get('riskScore')}/100) in repository context.")
    elif medium:
        verdict = "warn"
        reasons.append(f"{medium} medium finding(s) on added lines.")
    elif impact and impact.get("riskBand") == "medium":
        verdict = "warn"
        reasons.append(f"Change risk is medium ({impact.get('riskScore')}/100) in repository context.")
    else:
        verdict = "pass"
        reasons.append("No blocking findings on added lines" + (" and change risk is low." if impact else "."))

    return {
        "verdict": verdict,
        "reasons": reasons,
        "summary": {
            "filesChanged": len(parsed.files),
            "additions": sum(f.additions for f in parsed.files),
            "deletions": sum(f.deletions for f in parsed.files),
            "findingsBySeverity": severity_counts,
            "confirmedSecurityFindings": confirmed,
            "snapshotProvided": bool(files),
            "emptyInput": is_empty_input,
            "unparseable": unparseable,
        },
        "files": file_results,
        "impact": impact,
        "skippedPaths": parsed.skipped,
    }
