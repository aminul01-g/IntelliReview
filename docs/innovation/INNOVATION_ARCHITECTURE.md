# Innovation Architecture — IntelliReview

Designs for the six selected ideas. **Only I01 is implemented**; the rest are plans.

## I01 · Repository Intelligence (implemented)

### Feature requirements
- FR1: accept a repository snapshot (path + content per file) with strict path validation: relative only, no `..`, no absolute paths, bounded count/size.
- FR2: build an internal import graph for Python (AST, absolute and relative imports, package `__init__` parents) and JS/TS (relative imports with extension/index resolution); record unresolved external imports.
- FR3: change-impact analysis: reverse-reachability closure, impacted tests, direct/transitive dependents, and a 0–100 risk score with explicit factors.
- FR4: architecture findings: cycles, unstable dependencies (Martin's instability), god modules, orphan modules, optional forbidden layer boundaries.
- FR5: per-file technical debt with size, decision complexity, fan-in, cycle and duplication factors.
- FR6: the analysis is deterministic; identical snapshots produce identical reports.
- FR7: findings are returned in a typed JSON contract and rendered in the SPA.

### User stories
- As a reviewer, I want to know which modules and tests a change could break.
- As a tech lead, I want architecture smells ranked by severity.
- As a maintainer, I want the files with the highest debt first.
- As a developer, I want every score to show its factors so I can argue with it.

### Workflow
1. User selects a folder/files (or loads the sample) on the Repo Intelligence page.
2. Optionally ticks changed files and sets a forbidden layer boundary.
3. `POST /repo-intel/analyze` validates, builds the graph and runs the analyses.
4. The page shows summary cards, the risk gauge with factors, impacted modules/tests, architecture findings by severity, debt hotspots and unresolved imports.

### System architecture
```
frontend RepoIntelligence.tsx
        │  POST /api/v1/repo-intel/analyze  (JWT)
        ▼
backend/api/routes.py  analyze_repository_snapshot
        ▼
backend/repo_intel/service.py  analyze_repository
   ├── graph.py         build_graph, DependencyGraph (Tarjan, reverse reachability)
   ├── impact.py        analyze_impact → ImpactReport (risk factors)
   ├── architecture.py  analyze_architecture → findings
   └── debt.py          analyze_debt → DebtReport
```
No database, no LLM, no network: the endpoint is pure computation over the uploaded snapshot.

### Database changes
None.

### API changes
`POST /repo-intel/analyze` (authenticated, rate-limited) with
`RepoAnalyzeRequest {files[], changed_paths[], forbidden_layers[]}` and
`RepoAnalyzeResponse {summary, impact, architecture[], debt, unresolvedImports}`.
`400` for unsafe paths or invalid snapshots, `401` unauthenticated, `429` rate-limited.

### Frontend changes
- New page `frontend/src/pages/RepoIntelligence.tsx`.
- Route `/repo-intel` and sidebar entry in `frontend/src/main.tsx`.
- Folder/file ingestion, changed-file checkboxes, optional layer boundary, results panels.

### AI/ML components
Deterministic program analysis: AST parsing, graph algorithms (Tarjan SCC, BFS),
information-theoretic heuristics (Martin instability), and rule-based scoring. No model
was introduced because none was justified.

### External dependencies
None.

### Security requirements
- Path normalisation rejects traversal and absolute paths (tested).
- File/count/size caps (60 files, 400 KB each, 2 MB total) and binary content rejection.
- Auth required; rate limited; no file is written to disk.
- No code is executed from the snapshot.

### Testing strategy
27 tests: path safety, Python/JS resolution, relative imports, unresolved externals,
duplicate paths, cycles, impact closure and risk, unknown changed paths, architecture
findings, layer violations, stability violations, duplication/debt, service validation,
and four API contract tests (401, 200, 400 traversal).

### Acceptance criteria
- Impact closure matches a hand-computed fixture.
- Cyclic components are found exactly.
- Every debt score lists its factors.
- Traversal paths are rejected with 400.
- Repeated runs are identical.

### Failure scenarios
| Scenario | Behaviour |
|---|---|
| Empty snapshot | 400 "at least one file is required" |
| >60 files or >2 MB | 400 |
| Binary content | 400 |
| Path with `..` | 400 |
| Python syntax error | File contributes no imports; still counted for debt |
| Deep graph | Iterative Tarjan (no recursion limit) |
| Unresolvable imports | Reported, not fatal |

---

## I02 · PR Review Intelligence (designed)
- **Design:** unified-diff parser → changed files/hunks/lines; run scanners on changed lines with surrounding context; map changed files into the I01 graph; produce one summary comment (purpose, risk, affected tests) plus inline findings.
- **API:** `POST /review/pull-request` with a diff and optional file contents; webhook integration later.
- **Acceptance:** no finding outside the diff; risk uses the same factor vocabulary as I01.

## I05 · Security Dataflow Review (designed)
- **Design:** Python AST pass with intra-procedural taint: source patterns (`request.*`, `Form`, `Query`, `Body`, `UploadFile`, `sys.argv`), sanitisers (`int()`, parameterised queries, `html.escape`), sinks (`execute`, `subprocess`, `eval`, `open`, `render_template`). Emit path with line numbers and a confidence label.
- **Honesty:** it is a heuristic with false negatives; never presented as a proof.
- **Acceptance:** measured precision/recall on a labelled fixture set, not "passes tests".

## I08 · Test Generation (designed)
- Rank untested impacted modules; extract signatures; emit pytest skeletons with imports and fixtures; LLM body generation is optional and marked `generated`. **Acceptance:** skeletons collect and pass; no test is claimed meaningful without review.

## I07 · Knowledge Explorer (designed)
- Module search over the I01 graph; per-module neighbours, dependents, entry points; onboarding order from topological layers. Every narrative claim links to a file. **Acceptance:** all claims sourced.

## I11 · Rules Learning Loop (designed, experiment)
- Aggregate feedback per rule with confidence intervals; show demotion history; evaluate the calibration policy on held-out feedback (does demotion reduce accepted false positives without hiding true positives?). **Acceptance:** an evaluation report with baselines and limitations, not just a dashboard.
