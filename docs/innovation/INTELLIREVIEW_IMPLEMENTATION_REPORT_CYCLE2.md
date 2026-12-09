# IntelliReview — Implementation Report, Innovation Cycle 2

**Date:** 2026-12-09 · **Branch:** `mission/intellireview-innovation2` · **HEAD:** `29139be` + docs commits
**Theme:** understand the repository, then change it safely — six deterministic
slices over the existing graph/AST/diff/git-history substrates. No new
dependencies, no DB schema changes, no LLM involvement in any new slice.

| Slice | Module | Endpoint | Frontend |
|---|---|---|---|
| C2-01 Onboarding brief | `backend/repo_intel/onboarding.py` | `POST /repo-intel/onboarding-brief` | Onboarding brief panel |
| C2-02 Orphan classification | (inside onboarding) | (same) | "Probable orphans" in brief |
| C2-03 API-surface detector | `backend/repo_intel/api_surface.py` | `POST /repo-intel/api-surface` | API surface panel (before/after) |
| C2-04 Attack-surface map | `backend/repo_intel/attack_surface.py` | `POST /repo-intel/attack-surface` | Attack surface panel |
| C2-05 Reviewer routing | `git_history.py::suggest_reviewers` | `POST /repo-intel/reviewer-suggestions` | Button in git-history panel |
| C2-06 Manifest hygiene | `backend/repo_intel/manifests.py` | `POST /repo-intel/manifest` | Manifest panel (`requirements.txt`/`package.json`) |
| C2-07 Changelog draft | `backend/repo_intel/changelog.py` | `POST /repo-intel/changelog` | Button in diff panel |

## Behaviour contracts (verified by tests)

- **Brief:** entry points = entry-named / `__main__` / `__main__`-guard files
  with reasons; hubs = top fan-in; test map from `is_test_path`; probable
  orphans = zero-importer non-entry non-test non-`__init__` files, always
  with the framework-discovery caveat. Every number derives from
  `build_graph`/`analyze_debt`/symbols.
- **API surface:** public Python symbols only; breaking = removed symbol,
  removed/renamed/reordered positional param, required param added, default
  lost, kind changed. Callers = snapshot importers of the module (graph).
  Parse errors reported in-band; JS explicitly unsupported.
- **Attack surface:** route decorators/calls, entry input reads
  (`request.*`, `sys.argv`, environ, `input()`, JS `req.*`), scanner sink
  CWEs per file — all with lines; labelled heuristic markers.
- **Reviewers:** ranked by commits touching changed files; neighbour-importer
  commits shown separately; empty changes → explicit explanatory empty state.
- **Manifests:** pip specifier classes (pinned/range/unpinned/VCS-URL) +
  duplicates + editables; npm exact/caret/tilde/range; `scope:
  hygiene-only-not-cve` in every response. Direct-URL/VCS lines handled
  before name parsing.
- **Changelog:** entries traceable to hunks (file + symbol + line);
  unparseable input → `unparseable: true` + explicit empty draft (continuation
  Slice-A policy), never invented entries.

## Bugs found during implementation (fixed + regression-tested)

1. **Manifest name regex** captured only the first character of each package
   name (ordered-alternation bug), misclassifying every pinned requirement
   as `range`. Fixed by restructuring the regex; test asserts exact class
   counts. This is the class of bug the fixture tests exist to catch.
2. Ruff SIM/FURB findings in new modules — fixed (combined conditions,
   `removeprefix`, import sort) rather than suppressed.

## Testing

- `backend/tests/test_innovation_cycle2.py` — 11 tests: brief/orphan
  classification, API classification + callers + parse errors, attack
  markers, routing ranks + empty state, manifest classes/duplicates,
  changelog tracing + garbage handling, endpoint auth + smoke for all six.
- Full suite: **171 passed** (160 baseline + 11). Ruff clean.
  Frontend build OK; lint 0 errors / 49 warnings (baseline unchanged).
- Live browser journeys: see `LIVE_USER_TESTING_REPORT_CYCLE2.md`.
