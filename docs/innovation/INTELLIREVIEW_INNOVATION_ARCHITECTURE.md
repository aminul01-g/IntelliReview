# IntelliReview Innovation Architecture — Next-Generation Slices

**Date:** 2026-12-08. Companion to the prior `docs/engineering/TARGET_ARCHITECTURE.md` (finding contract, language matrix). This document covers only what this mission changed or added; the modular-monolith decision stands (no microservices, no new datastores, no new Python/JS dependencies).

## 1. Logical components (mapped to code)

| Logical component | Implementation |
|---|---|
| Source ingestion | Snapshot upload/paste (`RepoFile` bounded: 60 files, 400 KB/file, 2 MB total); unified-diff paste (`RepoDiffReviewRequest`, ≤1 MB) |
| Repository indexing | `repo_intel/graph.py` — Python `ast` + JS regex import resolution; traversal/binary/duplicate rejection |
| Language detection | `SourceFile.language` by suffix; scanner dispatch by requested language with per-language pattern tables |
| AST & parser engine | Python `ast` (scanner tier + verifier + explorer + test-suggest); esprima syntax tier for plain JS (pre-existing) |
| Static analysis engine | `analyzer/detectors/scanners.py` (pre-existing, unchanged this mission) |
| Security analysis engine | Scanner + **new** `analyzer/detectors/verification.py` |
| Repository context engine | `repo_intel/service.analyze_repository` → impact/architecture/debt (pre-existing) |
| Dependency graph | `DependencyGraph` (pre-existing); neighbours exposed via explorer |
| Retrieval & search | **new** `repo_intel/explorer.py` — lexical token scoring over symbols/files (no embeddings; see §5) |
| AI reasoning engine | Pre-existing LLM agents (demo-labelled without keys); **not** used by any new slice |
| Finding verification engine | **new** `verification.py` (Slice A) |
| Risk assessment | Pre-existing impact risk + **new** diff verdict & gate policy (`diff_intel.py`, `gate.py`) |
| Recommendation engine | Pre-existing suggestions/auto-fix (unchanged); **new** deterministic test skeletons (`test_suggest.py`) |
| Persistence | SQLAlchemy; **new** `RepoSnapshot` table (additive, `create_all`-compatible) |
| Developer interface | `RepoIntelligence.tsx` new sections; `SuggestionCard` verification badge |
| Evaluation & observability | `evaluation/evaluate.py` (corrected labels), **new** `evaluation/evaluate_verification.py`; Prometheus instrumentation pre-existing |

## 2. Data flows

**Snippet review with verification (Slice A).** `POST /review/analyze` → scanners → `normalize_finding` → `dedupe_findings` → **`verify_findings(code, lang, findings)`** → per-user calibration → persisted `issues` JSON (now including optional `verification`) → `Issue` schema → `SuggestionCard` badge. Verifier only *adds* a field; it never removes, re-severities, or reorders findings, and it is wrapped so its failures degrade to `unknown` verdicts, never 500s. Standalone `POST /review/verify` runs scanner+verifier with no LLM and no persistence (CI/evaluation-friendly).

Verification method, honestly bounded: Python — intra-file AST taint (function parameters + `input()`/request/environ/`sys.argv` sources propagate through assignments to a fixpoint; recognised sanitiser calls prune subtrees; sink matched by CWE at the finding line). JavaScript — line-oriented approximation (parameter names from declarations, assignment taint by identifier mention, sanitiser-name detection). Verdicts: `confirmed | sanitized | unconfirmed | unknown`, each with confidence, a human explanation, and an evidence chain. Only CWE-89/78/95/79/502 are enriched; other findings carry no `verification` key rather than a meaningless stamp.

**Diff review (Slice B).** `POST /repo-intel/diff-review {diff, files?}` → `parse_unified_diff` (git headers, hunks, added-line→new-line-number map; invalid paths collected in `skippedPaths`) → per file: snapshot present *and covering the added lines* → scan snapshot, keep findings on added lines; otherwise scan hunk reconstructions (removed/context handling documented) → `verify_findings` → if files supplied, `analyze_repository` impact over diff-changed paths → deterministic verdict: `block` on critical/high added-line findings or high risk band, `warn` on medium/high-risk-band, else `pass`, with reasons. Deleted files produce no findings. The lagging-snapshot fallback was added after live testing caught a false pass (see implementation report).

**Explorer & test suggestions (Slice C).** `POST /repo-intel/explore {files, query?, path?, limit}` → symbol extraction (`ast` for Python incl. methods/docstrings; regex-lite for JS/TS) → token scoring (exact name 10 · name tokens 6/token · docstring ≤6 · path tokens 1/token for symbols; path/content frequency for files), every hit returns its `matchedOn` factors → optional neighbour lookup on the built graph. `POST /repo-intel/test-suggestions {files, path}` → per-symbol skeletons (Python pytest-shaped with `Mock()`/value placeholders inferred from parameter names; JS Jest-shaped) with TODOs; response includes a suggested filename, rationale per suggestion, and explicit "review required" notes. Nothing is written anywhere.

**Gate & trend (Slice D).** `POST /repo-intel/gate {files, changed_paths, diff?, thresholds?}` → `analyze_repository` (+ `analyze_diff` when a diff is supplied) → `evaluate_gate` policy checks (risk, cycles, average debt, high architecture findings, critical/high added-line findings) → `{gate: {passed, verdict, checks[], thresholdsUsed}}`, always HTTP 200 when the gate ran (pipelines branch on `passed`). `POST/GET/DELETE /repo-intel/snapshots` persist/retrieve/list owner-scoped `RepoSnapshot` rows (headline metrics + full report JSON); listing is chronological with per-snapshot deltas vs its predecessor.

## 3. API & schema changes

New routes (all JWT/API-key, analysis rate limit): `POST /review/verify`, `POST /repo-intel/{diff-review,explore,test-suggestions,gate}`, `POST/GET/DELETE /repo-intel/snapshots`. `Issue` gains optional `verification`. New request schemas are bounded (`RepoDiffReviewRequest`, `RepoExploreRequest`, `TestSuggestionsRequest`, `GateEvaluateRequest`/`GateThresholds`, `RepoSnapshotCreate`). No existing route signatures changed; `GET /history` payloads now may include `verification` inside stored issues (additive).

## 4. Database changes

One additive table `repo_snapshots` (`models.RepoSnapshot`): owner FK (cascade), optional project FK (set-null), label, headline metrics (`file_count`, `average_debt`, `risk_score`, `cycles`), full report JSON, `created_at`. No Alembic exists in this project; `create_all` creates the missing table on startup in both SQLite and Postgres without touching existing tables. Rollback = drop the table; no other data is affected.

## 5. AI/ML components — what was deliberately *not* built

No embeddings/vector store: there is no labelled retrieval set to evaluate embedding quality against, and lexical scoring is fully explainable per hit (the `matchedOn` factors). No predictive model: no labelled defect outcomes exist to train/validate one honestly. No new LLM calls: every new slice is deterministic, so the demo-mode behaviour (no key → labelled demo AI findings) is unchanged and the new features work identically with or without provider keys. The one research artefact is the verification-effectiveness *study* (evaluation/), which measures a deterministic component rather than training a model.

## 6. Security boundaries

Submitted code is parsed, never executed (unchanged). Diff paths pass the same `normalize_repo_path` traversal rejection as snapshot paths; offending paths are reported in `skippedPaths`, never followed. Snapshot/diff size caps enforced at schema + service layers. Snapshot persistence is owner-scoped on every route (list filters by `user_id`; delete is a scoped `DELETE`, so cross-user deletes affect zero rows). Test suggestions are inert text returned to the caller — no write path exists. `.dockerignore` now excludes `.env` (was copied into the image by `COPY . .` if present locally) — pre-existing gap fixed this mission.

## 7. Failure handling

Verifier: per-finding isolation; internal errors → `unknown` verdict (analysis never fails because of verification). Diff parser: malformed input → empty report (documented; verdict `pass` with zero files changed — a known semantic wart, see limitations). Explorer/suggest/gate: invalid snapshot/path → 400 with the service's message; unknown file for suggestions → 400. Gate: policy failure is data (`passed:false`), not an HTTP error, by design.

## 8. Testing strategy (as executed)

Unit: verifier (12), diff parser/attribution (7), explorer (5), test-suggest (4), gate+snapshots+endpoint contracts (8) — fixtures are small inline sources; corpus evaluation separately in `evaluation/`. Integration: route tests assert auth (401), pipeline enrichment end-to-end (analyze → verification present), snapshot tenancy (cross-user list empty, cross-user delete no-op). Live: browser journeys A–G against the running app (see `LIVE_USER_TESTING_REPORT.md`); two bugs found live were fixed with regression tests.

## 9. Known residual risks

JS verification is a line-oriented approximation (confidence capped, method labelled). Python taint is intra-file/intra-function with no alias or interprocedural reasoning — `unknown` is the honest output for untraceable sinks. Diff hunk scanning (no-snapshot mode) blanks removed lines, so multi-line patterns spanning context may be missed. Lexical search will under-retrieve synonyms ("fetch user" vs `get_account`). `create_all` remains the migration story; a future Alembic adoption must baseline the current schema first.
