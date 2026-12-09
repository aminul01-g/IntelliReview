# Live User Testing Report — IntelliReview (Next-Generation Mission)

**Date:** 2026-12-08. Method: the application was started from this branch (`uvicorn backend.api.main:app` on `127.0.0.1:7860`, isolated SQLite DB under `/tmp`, fresh `SECRET_KEY` per run) and driven through the real browser UI (Chromium via the browse extension: snapshots, locator clicks/fills, keyboard input, screenshots) plus authenticated API calls for hostile-input journeys. A pre-existing IntelliReview process on `:8000` from a prior session was left untouched. All screenshots in `evidence/screenshots/` are captures of this running build.

## Journey A — First-time developer

Register through the real UI (`/register` → create account) → lands on `/dashboard`. Empty states are honest ("No scans found — upload a code snippet…"), no fabricated analytics. Unauthenticated `/` redirects to `/login`. New sections (Explorer, Diff Review, Test Suggestions, Gate, Snapshot Trend) all render on `/repo-intel`.

## Journey B/C/D — Basic review, bug investigation, security review

Pasted a 9-line Python sample into the Monaco editor (clipboard paste; naive synthetic typing was rejected by Monaco auto-indent — agent-side artefact, not an app bug):
`execute(f"…{name}")`, `eval(expr)`, hardcoded `api_key`. Clicked **Trigger Quality Gate**. Results, all correct:

- Demo overview correctly labelled **"Demo Overview (no LLM configured)"**, source `demo`, confidence 0% — never presented as analysis.
- **CWE-798 critical, line 9, Heuristic** — hardcoded secret.
- **CWE-89 critical, line 3, Heuristic + "Dataflow confirmed" badge** with explanation *"Untrusted value(s) name reach cursor.execute() without a recognised sanitiser… Flow: name"*.
- **CWE-95 high, line 7, Deterministic + "Dataflow confirmed"** with flow `expr`.

Screenshot: `evidence/screenshots/intellireview-review-verification.png`.

## Journey E — Multi-file / repository analysis

Loaded the sample snapshot (7 files) on Repo Intelligence and ran analysis (impact/architecture/debt rendered). Then:

- **Diff Review:** loaded sample diff (adds a hardcoded `api_key` line to `app/core/config.py`) → **initially returned `VERDICT: PASS` — WRONG** (Bug L1 below). After fix + server restart: `VERDICT: BLOCK — 1 critical/high finding(s) on added lines`, CWE-798 at line 2.
- **Knowledge Explorer:** searched `config` → matching file surfaces with the snapshot loaded.
- **CI Gate (defaults):** `GATE PASSED` with per-check evidence (risk 22/100 vs 70, 0 cycles, …).
- **Snapshot Trend:** saved label `live-v1` → row appears in the trend table.
- **Test Suggestions:** generating for an import-only stub file initially showed an empty code block (Bug L2); after fix it shows an explicit *"No public functions or classes were found…"* empty state (verified live).

## Journey F — History & persistence

`/history` shows the earlier scan (`snippet.py`, 9 lines, 4 issues, SUCCESS) — persisted correctly, including across a server restart (the restart also invalidated the JWT session, as expected with a fresh `SECRET_KEY`; re-login worked immediately). Screenshot: `evidence/screenshots/intellireview-history.png`.

## Journey G — Error handling (authenticated API)

| Case | Result |
|---|---|
| Unauthenticated analyze | `401 {"detail":"Could not validate credentials"}` — clean |
| Empty code | `200 completed` — only the labelled demo overview; no crash (recorded as accepted behaviour, not a 400) |
| Path traversal in repo snapshot (`../etc/passwd`) | `400 "parent traversal is not allowed"` — no stack trace |
| Traversal path inside a diff | file listed in `skippedPaths` with reason; rest of report intact |
| Malformed diff (`"not a diff at all"`) | `200`, zero files changed, verdict `pass` (documented wart: an unparseable diff "passing" is arguably wrong — see Limitations; not changed this mission to avoid inventing policy silently… flagged for follow-up) |
| Invalid JSON body | `422` structured validation errors, no internals leaked |
| Unsupported language (`rust`) | `200 completed`, generic tiers only + demo overview |
| Oversized code (10,050 lines) | `400 "File too large. Max supported is 10000 lines."` |
| Mobile layout (390 px viewport) | no horizontal overflow (`scrollWidth == innerWidth`) |

## Bugs found & fixed during live testing

- **L1 (backend, fixed + regression test):** diff review missed added-line findings when the supplied snapshot lagged the diff (added line numbers beyond snapshot length) — verdict wrongly `pass` on a diff adding a hardcoded secret. Fix: fall back to hunk scanning for such files (`backend/repo_intel/diff_intel.py`); regression test `test_snapshot_lagging_diff_falls_back_to_hunk_scan`; re-verified live (`VERDICT: BLOCK`).
- **L2 (frontend, fixed):** test-suggestion panel rendered an empty code block with Copy/Download for symbol-free files. Fix: explicit empty state; re-verified live.
- Pre-existing (noted, not introduced here): ~49 frontend lint warnings; token storage in `localStorage`; unauthenticated root redirect shows no marketing landing page (product choice).

## Screenshots (real captures of the running build)

- `evidence/screenshots/intellireview-dashboard.png` — dashboard after registration
- `evidence/screenshots/intellireview-review-verification.png` — review results with dataflow badges
- `evidence/screenshots/intellireview-repo-intel.png` — Repo Intelligence with the new sections
- `evidence/screenshots/intellireview-history.png` — persisted scan history

## Addendum — roadmap slices E/F live verification (2026-12-08)

For the follow-up slices (cross-file taint, historical-finding awareness) the browser extension was offline (`paired-offline`), so GUI clicking could not be repeated; the new panels are build-verified. The same journeys were executed against the live HTTP server (fresh registration, real DB):

| Journey | Result |
|---|---|
| Analyze SQLi sample (1st) | CWE-89 annotated `history.status=new`, intra-file `confirmed` |
| Analyze same code/file (2nd) | `history.status=repeat`, `previous_analysis_id` = 1st scan |
| Analyze with `options.suppress_repeats=true` | CWE-89 absent from issues, `suppressed_repeats=1` |
| `POST /repo-intel/crossfile-verify` (api→services snapshot) | CWE-89 `verification.method=crossfile-taint`, hop: `name (api.handler) → services.get_user(user_id)` |
| `POST /repo-intel/diff-review` (same snapshot + sink diff) | verdict `block`, finding method `crossfile-taint` |

## Limitations of this testing

Single browser/session, one test account, sample-scale inputs. Monaco was driven by keyboard/clipboard (no direct OS-level GUI automation). No load, concurrency, or cross-browser testing. LLM behaviour is demo-mode only in this environment (no provider keys); AI-tier live journeys therefore exercised the labelled-demo path, not a real model.
