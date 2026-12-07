# Implementation Report — IntelliReview

## Implemented innovation

**I01 · Repository Intelligence** (including regression-risk scoring I03 and
forbidden-layer checks from I04) with a dedicated SPA page.

## Files changed

| File | Change |
|---|---|
| `backend/repo_intel/__init__.py` | **New.** Public exports. |
| `backend/repo_intel/graph.py` | **New.** Path validation, `SourceFile`, Python/JS import extraction and resolution, `DependencyGraph` (reverse reachability, iterative Tarjan, fan-in/out, instability). |
| `backend/repo_intel/impact.py` | **New.** Impact closure, test detection, factorised 0–100 risk score. |
| `backend/repo_intel/architecture.py` | **New.** Cycles, unstable dependencies, orphans, god modules, forbidden layers, severity counts. |
| `backend/repo_intel/debt.py` | **New.** Per-file complexity proxies, duplication fingerprints, explainable debt score, hotspots. |
| `backend/repo_intel/service.py` | **New.** Snapshot validation and report composition. |
| `backend/api/schemas.py` | Added `RepoFile`, `RepoAnalyzeRequest`, `RepoAnalyzeResponse`. |
| `backend/api/routes.py` | Added authenticated, rate-limited `POST /repo-intel/analyze` with `400` on invalid snapshots. |
| `backend/tests/test_repo_intel.py` | **New.** 27 tests. |
| `frontend/src/pages/RepoIntelligence.tsx` | **New.** Snapshot ingestion, changed-file selection, results panels. |
| `frontend/src/main.tsx` | Route `/repo-intel` and sidebar entry. |
| `docs/innovation/*` | Mission documentation. |

## Algorithm notes

- **Graph:** imports become edges only when they resolve inside the snapshot.
  `from pkg import sub` tries the package first and the submodule second; a bare
  `from . import x` expands to the submodule. Parent `__init__.py` files are included
  because importing them always executes. Tarjan is iterative to avoid recursion limits.
- **Impact:** reverse BFS from changed files; tests are files whose names/layout match
  common test conventions. Risk = breadth (4/module, cap 40) + direct dependents
  (2 each, cap 20) + missing/thin test penalty (25/10) + cycle penalty (15) + unknown
  changed paths (5 each, cap 10), capped at 100.
- **Architecture:** a module with fan-in ≥ 2 must not depend on a *more unstable* module
  by more than 0.2 (Martin's instability).
- **Debt:** `min(100, loc/12 + 1.5·complexity + 2.5·fan-in + 15·cycle + 20·duplicate)`.

## What is demonstrably real

- 27 new tests pass; the backend suite is **87 passed** (was 60).
- The endpoint returns a full report for a small repository over HTTP (test client).
- Traversal paths are rejected with 400.
- Cycles, orphans, layer violations and instability violations are detected on fixtures.
- The frontend page is wired into the router and sidebar; the frontend could not be
  built here because `frontend/node_modules` is not installed.

## Not implemented

I02, I05, I08, I07 and I11 are designs only. No LLM summary was added to the repo
intelligence endpoint on purpose: deterministic findings must stay separable.

## Verification limitation

`frontend/node_modules` is absent in this environment, so the TSX was not typechecked;
the backend is fully tested. Integration with a real git history (churn) was not
implemented.
