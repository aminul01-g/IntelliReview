"""Dependency manifest hygiene analysis (C2-06): pinning quality, not CVEs.

Parses pasted ``requirements.txt`` or ``package.json`` text and classifies
each dependency's specifier (pinned / range / unpinned / VCS / URL /
exact-`^`/`~` for npm), detects duplicates, and counts the classes. This is
**manifest hygiene only** — there is no vulnerability database, no network
call, and no seed of CVE data in this product, so the response never claims
a dependency is safe or vulnerable. ``scope`` in every response says so.
"""

from __future__ import annotations

import json
import re
from typing import Any

MAX_MANIFEST_BYTES = 100_000

_REQ_NAME_RE = re.compile(r"^([A-Za-z0-9](?:[A-Za-z0-9._-]*[A-Za-z0-9])?)(\[[^\]]*\])?\s*(.*)$")
_NPM_EXACT_RE = re.compile(r"^\d+\.\d+\.\d+(?:[-+].*)?$")


def _classify_pip_specifier(spec: str) -> str:
    spec = spec.strip()
    if not spec:
        return "unpinned"
    if spec.startswith(("git+", "hg+", "svn+", "bzr+")) or "://" in spec:
        return "vcs-or-url"
    if spec.startswith("==") and "*" not in spec:
        return "pinned"
    if spec.startswith("=="):
        return "pinned-wildcard"
    if spec.startswith("==="):
        return "pinned"
    return "range"


def analyze_requirements(content: str) -> dict[str, Any]:
    entries: list[dict[str, Any]] = []
    findings: list[dict[str, Any]] = []
    seen: dict[str, int] = {}
    for line_no, raw in enumerate(content.splitlines(), start=1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith(("-r ", "--requirement", "-c ", "--constraint")):
            findings.append({"line": line_no, "kind": "include", "message": f"Requirement include: {line[:120]}"})
            continue
        if line.startswith("-e "):
            findings.append({"line": line_no, "kind": "editable", "message": f"Editable install (unpinned by nature): {line[:120]}"})
            entries.append({"line": line_no, "name": "(editable)", "specifierClass": "vcs-or-url", "raw": line[:120]})
            continue
        if line.startswith("-"):
            findings.append({"line": line_no, "kind": "option", "message": f"pip option line: {line[:120]}"})
            continue
        # Strip inline comments / environment markers for classification.
        core = line.split("#", 1)[0].split(";", 1)[0].strip()
        if re.match(r"^(?:git\+|hg\+|svn\+|bzr\+|https?://|file:)", core):
            entries.append({"line": line_no, "name": "(direct-url)", "specifierClass": "vcs-or-url", "specifier": core[:80]})
            continue
        match = _REQ_NAME_RE.match(core)
        if not match:
            findings.append({"line": line_no, "kind": "unparsed", "message": f"Could not parse requirement: {line[:120]}"})
            continue
        name = match.group(1).lower().replace("_", "-")
        spec = (match.group(3) or "").strip()
        spec_class = _classify_pip_specifier(spec)
        entries.append({"line": line_no, "name": name, "specifierClass": spec_class, "specifier": spec[:80]})
        if name in seen:
            findings.append({"line": line_no, "kind": "duplicate", "message": f"Duplicate requirement '{name}' (first seen on line {seen[name]})"})
        else:
            seen[name] = line_no
    return {"entries": entries, "findings": findings}


def _classify_npm_spec(spec: str) -> str:
    spec = spec.strip()
    if spec in {"", "*"}:
        return "unpinned"
    if spec.startswith(("git+", "git://", "http://", "https://", "file:", "link:")):
        return "vcs-or-url"
    if _NPM_EXACT_RE.match(spec):
        return "exact"
    if spec.startswith(("^", "~")):
        return "caret-or-tilde-range"
    if spec.startswith((">=", "<=", ">", "<")):
        return "range"
    return "other-range"


def analyze_package_json(content: str) -> dict[str, Any]:
    try:
        data = json.loads(content)
    except (ValueError, TypeError) as exc:
        return {"entries": [], "findings": [{"line": 0, "kind": "parse-error", "message": f"package.json is not valid JSON: {exc}"}]}
    if not isinstance(data, dict):
        return {"entries": [], "findings": [{"line": 0, "kind": "parse-error", "message": "package.json top level is not an object"}]}
    entries: list[dict[str, Any]] = []
    findings: list[dict[str, Any]] = []
    seen: dict[str, str] = {}
    for section in ("dependencies", "devDependencies", "peerDependencies"):
        deps = data.get(section)
        if not isinstance(deps, dict):
            continue
        for name in sorted(deps):
            spec = str(deps[name])
            entries.append({"name": name, "section": section, "specifierClass": _classify_npm_spec(spec), "specifier": spec[:80]})
            if name in seen:
                findings.append({"line": 0, "kind": "duplicate", "message": f"'{name}' in both {seen[name]} and {section}"})
            else:
                seen[name] = section
    return {"entries": entries, "findings": findings}


def analyze_manifest(filename: str, content: str) -> dict[str, Any]:
    """Classify one manifest's dependency hygiene. Never claims CVE status."""
    if len(content.encode("utf-8")) > MAX_MANIFEST_BYTES:
        raise ValueError(f"manifest exceeds {MAX_MANIFEST_BYTES} bytes")
    base = filename.rsplit("/", 1)[-1].lower()
    if base == "package.json":
        result = analyze_package_json(content)
        manifest_type = "package.json"
    elif base in {"requirements.txt", "requirements-dev.txt"} or base.startswith("requirements"):
        result = analyze_requirements(content)
        manifest_type = "requirements.txt"
    else:
        raise ValueError(f"unsupported manifest: {filename} (expected requirements.txt or package.json)")
    counts: dict[str, int] = {}
    for entry in result["entries"]:
        counts[entry["specifierClass"]] = counts.get(entry["specifierClass"], 0) + 1
    return {
        "manifest": manifest_type,
        "scope": "hygiene-only-not-cve",
        "notes": (
            "Specifier/pinning hygiene only. No vulnerability database is "
            "consulted: nothing here asserts a dependency is safe or unsafe."
        ),
        "summary": {"dependencies": len(result["entries"]), "bySpecifierClass": counts, "findings": len(result["findings"])},
        "entries": result["entries"],
        "findings": result["findings"],
    }
