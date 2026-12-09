"""Changelog draft generation from a unified diff (C2-07, experimental).

Template-only and traceable: entries are grouped (Added / Changed /
Removed) from the parsed diff's file statuses, and symbol mentions come
from added/removed definition lines (`def`, `class`, JS `function`/`class`)
with their new-file line numbers — every draft line points back at the
hunk it came from. No LLM paraphrase, so the draft cannot invent changes
the diff does not contain; it can, however, miss symbols defined in forms
the conservative patterns do not recognise (stated in the notes).

Empty/unparseable input follows the diff-review policy: explicit
`unparseable` flag and a draft that says nothing could be parsed, rather
than an invented empty-changelog success. This is a drafting aid for a
human release-notes editor, not a published changelog.
"""

from __future__ import annotations

import re
from typing import Any

from .diff_intel import parse_unified_diff

_PY_DEF_RE = re.compile(r"^\s*(?:async\s+)?def\s+([A-Za-z_]\w*)")
_PY_CLASS_RE = re.compile(r"^\s*class\s+([A-Za-z_]\w*)")
_JS_DEF_RE = re.compile(
    r"(?:\bfunction\s+([A-Za-z_$][\w$]*)|\bclass\s+([A-Za-z_$][\w$]*)"
    r"|(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=\s*(?:async\s+)?(?:function|\())"
)


def _symbol_in_line(text: str) -> str | None:
    match = _PY_DEF_RE.match(text) or _PY_CLASS_RE.match(text)
    if match:
        return match.group(1)
    match = _JS_DEF_RE.search(text)
    if match:
        return next(g for g in match.groups() if g)
    return None


def _removed_symbols_by_path(diff_text: str) -> dict[str, list[str]]:
    """Symbols on removed lines, attributed by scanning `+++ b/<path>` headers."""
    removed: dict[str, list[str]] = {}
    current_path: str | None = None
    pending_old: str | None = None
    for raw in diff_text.splitlines():
        if raw.startswith("--- "):
            cleaned = raw[4:].split("\t")[0].strip()
            pending_old = cleaned.removeprefix("a/")
            continue
        if raw.startswith("+++ "):
            cleaned = raw[4:].split("\t")[0].strip()
            cleaned = cleaned.removeprefix("b/")
            current_path = pending_old if cleaned == "/dev/null" else cleaned
            continue
        if raw.startswith("-") and not raw.startswith("---") and current_path:
            symbol = _symbol_in_line(raw[1:])
            if symbol and symbol not in removed.setdefault(current_path, []):
                removed[current_path].append(symbol)
    return removed


def draft_changelog(diff_text: str) -> dict[str, Any]:
    """Build a traceable changelog draft (entries + markdown) from a diff."""
    parsed = parse_unified_diff(diff_text)
    unparseable = bool(diff_text.strip()) and not parsed.files
    removed_by_path = _removed_symbols_by_path(diff_text)
    entries: list[dict[str, Any]] = []
    for file_diff in parsed.files:
        status_label = {"added": "Added", "deleted": "Removed", "renamed": "Renamed"}.get(file_diff.status, "Changed")
        for hunk in file_diff.hunks:
            seen_added: set[str] = set()
            for line_no, text in hunk.added:
                symbol = _symbol_in_line(text)
                if symbol and symbol not in seen_added:
                    seen_added.add(symbol)
                    entries.append({
                        "section": status_label, "path": file_diff.path,
                        "symbol": symbol, "line": line_no, "change": "added",
                    })
        for symbol in removed_by_path.get(file_diff.path, []):
            if not any(e["path"] == file_diff.path and e.get("symbol") == symbol and e["change"] == "added" for e in entries):
                entries.append({
                    "section": "Removed" if symbol else status_label, "path": file_diff.path,
                    "symbol": symbol, "line": None, "change": "removed",
                })
        if not any(e["path"] == file_diff.path for e in entries):
            entries.append({
                "section": status_label, "path": file_diff.path,
                "symbol": None, "line": None, "change": file_diff.status,
                "additions": file_diff.additions, "deletions": file_diff.deletions,
            })

    sections: dict[str, list[dict[str, Any]]] = {}
    for entry in entries:
        sections.setdefault(entry["section"], []).append(entry)

    lines: list[str] = ["# Changelog draft (generated from diff — review before publishing)", ""]
    if unparseable:
        lines.append("_No reviewable file hunks could be parsed from this input; nothing to draft._")
    elif not diff_text.strip():
        lines.append("_Empty diff — nothing to draft._")
    else:
        for section in ("Added", "Changed", "Renamed", "Removed"):
            section_entries = sections.get(section)
            if not section_entries:
                continue
            lines.append(f"## {section}")
            for entry in section_entries:
                if entry.get("symbol"):
                    lines.append(f"- `{entry['path']}`: {entry['symbol']} (line {entry['line']})")
                else:
                    lines.append(f"- `{entry['path']}` (+{entry.get('additions', 0)}/-{entry.get('deletions', 0)})")
            lines.append("")
    return {
        "unparseable": unparseable,
        "emptyInput": not diff_text.strip(),
        "entries": entries,
        "markdown": "\n".join(lines).rstrip() + "\n",
        "notes": (
            "Template-only draft from parsed diff hunks; symbols are recognised "
            "only on def/class/function lines. Human review required before publishing."
        ),
    }
