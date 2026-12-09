# IntelliReview — Discovery Delta Report (Innovation Cycle 2)

**Date:** 2026-12-09. **Baseline branch:** `mission/intellireview-continuation` @ `342d962`
(160 tests). This delta supplements — and does not replace —
`INTELLIREVIEW_DISCOVERY_REPORT.md` (cycle 1, 2026-12-08). Prior-cycle
implemented features are **not** re-proposed as new.

## Verified current state (re-checked this cycle)

| Capability | Status |
|---|---|
| Snippet review (deterministic AST/Python + heuristic + labelled demo/AI) | Implemented, tested |
| Repository intelligence (graph, impact, architecture, debt) | Implemented, tested |
| Dataflow verification intra-file + cross-file (Python), JS line-lite | Implemented, `evidence_strength` stamped (continuation) |
| Diff review (added-line attribution, block/warn/pass; unparseable → warn) | Implemented (continuation fix) |
| Knowledge explorer, AST test suggestions, CI gate, debt snapshots | Implemented (cycle 1) |
| Historical-finding (repeat) awareness with opt-in suppression | Implemented (roadmap slice F) |
| Git-history churn from pasted `git log --numstat` text | Implemented (continuation, N24 safe slice) |
| Baseline test/lint/build | 160 passed · ruff clean · frontend build OK · lint 0 errors/49 warnings |

## What the substrate now makes cheap (cycle-2 opportunity)

1. **Import graph + debt + symbols already computed** for every snapshot
   (`build_graph`, `analyze_repository`, explorer `extract_symbols`) — but no
   human-readable *brief* composes them for a newcomer, and orphan findings
   exist only as low-severity architecture rows, not a classified dead-code view.
2. **Git-history ingestion now exists** (continuation) — author-per-file data
   was the blocker for reviewer routing (N20); that blocker is gone.
3. **Diff parser now trustworthy** (unparseable inputs warn) — changelog
   drafting and API-surface detection can build on exact hunk/line data.
4. **Verifier + scanner markers exist per file** — an attack-surface view
   (routes, input sources, sinks) is a composition, not a new analyser.
5. **Manifest files are the blind spot:** snapshot ingest accepts `.json`
   (so `package.json` can arrive) but nothing interprets dependency
   manifests; `requirements.txt` cannot even be picked in the UI today.

## Verified gaps (this cycle's targets)

- No onboarding brief / structured repo summary for a first-time reader.
- Orphan modules reported only as generic `orphan_module` rows (entry-point
  heuristics exist in `architecture.py` but no probable-dead-code classification
  with evidence tiers).
- No API-surface (breaking-change) detection for library-style code.
- No dependency-manifest hygiene analysis (pinning, VCS/URL deps, duplicates).
- No entry-point/input attack-surface map.
- No reviewer suggestion from (now-available) author history.
- No changelog draft from a diff.

## Hypotheses carried into selection

H1: A deterministic, evidence-cited onboarding brief + orphan classification
beats LLM-generated repo summaries on trust (every line traceable to graph facts).
H2: Signature-level API-break detection on Python AST + caller impact from the
existing graph catches the changes semver users actually break.
H3: Author-history-based reviewer ranking, labelled as *suggestion with counts*,
is useful now that ingestion exists — without claiming assignment correctness.
