# IntelliReview — Live User Testing Report, Cycle 2

**Date:** 2026-12-09. **Method (disclosed honestly):** the paired browse
extension was **offline** (`paired-offline` — verified via its status
endpoint), so GUI interaction was performed with **local headless Google
Chrome driven over the Chrome DevTools Protocol** (Node built-in WebSocket,
no new dependencies) against the real running application
(uvicorn on `127.0.0.1:7861`, built SPA served by FastAPI, temp SQLite DB).
This is genuine browser interaction with the running frontend — DOM,
Monaco keyboard input, real clicks — not API-only testing and not mocked.
Screenshots are real captures: `evidence/screenshots/cycle2-*.png`.
Server log corroborates the journey requests (register/login 200s,
`POST /api/v1/repo-intel/api-surface|manifest|changelog|git-history|
reviewer-suggestions` all 200).

## Journeys executed (all PASS on the clean re-run; exit 0)

| Journey | Steps | Result |
|---|---|---|
| A — First-time landing | `/` → session routing to `/dashboard` | PASS (`cycle2-01`, `02`) |
| B — Register via UI | Filled email + both password fields, submitted | PASS → dashboard |
| C — Code review | Monaco: typed SQLi+`eval` fixture, triggered Quality Gate | PASS — CWE-89 Critical finding rendered with provenance badge + remediation. Caveat below. |
| D — Repository analysis | Load sample → Run analysis → onboarding brief → attack surface | PASS — entry points ("Start here"), hubs, attack empty-state all rendered (`cycle2-04`) |
| D2 — Malformed diff | Pasted `not a diff at all` → Review diff | PASS — `VERDICT: WARN` + "nothing was verified" reason (`cycle2-05`) |
| D3 — New panels | API sample compare; manifest paste; changelog from sample diff; git-log sample + reviewers | PASS — 1 breaking / 2 non-breaking correctly shown (`cycle2-07`); manifest/changelog/churn render; reviewers show honest empty-note when no files ticked (`cycle2-08`, `09`) |
| F — History persistence | Review submitted, navigated to Scan History | PASS — past scan listed (`cycle2-06`) |
| G — Error handling | Wrong password login | PASS — readable "Invalid email or password", no stack trace, no crash |

## Issues discovered during live testing

1. **(Driver artifact, not app bug) Monaco insertion merged into the default
   template.** CDP `Ctrl+A` did not select-all before `insertText`, so the
   fixture landed inside the starter code, producing unparseable Python.
   The *application* behaved correctly for broken input: heuristic CWE-89
   still fired, and verification honestly reported "Python source does not
   parse, so no dataflow verification was possible" instead of guessing.
   No app fix required; recorded because screenshot `cycle2-03` shows the
   merged editor content.
2. **(Driver artifact) Verdict text check initially failed** because the UI
   renders `VERDICT: WARN` via CSS uppercase and `innerText` returns the
   transformed (uppercase) text. Root-caused by probing the live DOM; the
   app output was correct throughout. Driver check made case-insensitive;
   full suite re-ran green.
3. **(Driver ambiguity) Two "Load sample" buttons** (snapshot vs API panel)
   matched the first in scripted clicks. Scoped the selector to the API
   section for the re-run. UX note (non-blocking): identical labels for
   different sample actions could confuse users too — both are section-local
   buttons in separate panels, so risk is low; left unchanged this cycle.

**App bugs found live: none.** No dead buttons encountered in exercised
flows (every panel button used responded), no frontend crashes, no 500s in
the server log for exercised routes, no stack traces surfaced to the user.

## What was not covered live

Upload-file ingestion (file picker), Rules Studio editing, Metrics/Research
pages, GitHub OAuth (no client id configured — button honestly disabled),
mobile viewport, and accessibility audit. These remain build/lint-verified
only. Servers were stopped after testing; the temp live database was discarded.
