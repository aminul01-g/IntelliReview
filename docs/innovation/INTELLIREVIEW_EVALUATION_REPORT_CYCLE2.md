# IntelliReview — Evaluation Report, Cycle 2

**Date:** 2026-12-09. This cycle adds deterministic features; the evaluation
question is therefore *correctness on fixtures + live behaviour*, not ML
accuracy. No predictive/ML claims are made for any cycle-2 slice.

## Automated results (re-run this cycle)

| Check | Result |
|---|---|
| `pytest backend/tests -q` | **171 passed** (160 baseline + 11 cycle-2) |
| `ruff check backend evaluation` | clean |
| `evaluation/evaluate.py` | deterministic/heuristic P=R=F1=1.0 on the 10-case smoke corpus (unchanged corpora; still a smoke corpus, not a benchmark) |
| `evaluation/evaluate_verification.py` | agreement 1.0 (11 checks); per-strength grouping from continuation unchanged |
| Frontend `npm run build` | OK (pre-existing chunk-size warning) |
| Frontend `npm run lint` | 0 errors, 49 warnings (baseline unchanged) |

## Per-slice correctness evidence

| Slice | Evidence |
|---|---|
| Onboarding/orphans | Fixture: `main.py` entry (name + guard + symbol), cycle detected, config hub fan-in ≥2, test map, orphans == {legacy.py} exactly with exemptions honoured |
| API surface | Fixture: removed→breaking, optional-add→non-breaking, required-add+removed param→breaking; callers from graph; broken input → in-band parse error |
| Attack surface | Fixture: Flask `POST` route + `request.form`, JS `app.get` + `req.params` surfaced with lines |
| Reviewer routing | Fixture author ranked first with counts; empty changes → explicit note, no fabricated names |
| Manifests | Fixture class counts exact (pinned/range/unpinned/VCS); duplicates + editables flagged. **No CVE claim anywhere** |
| Changelog | Fixture added/removed symbols traced to file+line; garbage → `unparseable` explicit empty draft |

## Live evaluation

Real-browser journeys (Chrome/CDP against the running app): register,
Monaco review (CWE-89 rendered), sample repo analysis, onboarding brief,
attack surface, API-surface sample (1 breaking / 2 non-breaking — correct),
manifest, changelog, git churn, reviewers empty-state, malformed-diff
`VERDICT: WARN`, history persistence, wrong-password handling — **all PASS**
on the clean re-run, screenshots in `evidence/screenshots/cycle2-*.png`.
Two driver artifacts were root-caused and are documented in
`LIVE_USER_TESTING_REPORT_CYCLE2.md`; **no application bugs were found live**.
Full runs: `evidence/cycle2-2026-12-09.txt`.

## Limitations of this evaluation

Fixture corpora are author-built and small (same limitation as prior cycles,
stated rather than hidden). Live journeys cover the exercised panels only
(see live report's not-covered list). Docker image builds remain unverified
in this environment (no daemon); compose `config -q` validation from the
continuation round is unchanged. No latency/cost benchmark was run for the
new endpoints beyond their presence in the live server log (all 200s).
