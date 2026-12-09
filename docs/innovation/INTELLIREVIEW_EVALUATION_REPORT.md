# IntelliReview Evaluation Report

**Date:** 2026-12-08. All numbers below come from executed runs in this session (`evidence/evaluation-summary.txt`, `evaluation/results.json`, `evaluation/verification_results.json`). The corpus is small and author-built — it is a regression/smoke corpus, not a production benchmark, and no number here should be quoted as expected real-world accuracy.

## 1. Scanner evaluation (per-tier, exact-match)

Command: `.venv/bin/python evaluation/evaluate.py` — live `SecurityScanner` over `evaluation/cases/` (10 cases), exact `(type, line, source)` match vs `ground_truth.json`; AI tier excluded (no provider key; demo output unscored by design).

| Tier | TP | FP | FN | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|---:|
| deterministic | 3 | 0 | 0 | 1.000 | 1.000 | 1.000 |
| heuristic | 7 | 0 | 0 | 1.000 | 1.000 | 1.000 |

**Correction note (important):** at mission baseline this same run scored deterministic 0.333 because two ground-truth labels were off by one line vs their case files (`sql_injection.py`: labelled 5, actual 4; `eval_pickle.py`: labelled 4/5, actual 5/6). The labels were corrected to match the sources and the run regenerated; the previously committed summary file (claiming 1.0) had been stale. Both the bug and the fix are documented in `ground_truth.json`'s notes field. Perfect scores on 10 hand-built cases mean "the regression corpus passes", nothing more — clean cases (parameterised SQL, `textContent`, `PreparedStatement`) produce zero findings, and each vulnerable case was written to exercise exactly one pattern.

## 2. Verification effectiveness study (experimental I11)

Command: `.venv/bin/python evaluation/evaluate_verification.py` — 11 cases in `evaluation/cases/verify_*` with `verification_ground_truth.json`. Where the scanner fires, its finding is verified (`via=scanner`, 7 checks); where it deliberately does not (sink arg is a variable, sanitised, or literal), `verify_finding` is called directly at the labelled sink line (`via=direct`, 4 checks). This measures the verifier, not end-to-end detection.

| Expected status | Checks | Agreed |
|---|---:|---:|
| confirmed | 7 | 7 |
| sanitized | 2 | 2 |
| unconfirmed | 2 | 2 |
| **Total** | **11** | **11 (agreement 1.000)** |

Additional measured signals:

- **FP-reduction proxy:** 1 of 7 scanner-fired verifiable findings (the `DOMPurify.sanitize(...)` innerHTML case) is stamped `sanitized`, i.e. **0.143 share** of pattern matches lack flow support. *No policy uses this today* — the analyze pipeline surfaces the verdict but does not demote, hide, or re-severity findings. The study quantifies the signal a future policy (N31/N25) could act on; it does not claim a deployed false-positive reduction.
- **Recall preservation:** 0 of 7 scanner-fired checks expected `confirmed` were missed by the verifier; the 2 `sanitized` expectations were both recognised. On this corpus the verifier neither confirms literals nor sanitises raw parameter flow.
- **Latency:** 282 ms wall time for the whole in-process study (11 cases incl. scanning + interpreter-side JSON handling in the same process) — roughly 25 ms/case at toy-file scale. This is an order-of-magnitude smoke figure, not a benchmark; per-request overhead on real files will differ.

### Limitations (read before quoting)

1. **Author-built, author-designed-against.** The verifier's authors wrote both the checks and the cases; 11/11 likely overstates generalization. The corpus was, however, labelled from the *sources* (what the flow actually is), and the cases include shapes the scanner misses — the study is honest about that split.
2. **No adversarial cases:** aliasing (`q = name; execute(q)` through containers), helper-function sanitisation, string methods (`.format`, `%`, `join`), conditional flows, and JS property flows are all unrepresented. Python verdicts for untraceable sinks are `unknown` by design — the corpus contains none, so the unknown path is only unit-tested (syntax error, unsupported language).
3. **JS confidence is capped** (≤0.6) because the JS analysis is line-oriented; its 4/4 agreement is on 2–3-line files.
4. Exact-line matching in §1 punishes ±1 line drift that a human reviewer wouldaccept; it is retained because line accuracy is a product claim (findings point at editor lines).

## 3. What was not evaluated

- **AI tier:** no provider key in this environment; demo output is labelled and unscored. With a key, the same corpus plus a hallucination/line-validity pass would be needed before any AI-tier accuracy claim.
- **Diff attribution, explorer ranking, gate policy, test-skeleton quality:** covered by unit/contract tests and live journeys (qualitative), not by scored corpora. Explorer ranking quality in particular has no labelled query set yet — building one is the prerequisite for any embedding comparison (N-series future work).
- **Performance under load:** no load testing was performed; rate limits and snapshot caps bound the worst cases by construction.

## 4. Reproduce

```bash
PYTHONPATH=. .venv/bin/pytest -q                      # 139 passed at delivery
.venv/bin/python evaluation/evaluate.py               # writes evaluation/results.json
.venv/bin/python evaluation/evaluate_verification.py  # writes evaluation/verification_results.json
```
