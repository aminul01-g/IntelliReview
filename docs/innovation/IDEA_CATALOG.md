# Idea Catalog — IntelliReview

Fifteen differentiated ideas grounded in the actual repository: FastAPI + React/TS SPA,
hybrid deterministic scanners + LLM review, feedback-driven severity calibration,
custom YAML rules, project tenancy, API keys and Prometheus metrics.

---

### I01 · Repository Intelligence
**Problem.** Review sees one snippet at a time; nobody can tell what a change breaks across the repo, where the architecture is rotting, or which files carry the most debt.
**Users.** Developers, reviewers, tech leads, engineering managers.
**Solution.** Accept a whole-repository snapshot; build the internal import graph (Python AST, JS/TS imports); compute reverse-reachability change impact with affected tests and a factorised risk score; detect cycles, unstable dependencies, god modules, orphans and layer violations; score per-file technical debt with duplicate clustering.
**Difference.** Repo-wide, deterministic and explainable, with every number traceable to a factor; AI suggestions stay separate.
**Value.** Pre-merge risk awareness, onboarding, refactoring prioritisation.
**Feasibility.** High (implemented). **Tech.** Python stdlib, FastAPI, React. **Data.** Uploaded snapshot only. **Complexity.** L. **Cost.** CPU only.
**Risks.** Import heuristics miss dynamic imports; risk score is a heuristic, not a defect probability.
**Success measures.** Impact closure correct on fixtures; cycles found; debt hotspots stable and deterministic.
**Status.** Implemented in this mission (backend + UI page).

---

### I02 · Pull-Request Review Intelligence
**Problem.** The unit of work is a snippet, not a PR: no diff parsing, changed-file grouping, or summary of what the PR does.
**Users.** Reviewers and engineers using GitHub/GitLab.
**Solution.** Parse unified diffs, map changed hunks to files and functions, run the existing scanners only on changed lines, produce a PR summary (purpose, risk, test impact) and post it as one structured comment.
**Difference.** Change-scoped analysis with repo context rather than whole-file rescanning.
**Value.** Faster, less noisy reviews.
**Feasibility.** High. **Tech.** Unified-diff parser, existing analyzers, webhook/API key. **Data.** PR diff. **Complexity.** M-L. **Cost.** LLM calls optional.
**Risks.** Diff parsing edge cases (renames, binary files); comment noise.
**Success measures.** Changed-line findings match a manual diff fixture; no finding outside the diff.
**Status.** Not implemented; designed.

---

### I03 · Regression Risk Scoring
**Problem.** A review does not say whether a change is likely to break something.
**Users.** Reviewers, release managers.
**Solution.** Combine blast radius, test reachability, cycle involvement and historical churn into a 0–100 score with explicit factors and a recommended verification command.
**Difference.** Explains the score rather than emitting a probability.
**Value.** Focused testing before merge.
**Feasibility.** High. **Tech.** The graph from I01. **Data.** Repo snapshot (+ git history if available). **Complexity.** M. **Cost.** None.
**Risks.** Without coverage data, "affected tests" is import-based, not executed.
**Success measures.** On a fixture, a change to a leaf module raises more risk than a leaf change with no importers.
**Status.** Delivered as part of I01's impact module (not a separate endpoint).

---

### I04 · Architectural Fitness Functions
**Problem.** Layer rules live in reviewers' heads; violations slip in.
**Users.** Tech leads, architects.
**Solution.** Per-project declarative policies (allowed/forbidden layer imports, max fan-in, no cycles) evaluated on every snapshot, with pass/fail and a CI gate.
**Difference.** Executable architecture decisions instead of documentation.
**Value.** Prevents structural decay.
**Feasibility.** High. **Tech.** The graph from I01 + project config. **Data.** Policy file. **Complexity.** M. **Cost.** None.
**Risks.** Over-strict rules block legitimate work; needs waivers with reasons.
**Success measures.** A seeded violation fails the gate; a clean repo passes.
**Status.** Partially delivered in I01 (ad-hoc forbidden layers); not persisted per project.

---

### I05 · Security Dataflow Review
**Problem.** The security scanner is regex/AST-pattern based; it cannot see whether user input reaches a dangerous sink.
**Users.** Security reviewers, backend developers.
**Solution.** Lightweight intra-file taint tracking for Python: sources (request args, form, query, body, file uploads), sinks (SQL execution, subprocess, eval, file open, template render), sanitisers, and path reporting with line numbers.
**Difference.** Data-flow evidence with a path, not a warning on a keyword.
**Value.** Fewer false positives and real injection findings.
**Feasibility.** Medium. **Tech.** Python `ast`, symbol table, simple propagation. **Data.** Source code. **Complexity.** L. **Cost.** None.
**Risks.** High false negatives across functions without interprocedural analysis; must be labelled as a heuristic.
**Success measures.** On a labelled vulnerable/clean fixture set, report precision and recall honestly.
**Status.** Not implemented; designed.

---

### I06 · Technical Debt Trend Tracking
**Problem.** The debt score is computed once per snapshot and forgotten.
**Users.** Tech leads and managers.
**Solution.** Persist debt scores per project and snapshot, chart the trend, and flag files whose debt increased while churn also increased (hotspots).
**Difference.** Temporal, churn-aware debt rather than a one-off number.
**Value.** Where refactoring actually pays.
**Feasibility.** High. **Tech.** New table + migration, existing scoring. **Data.** Snapshots over time. **Complexity.** M. **Cost.** DB storage.
**Risks.** Needs Alembic migrations (absent in this repo); score drift if the scorer changes.
**Success measures.** Trend reflects seeded snapshots; scorer version stored with each row.
**Status.** Not implemented; designed.

---

### I07 · Codebase Knowledge Explorer
**Problem.** A new developer cannot ask "what does this module do and what depends on it?"
**Users.** New team members, reviewers.
**Solution.** A searchable module explorer backed by the graph and docstrings: per-module purpose, neighbours, dependents, entry points, and a generated onboarding order (topological layers). Optional LLM narrative clearly labelled.
**Difference.** Structure-first explanation with citations to files.
**Value.** Faster onboarding.
**Feasibility.** High. **Tech.** I01 graph + frontend tree/search. **Data.** Snapshot. **Complexity.** M. **Cost.** Low.
**Risks.** Generated prose can be wrong; every statement must link to a file.
**Success measures.** A user can reach a target module from the entry point in ≤3 clicks; every claim links to code.
**Status.** Not implemented; designed.

---

### I08 · Intelligent Test Generation
**Problem.** The most impacted modules are often the least tested.
**Users.** Developers.
**Solution.** Rank untested impacted modules, generate test skeletons that import the module, exercise each public function with fixtures derived from signatures, and clearly mark LLM-generated bodies for review.
**Difference.** Targets the change's blast radius instead of generating generic tests.
**Value.** Regression protection where it matters.
**Feasibility.** Medium-high. **Tech.** AST signature extraction, pytest template, optional LLM. **Data.** Snapshot. **Complexity.** M-L. **Cost.** Optional LLM.
**Risks.** Generated tests may assert nothing meaningful; must be reviewed.
**Success measures.** Generated skeletons collect and pass on a fixture module; coverage of the target functions is measurable.
**Status.** Not implemented; designed.

---

### I09 · Dependency Risk Analysis
**Problem.** Dependency manifests are not reviewed at all.
**Users.** Developers, security teams.
**Solution.** Parse `requirements.txt`, `package.json`, lockfiles; flag unpinned ranges, known-insecure versions via a local advisory DB, abandoned packages, and licence conflicts.
**Difference.** Deterministic supply-chain findings inside the same review workflow.
**Value.** Fewer vulnerable deployments.
**Feasibility.** High. **Tech.** Manifest parsers, offline advisory JSON. **Data.** Manifests + advisory feed. **Complexity.** M. **Cost.** Advisory updates.
**Risks.** Stale advisory data gives false confidence; must state its version/date.
**Success measures.** Known-insecure fixture versions are flagged with the advisory id.
**Status.** Not implemented; designed.

---

### I10 · Duplicate Code Clustering
**Problem.** Duplication detection is a line-window MD5, not clustered across files.
**Users.** Maintainers.
**Solution.** Fingerprint normalized function bodies, cluster near-duplicates by similarity, and report cross-file clusters with a refactoring hint.
**Difference.** Function-level clusters with names and locations instead of a percentage.
**Value.** Real refactoring targets.
**Feasibility.** High. **Tech.** AST normalization, hashing, MinHash. **Data.** Snapshot. **Complexity.** M. **Cost.** None.
**Risks.** False clusters from generated code; threshold tuning.
**Success measures.** Seeded duplicates are clustered; distinct functions are not.
**Status.** Not implemented; designed (basic duplication exists).

---

### I11 · Review Rules Learning Loop
**Problem.** Feedback adjusts severity, but there is no visibility into which rules are useful or what to change.
**Users.** Review leads, rule authors.
**Solution.** A rules-quality dashboard: acceptance rate, dismissal reasons, demotion history, suggested rule edits, and an evaluation of the calibration policy on stored feedback.
**Difference.** Makes the learning loop inspectable and auditable instead of automatic.
**Value.** Better rules over time, with human control.
**Feasibility.** High. **Tech.** Existing Feedback/PatternLearner + UI. **Data.** Feedback history. **Complexity.** M. **Cost.** None.
**Risks.** Sparse feedback makes rates noisy; needs confidence intervals.
**Success measures.** Rates shown with sample sizes and intervals; a rule can be traced from finding to feedback.
**Status.** Not implemented; designed.

---

### I12 · CI Quality Gate API
**Problem.** There is no machine-readable gate a CI system can enforce.
**Users.** Teams with CI.
**Solution.** `POST /gate/repo` returns pass/fail against thresholds (risk score, critical findings, cycles, debt delta) with an exit-code mapping and SARIF export.
**Difference.** A policy gate over the deterministic report, not an LLM opinion.
**Value.** Prevents regressions automatically.
**Feasibility.** High. **Tech.** I01 report + thresholds + SARIF. **Data.** Snapshot. **Complexity.** M. **Cost.** None.
**Risks.** Thresholds must be configurable per project; false blocking erodes trust.
**Success measures.** A seeded regression fails the gate; a clean snapshot passes; SARIF validates.
**Status.** Not implemented; designed.

---

### I13 · PR Auto-Documentation
**Problem.** Architecture decisions and change descriptions are written after the fact, if at all.
**Users.** Teams that must maintain docs.
**Solution.** From the diff and graph, draft a PR description (what changed, impacted modules, risk) and an ADR stub when a new module or dependency cycle appears.
**Difference.** Documentation derived from measured structure, clearly marked as a draft.
**Value.** Less doc drift.
**Feasibility.** High. **Tech.** Diff + graph + template/LLM. **Data.** PR diff. **Complexity.** M. **Cost.** Optional LLM.
**Risks.** Plausible but wrong prose; must be reviewed.
**Success measures.** Generated summary references only files in the diff.
**Status.** Not implemented; designed.

---

### I14 · Multi-Language AST Parity
**Problem.** The AST parsers exist but only tests use them; live analysis is regex-based for most languages.
**Users.** Polyglot teams.
**Solution.** Route each language through its parser where available, expose parser-backed metrics (functions, classes, complexity), and label the fallback languages honestly.
**Difference.** Removes a documented gap between claims and implementation.
**Value.** Accurate multi-language findings.
**Feasibility.** Medium-high. **Tech.** Existing parsers, `get_parser`. **Data.** Source. **Complexity.** M. **Cost.** None.
**Risks.** esprima dependency availability; parser/format differences.
**Success measures.** Same fixture yields the same issue count through the parser and the legacy path where both support it.
**Status.** Not implemented; designed.

---

### I15 · Developer Productivity Analytics
**Problem.** There is no view of review effort: findings per PR, acceptance, time to review, noise.
**Users.** Engineering managers.
**Solution.** Aggregate anonymised review metrics from stored analyses and feedback: acceptance rate by rule, findings per KLOC, review latency, noise ratio.
**Difference.** Metrics tied to actual review outcomes rather than commit counts.
**Value.** Evidence for process changes.
**Feasibility.** High. **Tech.** Existing tables + SQL aggregation. **Data.** Analysis/feedback history. **Complexity.** M. **Cost.** DB queries.
**Risks.** Metrics can be gamed and can incentivise wrong behaviour; must be team-level and privacy-aware.
**Success measures.** Dashboard reproduces stored aggregates; no individual ranking.
**Status.** Not implemented; designed.
