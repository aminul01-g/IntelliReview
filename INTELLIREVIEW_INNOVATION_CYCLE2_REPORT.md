# IntelliReview — Innovation Cycle 2 Master Report

**Date:** 2026-12-09 · **Branch:** `mission/intellireview-innovation2`
(from `mission/intellireview-continuation` @ `342d962`; `origin/main` untouched, nothing pushed)

## Executive summary

Cycle 2 took the strongest remaining ideas from the cycle-1 catalog — the
ones the completed substrate (import graph, AST symbols, diff parser,
git-history ingestion, verifier) had made cheap — and shipped six
deterministic, integration-free features under one coherent theme:
**understand the repository, then change it safely.** All are live-verified
in a real browser against the running application. No new dependencies, no
database changes, no LLM claims.

## Original → final state (this cycle)

| Area | Before (continuation HEAD) | After cycle 2 |
|---|---|---|
| First-contact repo understanding | Architecture rows only | Onboarding brief: entry points, modules, hubs, cycles, debt, test map — every line graph-cited |
| Dead code | Generic `orphan_module` rows | Classified probable orphans with reasons + framework-discovery caveat |
| Breaking-change safety | None | Python API-surface detector (AST signatures + graph callers) |
| Security orientation | Per-finding sinks only | Attack-surface map: routes + input sources + sinks per file |
| People context | Churn data existed, unused for routing | Reviewer suggestions ranked by historical commits, counts shown |
| Dependency manifests | Ignored | Hygiene classification (pinning/duplicates/VCS) — explicitly not CVE |
| Release notes | Manual | Template changelog draft traceable to diff hunks |

## Selected innovations (from `INTELLIREVIEW_IDEA_SELECTION_REPORT_CYCLE2.md`)

High: onboarding brief (7.95) · API-surface detector (7.75) · attack-surface
map (7.45). Medium: orphan classification (7.15, inside brief slice) ·
reviewer routing (7.25). Experimental: changelog draft (6.15) + manifest
hygiene (6.65, bounded). Four mid-scoring ideas (secret-history, defect
prediction, embeddings/RAG, calibrated probabilities) were **disqualified on
data grounds** — each needs labels/corpus that do not exist; selecting them
would have meant fabricating evaluation data.

## AI/ML engineering achievements (honest inventory)

No new ML models were trained (none was justified). The cycle's intelligence
is program analysis: Tarjan SCC cycles and fan-in/out over a resolved import
graph, AST signature comparison with breaking-change rules, decorator/source
marker extraction, numstat aggregation feeding a transparent ranking
(no hidden score — neighbour evidence shown separately), specifier
classification, and hunk-traced text generation. Where numbers appear
(risk, churn, shares), the factors/counts travel with them.

## Testing, evaluation, live verification

- 171 backend tests (11 new), ruff clean, frontend build OK, lint baseline.
- Labelled corpora unchanged: smoke-corpus P=R=F1=1.0, verifier agreement 1.0.
- **Live:** real Chrome (CDP-driven; paired browse extension was offline —
  disclosed) against the running app: journeys A–G + new-panel clicks all
  PASS on clean re-run; 9 real screenshots in `evidence/screenshots/cycle2-*.png`;
  server log shows all new endpoints 200. **No application bugs found live**;
  two driver artifacts root-caused and documented. One real implementation
  bug was caught by unit tests pre-live (manifest regex) and fixed with
  regression assertions.

## Deployment status

Unchanged from continuation: both compose files validate (`config -q` exit 0
with required secrets); Docker image builds remain unverified in this
environment (no daemon) and are built by CI. No deployment performed/claimed.

## Remaining limitations & roadmap

Docker build verification (needs a daemon) · calibrated probabilities and
defect prediction (need labelled data — the honest blockers, unchanged) ·
per-file complexity evolution (needs snapshot schema work) · JS API-surface
parity · secret-history scanning (needs patch ingestion design) ·
frontend automated tests · in-request LLM → async · Alembic migrations.

Pre-existing residuals are unchanged and listed in `docs/security.md` /
README limitations. Scores are not inflated for this cycle: functionality
and documentation strength improved with evidence; evaluation depth,
deployment verification, and AI-quality measurement did not change, so
their master-assessment levels stand.
