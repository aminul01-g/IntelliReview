"""Git-history churn analysis from pasted ``git log`` text (idea N24).

The input is *text the user pastes*, produced locally by a documented
command::

    git log --numstat --pretty=format:'COMMIT%x09%H%x09%an%x09%ae%x09%aI%x09%s' -n 500

Nothing is extracted, executed, or fetched: there is no archive handling
(zip-slip / symlink surface), no subprocess, and no network. Paths go
through the same traversal rejection as snapshot and diff paths; invalid
ones are reported in ``skippedPaths``, never followed.

The output is descriptive only — per-file churn (commits touching the
file, added/deleted lines, authors, first/last touched) plus author
concentration. It is **not** defect prediction (N23): this product has
no labelled defect outcomes, and claiming prediction from churn alone
would fabricate validity. Hotspots here mean "most changed", nothing
more.
"""

from __future__ import annotations

import codecs
import logging
import re
from typing import Any

from .graph import normalize_repo_path

logger = logging.getLogger(__name__)

MAX_GIT_LOG_BYTES = 1_000_000
MAX_GIT_LOG_COMMITS = 500

_COMMIT_PREFIX = "COMMIT\t"
_NUMSTAT_RE = re.compile(r"^(\d+|-)\t(\d+|-)\t(.+)$")
_BRACE_RENAME_RE = re.compile(r"^(.*)\{[^}]*=>\s*([^}]*)\}(.*)$")


def _unquote_git_path(raw: str) -> str:
    """Undo git's C-style quoting for paths with special characters."""
    path = raw.strip()
    if len(path) >= 2 and path[0] == '"' and path[-1] == '"':
        try:
            decoded = codecs.decode(path[1:-1], "unicode_escape")
            return decoded.encode("latin1").decode("utf-8")
        except (UnicodeDecodeError, UnicodeEncodeError, ValueError):
            return path[1:-1]
    return path


def _resolve_rename_target(raw_path: str) -> str:
    """numstat reports renames as ``old => new`` or ``dir/{old => new}/f``."""
    path = _unquote_git_path(raw_path)
    brace = _BRACE_RENAME_RE.match(path)
    if brace:
        return f"{brace.group(1)}{brace.group(2)}{brace.group(3)}"
    if " => " in path:
        return path.rsplit(" => ", 1)[1]
    return path


def _parse_commits(log_text: str) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    """Parse the documented machine format into per-commit file changes."""
    if len(log_text.encode("utf-8")) > MAX_GIT_LOG_BYTES:
        raise ValueError(f"git log exceeds {MAX_GIT_LOG_BYTES} bytes")
    commits: list[dict[str, Any]] = []
    skipped: list[dict[str, str]] = []
    current: dict[str, Any] | None = None

    for line in log_text.splitlines():
        if line.startswith(_COMMIT_PREFIX):
            parts = line[len(_COMMIT_PREFIX):].split("\t", 5)
            if len(parts) < 5:
                current = None
                continue
            sha, name, email, date = parts[0], parts[1], parts[2], parts[3]
            subject = "\t".join(parts[4:])
            if len(commits) >= MAX_GIT_LOG_COMMITS:
                raise ValueError(
                    f"git log has more than {MAX_GIT_LOG_COMMITS} commits; "
                    f"re-run with -n {MAX_GIT_LOG_COMMITS} (or fewer)"
                )
            current = {
                "sha": sha.strip(),
                "authorName": name.strip(),
                "authorEmail": email.strip(),
                "date": date.strip(),
                "subject": subject.strip(),
                "files": [],
            }
            commits.append(current)
            continue
        match = _NUMSTAT_RE.match(line)
        if match and current is not None:
            additions_raw, deletions_raw, raw_path = match.groups()
            display_path = _resolve_rename_target(raw_path)
            try:
                normalized = normalize_repo_path(display_path)
            except ValueError as exc:
                skipped.append({"path": display_path, "reason": str(exc)})
                continue
            is_binary = additions_raw == "-" or deletions_raw == "-"
            current["files"].append({
                "path": normalized,
                "additions": 0 if is_binary else int(additions_raw),
                "deletions": 0 if is_binary else int(deletions_raw),
                "binary": is_binary,
            })
    return commits, skipped


def suggest_reviewers(
    log_text: str,
    changed_paths: list[str],
    files: list[Any] | None = None,
) -> dict[str, Any]:
    """Rank likely reviewers for ``changed_paths`` from pasted git history.

    Ranking evidence is shown per author: commits touching the changed
    files, and (when a snapshot is supplied) commits touching files that
    import the changed files, listed separately rather than folded into a
    magic score. This is a suggestion with receipts — not an assignment,
    and it says nothing about availability or current expertise.
    """
    commits, _skipped = _parse_commits(log_text)
    changed: list[str] = []
    for raw in changed_paths:
        try:
            changed.append(normalize_repo_path(raw))
        except ValueError:
            continue
    changed_set = set(changed)

    neighbour_paths: set[str] = set()
    if files and changed_set:
        from .graph import build_graph

        try:
            graph = build_graph(files)
            for path in changed_set:
                if path in graph.nodes:
                    neighbour_paths.update(graph.importers_of(path))
        except ValueError:
            neighbour_paths = set()

    authors: dict[tuple[str, str], dict[str, Any]] = {}
    for commit in commits:
        key = (commit["authorName"], commit["authorEmail"])
        row = authors.setdefault(key, {
            "name": commit["authorName"], "email": commit["authorEmail"],
            "changedFileCommits": 0, "neighbourCommits": 0, "touchedChanged": [],
        })
        touched_changed = sorted({f["path"] for f in commit["files"]} & changed_set)
        if touched_changed:
            row["changedFileCommits"] += 1
            row["touchedChanged"] = sorted(set(row["touchedChanged"]) | set(touched_changed))
        if neighbour_paths and {f["path"] for f in commit["files"]} & neighbour_paths:
            row["neighbourCommits"] += 1

    ranked = [r for r in authors.values() if r["changedFileCommits"] or r["neighbourCommits"]]
    ranked.sort(key=lambda r: (-r["changedFileCommits"], -r["neighbourCommits"], r["email"], r["name"]))
    all_touched = {f["path"] for c in commits for f in c["files"]}
    return {
        "changedPaths": changed,
        "unknownChangedPaths": [p for p in changed if p not in all_touched],
        "suggestions": ranked,
        "notes": (
            "Ranked by historical commits touching the changed files "
            "(neighbour imports shown separately). A suggestion with "
            "evidence counts — not an assignment; availability and current "
            "ownership are not modelled."
            if changed else "No changed paths supplied — tick files as changed in the snapshot, then re-run."
        ),
    }


def analyze_git_history(
    log_text: str,
    snapshot_paths: list[str] | None = None,
) -> dict[str, Any]:
    """Aggregate churn hotspots and author concentration from ``log_text``.

    ``snapshot_paths`` (optional) only annotates each hotspot with
    ``inSnapshot``; file contents are never read here.
    """
    commits, skipped = _parse_commits(log_text)

    snapshot_set: set[str] | None = None
    if snapshot_paths is not None:
        snapshot_set = set()
        for raw in snapshot_paths:
            try:
                snapshot_set.add(normalize_repo_path(raw))
            except ValueError:
                continue

    files: dict[str, dict[str, Any]] = {}
    authors: dict[tuple[str, str], dict[str, Any]] = {}
    total_additions = 0
    total_deletions = 0
    binary_touches = 0
    dates: list[str] = []

    for commit in commits:
        if commit["date"]:
            dates.append(commit["date"])
        author_key = (commit["authorName"], commit["authorEmail"])
        author = authors.setdefault(author_key, {
            "name": commit["authorName"],
            "email": commit["authorEmail"],
            "commits": 0,
            "additions": 0,
            "deletions": 0,
            "_files": set(),
        })
        author["commits"] += 1
        seen_in_commit: set[str] = set()
        for entry in commit["files"]:
            path = entry["path"]
            total_additions += entry["additions"]
            total_deletions += entry["deletions"]
            if entry["binary"]:
                binary_touches += 1
            author["additions"] += entry["additions"]
            author["deletions"] += entry["deletions"]
            author["_files"].add(path)
            record = files.setdefault(path, {
                "path": path,
                "commits": 0,
                "additions": 0,
                "deletions": 0,
                "binaryTouches": 0,
                "_authors": set(),
                "_first": None,
                "_last": None,
            })
            # A commit touching the same path twice (should not happen in
            # real numstat output) counts once for commits/authors.
            if path not in seen_in_commit:
                record["commits"] += 1
                seen_in_commit.add(path)
            record["additions"] += entry["additions"]
            record["deletions"] += entry["deletions"]
            if entry["binary"]:
                record["binaryTouches"] += 1
            record["_authors"].add(author_key)
            date = commit["date"] or None
            if date:
                if record["_first"] is None or date < record["_first"]:
                    record["_first"] = date
                if record["_last"] is None or date > record["_last"]:
                    record["_last"] = date

    hotspots: list[dict[str, Any]] = []
    for record in files.values():
        churn = record["additions"] + record["deletions"]
        author_names = sorted({name for name, _email in record["_authors"]})
        hotspots.append({
            "path": record["path"],
            "commits": record["commits"],
            "additions": record["additions"],
            "deletions": record["deletions"],
            "churn": churn,
            "binaryTouches": record["binaryTouches"],
            "authors": author_names,
            "authorCount": len(record["_authors"]),
            "firstTouchedAt": record["_first"],
            "lastTouchedAt": record["_last"],
            "inSnapshot": None if snapshot_set is None else record["path"] in snapshot_set,
        })
    hotspots.sort(key=lambda h: (-h["churn"], -h["commits"], h["path"]))

    total_churn = total_additions + total_deletions
    author_rows: list[dict[str, Any]] = []
    for author in authors.values():
        author_rows.append({
            "name": author["name"],
            "email": author["email"],
            "commits": author["commits"],
            "additions": author["additions"],
            "deletions": author["deletions"],
            "churn": author["additions"] + author["deletions"],
            "filesTouched": len(author["_files"]),
            "commitSharePercent": round(author["commits"] * 100 / len(commits), 1) if commits else 0.0,
        })
    author_rows.sort(key=lambda a: (-a["commits"], -a["churn"], a["email"], a["name"]))

    top_five_churn = sum(h["churn"] for h in hotspots[:5])
    return {
        "summary": {
            "commits": len(commits),
            "filesTouched": len(hotspots),
            "additions": total_additions,
            "deletions": total_deletions,
            "churn": total_churn,
            "authors": len(author_rows),
            "firstCommitAt": min(dates) if dates else None,
            "lastCommitAt": max(dates) if dates else None,
            "binaryTouches": binary_touches,
            "snapshotProvided": snapshot_set is not None,
            "snapshotFilesPresent": (
                sum(1 for h in hotspots if h["inSnapshot"]) if snapshot_set is not None else None
            ),
        },
        "hotspots": hotspots,
        "authors": author_rows,
        "concentration": {
            "topAuthorCommitSharePercent": author_rows[0]["commitSharePercent"] if author_rows else 0.0,
            "topFiveFilesChurnSharePercent": round(top_five_churn * 100 / total_churn, 1) if total_churn else 0.0,
            "singleAuthorFiles": sum(1 for h in hotspots if h["authorCount"] == 1),
        },
        "skippedPaths": skipped,
    }
