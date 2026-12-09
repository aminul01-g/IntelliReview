# Live User Simulation Session — 2026-12-10

**Method (disclosed):** the paired browse extension was offline, so the app
was driven as a real user in **local headless Chrome over CDP** (Node
built-in WebSocket, no new dependencies) against the running server
(`127.0.0.1:7860`, built SPA + temp/default SQLite). Console errors,
uncaught exceptions, and failed-request logs were captured throughout.
Screenshots: `evidence/screenshots/user-*.png`, `cycle2-*.png`.
Bugs were fixed in-loop: reproduce → fix → regression test → restart → re-verify.

## Journeys exercised (all pages/flows)

Register · all 10 sidebar pages load · Review Workspace (clean Python,
syntax-broken Python, empty submission, JavaScript `eval`, better-fix) ·
Upload (file queue + run → Success) · Projects (create) · Rules Studio
(evaluate preset, evaluate invalid YAML, activate invalid/valid) ·
Research (threshold slider, hypothesize) · Repo Intelligence (sample
analysis, explorer search, diff review + malformed diff, changelog,
git-history churn, reviewer suggestions, cross-file trace, onboarding
brief, attack surface, API surface sample, manifest paste, test
suggestions, CI gate, snapshot save) · History (list, reopen-in-workspace
hydration) · Profile (API keys list, LLM config invalid-URL rejection,
fake-key test failure without leakage, keyless Ollama add/delete,
wrong-old-password error) · Metrics dashboard direct load · logout →
protected-route redirect · wrong-password login.

## Bugs found and fixed in-loop

1. **`/metrics` route collision (commit `eccb34c`).** Refreshing/bookmarking
   the Metrics page served raw Prometheus text — the scrape endpoint and
   the SPA route shared the path. Dashboard moved to `/metrics-dashboard`
   (SPA redirect from `/metrics` added; scrape endpoint unchanged).
   Regression: `test_metrics_route.py`. Verified live both URLs.
2. **Rules Studio false-clean on invalid YAML (`810897a`).** Unparseable
   YAML evaluated as “0 matching violations” success. The tolerant engine
   now records `parse_error`; the Studio endpoint validates parse, shape,
   severity, and regex compilation and returns 400s the UI renders.
   Regression: `test_rules_studio.py`. Verified live with the exact
   user-reproduced input.
3. **Activate Rule saved broken rules + hid the reason (`5dfcbf7`).**
   Invalid YAML activated “successfully” (stored rule silently never
   fires), and save failures showed a misleading permissions message.
   Shared `validate_rules_yaml` now gates creation too; the UI surfaces
   the backend detail. Verified live: preset activates, bad YAML shows
   “Invalid rule definition: …”.
4. **Empty submissions persisted junk scans (`4afadc4`).** Whitespace-only
   code created a history row with a canned demo overview. Backend now
   rejects empty code with 400 before creating any record; the UI alert
   shows the message. Verified live (dialog text captured).

Legacy tests encoding the old false-clean/pattern-less-rule behaviour were
updated to the corrected contract (pattern-bearing fixtures).

## Driver artifacts (investigated, not app bugs)

- Monaco fills via CDP initially merged into the starter template
  (select-all timing) — the app handled the resulting broken code
  gracefully (syntax-aware verification “unknown”, heuristic still fired).
- Verdict text is CSS-uppercased (`VERDICT: WARN` in `innerText`) — a
  case-sensitive driver check false-alarmed; DOM probe showed correct output.
- Two identical “Load sample” / “Generate…” button labels caused scripted
  clicks to hit the wrong panel twice; scoped selectors fixed the driver.
  (Minor UX note only — both are section-local buttons.)
- First Projects-create attempt filled the URL field with plain text;
  native URL validation correctly blocked submission.

## Result

189 backend tests pass · ruff clean · frontend build OK · lint 49-warning
baseline · zero console errors across the final clean passes (expected
400-resource logs only where the UI deliberately elicits validation errors).
Server left running at http://127.0.0.1:7860 on the fixed code.
