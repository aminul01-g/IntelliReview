# IntelliReview — Innovation Architecture, Cycle 2

**Date:** 2026-12-09. Logical components only — no new services, no new
dependencies, no DB schema changes. Every slice is a pure function over the
existing snapshot/diff/log substrates plus a thin authenticated endpoint,
matching `backend/repo_intel/` conventions.

## Slices and data flow

### S1 Repository brief + orphan classification (C2-01/C2-02)
`backend/repo_intel/onboarding.py::analyze_onboarding(files)`
→ `build_graph` (fan-in/out, importers, cycles) + `analyze_repository`
(debt hotspots, unresolved) + explorer symbol outlines (public symbols/file).
Output: `entryPoints[]` (entry-named OR `__main__`/main-guard OR zero-importer
files with `if __name__` — each with `reasons[]`), `modules[]` (top-level dir
groups with counts), `hubs[]` (top fan-in), `cycles[]`, `debtHotspots[]`,
`testMap[]` (test file → modules it imports), `orphanCandidates[]`
(zero-importer, non-entry, non-test, non-`__init__`, with evidence + the
caveat "may be framework-discovered"), `summary{}`.
Endpoint: `POST /repo-intel/onboarding-brief {files}`.

### S2 API-surface detector (C2-03)
`backend/repo_intel/api_surface.py::compare_api_surface(path, before, after, files?)`
Python AST only: public top-level functions/classes + public methods
(name not `_`-prefixed; `self/cls` excluded from params). Signature =
ordered params with kind (posonly/posor-kw/kwonly/vararg/kwarg) + has-default.
Classification per symbol: `removed` (breaking), `added` (non-breaking),
`changed` with reasons subset of {`param-removed`, `param-renamed` (same
position, different name, both positional-or-keyword — breaking for kw callers,
labelled as such), `param-reordered`, `required-param-added` (breaking),
`optional-param-added`, `param-kind-changed`, `default-removed` (now required),
`became-private`}. Callers: files in the optional after-snapshot importing
this module (existing graph), listed per breaking change.
Endpoint: `POST /repo-intel/api-surface {path, before, after, files?}`.
Unparseable before/after → per-side `parseError` reported, not a silent pass.
JS: explicitly out of scope (labelled in response `supportedLanguages:["python"]`).

### S3 Attack-surface map (C2-04)
`backend/repo_intel/attack_surface.py::analyze_attack_surface(files)`
Per file: route decorators (Python AST: decorators whose attr/name ∈
{get,post,put,patch,delete,route,websocket} on any object; JS: `app.<verb>(`
/ `router.<verb>(` regex), input sources (AST names/attrs: `input`,
`request.*`, `sys.argv`, `os.environ`/`environ`, `flask.request` patterns;
JS: `req.body/query/params`, `process.argv`), plus scanner sink CWEs reusing
`SecurityScanner` types present in the file. Lines from AST nodes. Output
grouped by file with `entryKinds` counts. Labelled heuristic markers.
Endpoint: `POST /repo-intel/attack-surface {files}`.

### S4 Reviewer routing (C2-05)
`backend/repo_intel/git_history.py::suggest_reviewers(log_text, changed_paths, files?)`
Reuses `_parse_commits`. Score per author = commits touching changed files
(primary) + commits touching direct importers of changed files ×0.5 weight
in a separate `neighbourCommits` field (shown, not hidden in the score).
Output ranked authors with counts + `changedPaths` echoed + `unknownChanged`.
Empty changed_paths → empty suggestions with explanatory note.
Endpoint: `POST /repo-intel/reviewer-suggestions {log, files?, changed_paths}`.

### S5 Manifest hygiene (C2-06)
`backend/repo_intel/manifests.py::analyze_manifest(filename, content)`
`requirements.txt`: per-line parse (name, extras, specifier class:
pinned `==`, range, unpinned, VCS (`git+`/direct URL), editable `-e`,
duplicate detection normalised-case). `package.json`: dependencies +
devDependencies, specifier class (exact / ^ / ~ / * / url / file:). Output
counts + findings[] with lines; header field `scope: "hygiene-only-not-cve"`.
Endpoint: `POST /repo-intel/manifest` (pasted text; UI paste avoids the
`.txt` file-picker gap honestly rather than pretending upload works).

### S6 Changelog draft (C2-07, experimental)
`backend/repo_intel/changelog.py::draft_changelog(diff_text)`
Reuses `parse_unified_diff`: per file (Added/Changed/Removed/Renamed),
entries from added/removed lines matching `^(async )?def NAME`,
`^class NAME`, JS `function NAME`/`class NAME` — each entry cites file +
new-file line. Unparseable/empty handled like Slice-A policy
(`unparseable` true → explicit note, no invented entries).
Endpoint: `POST /repo-intel/changelog {diff}` → rendered markdown string + entries[].

## Frontend

New compact sections in `RepoIntelligence.tsx` following the existing
`sectionCall` pattern: Onboarding brief (uses snapshot), Attack surface
(uses snapshot), API surface (before/after textareas + snapshot callers),
Git-history becomes also Reviewer suggestions (reuses log textarea +
checked-as-changed snapshot files), Manifest hygiene (filename+textarea),
Changelog (reuses diff textarea). Every button disabled without required
input; empty results render explicit empty-state text (continuation lesson).

## Security boundaries / failure handling

All endpoints authenticated + rate-limited like siblings; inputs bounded by
existing schemas (files ≤60 × 400 KB; text ≤1 MB; manifest ≤100 KB; before/
after ≤400 KB each). No execution, no extraction, no network. Parse failures
are reported in-band (`parseError`, `skippedPaths`, `unparseable`), never as
fake empty success. No DB changes → no migration risk.

## Testing strategy

Unit fixtures per module (entry/orphan classification, signature breaks,
route/source markers, routing ranks, manifest classes, changelog tracing)
+ endpoint auth/smoke tests. Live phase: run built SPA + backend, exercise
journeys in a real browser if tooling connects, fix in-loop, re-verify.
