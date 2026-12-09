# Evaluation — deterministic & heuristic tiers

**Reproduce:** `.venv/bin/python evaluation/evaluate.py` (writes `evaluation/results.json`).
**Corpus:** `evaluation/cases/` (10 small files, authored for this mission) + `evaluation/ground_truth.json` (hand-annotated expected `(type, line, source)` per case, including 3 clean cases expecting zero findings).
**Method:** run the live `SecurityScanner` (same code the API executes, minus AI/custom-rules) over each case; exact match on type+line+source. Precision/recall/F1 reported **per evidence tier, never blended**.

## Results (2026-12-08, HEAD after Slice C/G fixes)

| Tier | TP | FP | FN | Precision | Recall | F1 |
|---|---|---|---|---|---|---|
| deterministic (Python AST) | 3 | 0 | 0 | 1.000 | 1.000 | 1.000 |
| heuristic (regex patterns) | 7 | 0 | 0 | 1.000 | 1.000 | 1.000 |

The evaluation immediately caught a real defect: `pickle.loads` double-fired (regex heuristic + AST deterministic). Fixed by removing the redundant regex pattern and making pipeline dedup tier-aware (deterministic > heuristic > AI per rule+line). Re-run after the fix: the FP above is gone. That is the corpus working as intended.

## Limitations (read before quoting these numbers)

- **10 author-built cases is a smoke corpus, not a benchmark.** Perfect scores here mean "the engine finds the patterns it was written to find on canonical examples" — nothing about real-world precision/recall, adversarial inputs, or inter-procedural vulnerabilities.
- No false-negative probing beyond the clean cases (e.g. SQLi built across lines, encoded eval, TS/JSX code) — known blind spots remain.
- **AI tier is unevaluated:** no provider key exists in this environment; demo output is machine-labelled and deliberately excluded from scoring rather than scored as analysis. Any future AI claim needs a keyed run against this corpus plus hallucination checks (line-range validation now drops out-of-range AI lines — unit-tested).
- Regex heuristics fire inside comments/strings; the corpus does not include comment/string decoys. Adding decoy cases is the first corpus extension recommended.

## Benchmarks

Latency smoke (same-machine, indicative only): full backend suite (102 tests) ≈ 8s; single analysis of a 3-line file in demo mode ≈ 0.01s server processing time (no network). No production latency/cost claims are made.
