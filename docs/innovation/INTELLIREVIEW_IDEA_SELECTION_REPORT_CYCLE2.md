# IntelliReview — Idea Selection Report, Cycle 2

**Date:** 2026-12-09. Scoring per mission weights (Developer value 20% ·
Differentiation 20% · Feasibility 15% · AI/ML depth 15% · Practical usefulness
15% · Long-term potential 10% · Cost sustainability 5%), criteria 0–10.
Scores were assigned against the verified substrate (post-continuation),
not against a wishlist.

| Idea | DV | MD | TF | ML | PU | LT | CS | Weighted |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| C2-01 Onboarding brief | 9 | 7 | 9 | 5 | 9 | 8 | 10 | **7.95** |
| C2-02 Orphan classification | 7 | 7 | 9 | 4 | 8 | 7 | 10 | **7.15** |
| C2-03 API-surface detector | 8 | 8 | 7 | 6 | 9 | 8 | 9 | **7.75** |
| C2-04 Attack-surface map | 8 | 7 | 8 | 5 | 8 | 8 | 10 | **7.45** |
| C2-05 Reviewer routing | 7 | 8 | 8 | 5 | 7 | 8 | 9 | **7.25** |
| C2-06 Manifest hygiene | 7 | 6 | 8 | 3 | 8 | 7 | 10 | **6.65** |
| C2-07 Changelog draft | 6 | 5 | 9 | 3 | 7 | 6 | 10 | **6.15** |
| C2-08 Complexity evolution | 6 | 5 | 5 | 5 | 6 | 7 | 8 | 5.70 |
| C2-09 Issue clustering | 5 | 5 | 7 | 4 | 5 | 6 | 9 | 5.45 |
| C2-10 Stub docs | 5 | 4 | 8 | 3 | 5 | 6 | 10 | 5.30 |
| C2-11 Secret-history | 8 | 6 | 4 | 5 | 7 | 7 | 7 | 6.25* |
| C2-12 Defect prediction | 8 | 8 | 2 | 9 | 3 | 8 | 6 | 6.40* |
| C2-13 Embeddings/RAG | 7 | 7 | 4 | 9 | 6 | 8 | 4 | 6.65* |
| C2-14 Calibrated probs | 6 | 6 | 3 | 8 | 6 | 7 | 8 | 6.05* |

\* Asterisked ideas score mid-table but are **disqualified this cycle on data
grounds** (score ≠ readiness): C2-11 needs patch-history ingestion, C2-12
needs labelled outcomes, C2-13 needs a labelled retrieval set, C2-14 needs a
larger labelled corpus. Selecting any of them now would mean fabricating
their evaluation data. They remain catalogued with rationale.

## Selection (coherent theme: "understand the repo, then change it safely")

- **High — C2-01 Onboarding brief** (7.95): pure composition of existing
  graph/debt/symbol evidence; the front door for every other feature.
- **High — C2-03 API-surface detector** (7.75): AST signatures + graph callers;
  strongest "change safety" differentiator vs generic diff comments.
- **High — C2-04 Attack-surface map** (7.45): parser markers over the same
  snapshot; security lens on the brief's structure.
- **Medium — C2-02 Orphan classification** (7.15): ships *inside* the brief
  slice (same graph pass), upgrading cycle-1's generic orphan rows.
- **Medium — C2-05 Reviewer routing** (7.25): first feature consuming the
  continuation's git-history ingestion; labelled suggestion-only.
- **Experimental — C2-07 Changelog draft** (6.15) + **C2-06 Manifest hygiene**
  (6.65) both build; changelog is classified experimental (template-only,
  symbol extraction heuristic), manifest hygiene medium-small (explicitly
  not CVE). Portfolio = 3 high + 2 medium + 1 experimental with manifest
  hygiene as a bounded seventh (small, shares the snapshot substrate).

## Acceptance criteria (per selected idea)

- Brief/orphans: fixture snapshot yields correct entry points, cycle, hubs,
  test map; orphans classified with reasons; entry/test exemptions honoured.
- API surface: removed symbol / required-param / renamed-param fixtures are
  `breaking` with reasons; optional additions are not; callers listed from graph.
- Attack surface: fixture routes/sources/sinks surfaced with lines; JS limited
  to documented patterns.
- Routing: fixture author of changed files ranked first with counts; no
  changed paths → explicit empty suggestion, never fabricated names.
- Manifest: pinned/range/VCS/URL/duplicate fixtures classified; output header
  states "hygiene only, not CVE".
- Changelog: fixture diff entries traceable to files/symbols; unparseable
  diff → warn-style explicit empty draft (reusing Slice-A policy).
