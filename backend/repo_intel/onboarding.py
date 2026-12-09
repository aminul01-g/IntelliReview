"""Repository onboarding brief + probable-orphan classification (C2-01/C2-02).

A deterministic, evidence-cited first-contact brief composed from the
existing graph, debt, and symbol analyses — every claim carries the graph
fact behind it (fan-in counts, import lists, cycle membership), so a new
reader can verify each line rather than trust prose. Orphan classification
upgrades cycle-1's generic ``orphan_module`` architecture rows: zero-importer
files are labelled entry-point / test / package-init / probable-orphan with
reasons, and probable orphans always carry the caveat that framework dynamic
discovery (plugins, entry-point registries, scripts run manually) can make
a "probable orphan" perfectly alive.
"""

from __future__ import annotations

import posixpath
from typing import Any

from .architecture import _ENTRY_NAMES
from .debt import analyze_debt
from .explorer import extract_symbols
from .graph import SourceFile, build_graph
from .impact import is_test_path
from .service import _validate as validate_snapshot_files

MAX_HUBS = 10
MAX_ENTRY_SYMBOLS = 12


def _has_main_guard(content: str) -> bool:
    return '__name__ == "__main__"' in content or "__name__ == '__main__'" in content


def _entry_reasons(path: str, content: str, fan_in: int) -> list[str]:
    reasons: list[str] = []
    base = posixpath.basename(path)
    if base in _ENTRY_NAMES:
        reasons.append(f"entry-point filename ({base})")
    if base == "__main__.py":
        reasons.append("package __main__ module")
    if _has_main_guard(content):
        reasons.append('has an `if __name__ == "__main__"` guard')
    return reasons


def analyze_onboarding(files: list[SourceFile]) -> dict[str, Any]:
    """Compose the onboarding brief for a validated snapshot."""
    validate_snapshot_files(files)
    graph = build_graph(files)
    by_path = {f.path: f for f in files}
    debt = analyze_debt(graph, files)

    entry_points: list[dict[str, Any]] = []
    orphan_candidates: list[dict[str, Any]] = []
    for path in sorted(graph.nodes):
        source = by_path[path]
        fan_in = graph.fan_in(path)
        reasons = _entry_reasons(path, source.content, fan_in)
        if reasons:
            public = [
                s.name for s in extract_symbols(source)
                if not s.name.startswith("_")
            ][:MAX_ENTRY_SYMBOLS]
            entry_points.append({
                "path": path,
                "reasons": reasons,
                "fanIn": fan_in,
                "publicSymbols": public,
            })
            continue
        if fan_in == 0 and not is_test_path(path) and posixpath.basename(path) != "__init__.py":
            orphan_candidates.append({
                "path": path,
                "evidence": "fan-in = 0 (no file in the snapshot imports it)",
                "caveat": (
                    "Probable orphan only: it may be a script, plugin, or "
                    "framework-discovered module. Verify before deleting."
                ),
                "lines": source.lines,
            })

    modules: dict[str, dict[str, Any]] = {}
    for path in sorted(graph.nodes):
        top = path.split("/")[0] if "/" in path else "(root)"
        bucket = modules.setdefault(top, {"name": top, "files": 0, "paths": []})
        bucket["files"] += 1
        bucket["paths"].append(path)
    module_rows = sorted(modules.values(), key=lambda m: (-m["files"], m["name"]))

    hubs = [
        {"path": p, "fanIn": graph.fan_in(p), "fanOut": graph.fan_out(p)}
        for p in sorted(graph.nodes, key=lambda p: (-graph.fan_in(p), p))[:MAX_HUBS]
        if graph.fan_in(p) > 0
    ]

    test_map = [
        {"testFile": p, "imports": sorted(graph.imports_of(p))}
        for p in sorted(graph.nodes)
        if is_test_path(p)
    ]

    return {
        "summary": {
            "files": len(graph.nodes),
            "importEdges": graph.edge_count,
            "cycles": len(graph.cycles()),
            "entryPoints": len(entry_points),
            "probableOrphans": len(orphan_candidates),
            "testFiles": len(test_map),
            "unresolvedImportFiles": len(graph.unresolved),
        },
        "entryPoints": entry_points,
        "modules": module_rows,
        "hubs": hubs,
        "cycles": graph.cycles(),
        "debtHotspots": [
            {"path": row.path, "debtScore": row.debt_score, "loc": row.loc, "factors": list(row.factors)}
            for row in debt.files[:5]
        ],
        "testMap": test_map,
        "orphanCandidates": orphan_candidates,
    }
