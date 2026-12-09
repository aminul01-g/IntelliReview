# IntelliReview Idea Selection Report

**Date:** 2026-12-08 · **Method:** `score = 0.20·UV + 0.20·MD + 0.15·TF + 0.15·AID + 0.15·PU + 0.10·LTP + 0.05·COS`, each criterion 0–10 (UV developer value · MD differentiation · TF feasibility · AID AI/ML depth · PU practical usefulness · LTP long-term potential · COS cost sustainability). Scores were assigned from the catalog evidence before implementation choices were locked; the weighted totals below are computed from those inputs, not tuned afterwards. They remain *assessments*, not measurements — the implemented slices then had to pass tests and live journeys regardless of score.

## Full scoring table (32 ideas)

| Idea | UV | MD | TF | AID | PU | LTP | COS | Weighted |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| I01 Repository Intelligence | 9 | 8 | 10 | 7 | 9 | 9 | 9 | **8.65** |
| I05 Security Dataflow Review | 9 | 8 | 7 | 9 | 8 | 9 | 8 | **8.30** |
| I02 PR/Diff Review Intelligence | 9 | 7 | 9 | 7 | 9 | 8 | 9 | **8.20** |
| I07 Knowledge Explorer | 8 | 7 | 9 | 6 | 8 | 8 | 9 | **7.70** |
| I11 Verification effectiveness study | 7 | 8 | 8 | 9 | 6 | 8 | 8 | **7.65** |
| N28 Cross-file taint | 9 | 8 | 4 | 9 | 7 | 9 | 5 | **7.55** |
| N19 Historical-finding awareness | 8 | 7 | 8 | 5 | 8 | 8 | 9 | **7.40** |
| I03 Regression-risk scoring | 8 | 6 | 10 | 5 | 8 | 7 | 9 | **7.40** |
| N21 Evidence panel | 8 | 7 | 9 | 4 | 8 | 7 | 9 | **7.30** |
| I08 Test Generation | 8 | 6 | 8 | 6 | 8 | 7 | 8 | **7.20** |
| N31 Calibrated confidence | 7 | 7 | 7 | 8 | 6 | 8 | 7 | **7.10** |
| N25 Verified-only patches | 7 | 7 | 8 | 6 | 7 | 8 | 7 | **7.10** |
| N18 API-surface change detector | 7 | 7 | 7 | 6 | 7 | 8 | 8 | **7.00** |
| I04 Architectural fitness functions | 7 | 7 | 7 | 5 | 7 | 8 | 8 | **6.85** |
| N30 Attack-surface map | 7 | 7 | 6 | 7 | 6 | 8 | 7 | **6.80** |
| N16 Onboarding brief | 7 | 6 | 9 | 4 | 7 | 7 | 9 | **6.75** |
| I12 CI Quality Gate | 7 | 6 | 9 | 3 | 8 | 7 | 9 | **6.75** |
| N24 Git-history ingestion | 7 | 7 | 5 | 6 | 7 | 9 | 6 | **6.70** |
| I06 Debt trend tracking | 7 | 6 | 8 | 4 | 7 | 8 | 9 | **6.70** |
| N29 Secret-history scanner | 7 | 7 | 5 | 6 | 7 | 8 | 7 | **6.65** |
| N23 Defect prediction (ML) | 7 | 8 | 2 | 9 | 5 | 9 | 4 | **6.50** |
| N32 Duplicate-issue clustering | 6 | 6 | 8 | 5 | 7 | 6 | 9 | **6.45** |
| N17 Dead-code hunter | 6 | 6 | 8 | 5 | 6 | 7 | 9 | **6.40** |
| I10 Duplicate code clustering | 6 | 5 | 9 | 6 | 6 | 6 | 9 | **6.40** |
| I13 PR auto-documentation | 6 | 5 | 8 | 5 | 6 | 7 | 8 | **6.15** |
| I14 Multi-language AST parity | 6 | 6 | 4 | 7 | 6 | 8 | 5 | **6.00** |
| N26 Docs from outline | 6 | 5 | 9 | 3 | 6 | 6 | 9 | **5.95** |
| I09 Dependency-risk analysis | 7 | 5 | 7 | 3 | 7 | 6 | 8 | **5.95** |
| N22 Complexity evolution | 6 | 5 | 8 | 3 | 6 | 7 | 9 | **5.90** |
| N20 Reviewer routing | 6 | 6 | 4 | 5 | 6 | 7 | 7 | **5.70** |
| N27 Dependency-upgrade analysis | 6 | 5 | 7 | 3 | 6 | 6 | 7 | **5.55** |
| I15 Productivity analytics | 5 | 4 | 7 | 3 | 4 | 5 | 8 | **4.80** |

## Selected portfolio (3 high + 2 medium + 1 experimental)

### High priority
1. **I05 Security Dataflow Review (8.30)** — attacks the best-documented pain (FP triage cost) with deterministic evidence; builds directly on the existing scanner. Hardest of the three (TF 7): real AST taint work.
2. **I02 PR/Diff Review Intelligence (8.20)** — added-line attribution + verdict; reuses scanner, verifier and graph. Turns IntelliReview from snippet tool into a change tool.
3. **I07 Knowledge Explorer (7.70)** — makes the existing graph *navigable* (search + neighbours + outline); near-zero marginal cost, high daily value.

### Medium priority
4. **I08 Test Generation (7.20)** — AST-grounded skeletons; deliberately scoped to suggestions (no auto-apply, no LLM hallucinated APIs).
5. **I12 CI Quality Gate + I06 Debt Trend (6.75 / 6.70, one delivery slice)** — a policy layer and a persistence layer over the same deterministic metrics; individually thin, together they make the metrics *actionable over time* (gate now, trend as evidence it matters).

### Ambitious experimental
6. **I11 Verification effectiveness study (7.65)** — not a feature slot but the *measurement* of I05: labelled corpus, agreement, FP-proxy share, latency. Ranked above the mediums on score; classified experimental because its job is to test a hypothesis (does flow verification separate signal from pattern noise?), and its results gate any future severity policy (N31/N25).

I01 (8.65) is excluded from *new* selection because it is already implemented; the portfolio extends it rather than duplicating it.

## Why strong alternatives were deferred

- **N28 Cross-file taint (7.55):** highest long-term security value, but TF=4 — interprocedural summaries done hastily produce confident nonsense. Correct sequencing: ship intra-file (I05), measure, then extend with call-graph summaries as its own mission.
- **N19 Historical-finding awareness (7.40):** genuinely valuable; deferred because suppression semantics under line drift need a careful design + user control (never silently hide). Next recommended slice.
- **N21 Evidence panel (7.30):** largely *delivered incidentally* by I05's badge+explanation in the existing card; a dedicated panel remains a UI follow-up.
- **N31/N25 (7.10):** both depend on I05 verdicts *and* on I11-style calibration data before they can be honest. Sequenced after the study.
- **N23 Defect prediction (6.50):** TF=2 is disqualifying today — no labelled outcome data exists. Selecting it would have meant fabricating a dataset. Revisit after N24 + I06 history accumulate.
- **I14 AST parity (6.00), I13 (6.15), I15 (4.80):** heavy deps / LLM-quality needs / vanity-metric risk respectively.

## Coherence check

Every selected item consumes the same two substrates — the finding contract and the repo graph — and each output feeds the next: scanner → verifier (I05) → diff attribution uses verifier verdicts (I02) → gate consumes diff+repo verdicts (I12) → explorer/test-suggestions make the graph usable (I07/I08) → snapshots persist the metrics the gate polices (I06) → I11 measures the load-bearing assumption. No new services, no new heavy dependencies, no paid APIs.

## Acceptance criteria (applied per slice)

Unit tests for the deterministic core; endpoint contract tests (auth, validation, tenancy); live UI journeys for each user-visible feature; evaluation corpus regenerated from executed runs. All were executed — see implementation, evaluation and live-testing reports.
