# IntelliReview — Continuation Engineering Report (2026-12-09)

**Branch:** `mission/intellireview-continuation`, forked from
`mission/intellireview-nextgen` HEAD `9c8f6bf` (which itself sits on the
completed master + next-gen missions). `origin/main` untouched; nothing pushed.
**Baseline at fork:** 151 backend tests passed, ruff clean, frontend build OK,
evaluation deterministic/heuristic P=R=F1=1.0 on the 10-case smoke corpus.
**Final:** 160 tests passed, ruff clean, frontend build OK, lint 0 errors /
49 warnings (baseline unchanged). Evidence: `evidence/continuation-2026-12-09.txt`.

This round implemented the four items the next-gen mission explicitly left
as its documented roadmap, in the order: correctness wart → safe ingestion →
honest confidence labelling → stale-docs repair. Docker *build* verification
was attempted and remains blocked by the environment (see Limitations).

## Slice A — Unparseable diffs no longer "pass" (correctness)

Previously, non-empty garbage pasted into diff review returned
`verdict=pass` with zero files — a clean bill for code that was never
reviewed. `analyze_diff` now distinguishes three cases:

| Input | Verdict | Machine fields |
|---|---|---|
| Empty / whitespace-only | `pass` ("nothing to review") | `summary.emptyInput=true` |
| Non-empty, zero parseable hunks (garbage, binary/mode-only, all paths rejected) | `warn` ("nothing was verified") | `summary.unparseable=true` |
| Parseable | unchanged block/warn/pass policy | both false |

The CI gate gained a `diff_parseable` check: when a diff is supplied but
unparseable, the gate **fails** instead of silently passing on zero findings.
Regression tests cover garbage input, whitespace-only input, traversal-only
diffs, and the gate endpoint (existing gate test updated to assert the new
contract rather than the old wart).

## Slice B — Git-history churn ingestion (idea N24, safe slice)

New module `backend/repo_intel/git_history.py`, endpoint
`POST /api/v1/repo-intel/git-history`, and a Repo Intelligence UI panel.

**Design decision:** the original N24 sketch (upload a `.git` bundle) carries
archive-extraction attack surface (zip-slip, symlinks) that the prior mission
deferred for exactly that reason. This slice takes the paste-based form the
rest of the product already uses for diffs: the user runs a documented
one-liner locally —

```
git log --numstat --pretty=format:'COMMIT%x09%H%x09%an%x09%ae%x09%aI%x09%s' -n 500
```

— and pastes the text. The server extracts nothing, executes nothing, and
fetches nothing; paths go through the same traversal rejection as snapshots
and diffs. Caps: 1 MB input, 500 commits (over-cap is a explicit 400 telling
the user to re-run with `-n`).

**Outputs (all deterministic, descriptive only):** per-file hotspots sorted
by churn (commits touching, +/− lines, binary touches, authors, first/last
touched, optional `inSnapshot` annotation), per-author aggregates with commit
share, and a concentration block (top-author share, top-5-files churn share,
single-author file count). Rename forms (`old => new`, `dir/{old => new}/f`)
and git C-quoted paths are resolved; binary numstat touches count as touches
with zero line churn.

**Explicitly not delivered:** defect prediction (N23). Churn is not a defect
label, and this product has no labelled defect outcomes. The endpoint and
UI say so wherever the numbers appear. Reviewer routing (N20) remains
possible future work on top of this ingestion.

**Live verification:** feeding this repository's own `git log -n 30` output
through the parser reproduces ground truth exactly — 21 commits
(`git rev-list --count HEAD`), +27866/−1133 lines (independent awk sum over
raw numstat). Full numbers in the evidence file.

## Slice C — Evidence-strength labels (honest step toward N31)

Every verification verdict now carries `evidence_strength`:
`strong` (Python-AST or cross-file `confirmed`), `moderate` (AST
sanitized/unconfirmed, or unknown-method confirmed), `weak` (any JS
line-oriented verdict), `none` (`unknown`/missing). The cross-file verifier
stamps its verdicts through the same helper, and the cross-file UI panel
displays the label.

**What this deliberately is not:** calibration. N31's success criterion was
ECE on a labelled corpus; 11 hand-labelled checks cannot support that, and
attaching percentages would manufacture precision. The verification study
now also reports agreement grouped by strength bucket — with the recorded
caveat that all buckets currently agree 100%, so the corpus cannot validate
the ordering either. The labels encode *method* trust (AST > line
approximation), stated as an ordinal presentation aid. Revisit real
calibration only with a materially larger labelled corpus.

## Slice D — Truthful operations runbook

`docs/runbook.md` previously described Kubernetes, MongoDB, `/health/ready`,
and a queue-status API that do not exist in this codebase. It was rewritten
from verified facts: the two real compose topologies, liveness-only
`/health`, public-by-default `/metrics`+`/docs` (known limitation),
`create_all`-additive schema handling, the unenqueued Celery task, and
in-request LLM latency. README updated in the same pass (test count,
git-history row, wart sentence replaced with the new behaviour).

## Assessment deltas (0–5, evidence-bound)

`FINAL_ENGINEERING_ASSESSMENT.md` scores the master mission; the next-gen
mission did not re-score. Deltas for the affected dimensions only:

| Dimension | Master final | Now | Why |
|---|---|---|---|
| Documentation | 3 | 4 | Runbook stale-content limitation resolved; README matches behaviour; this report + evidence filed. Still no screenshots this round (see below). |
| Evaluation | 3 | 3 | Study extended (per-strength grouping + caveats); corpus size unchanged, so no promotion. |
| Static analysis | 4 | 4 | Unparseable-diff correctness fixed; no new detection tiers claimed. |
| Functionality | 4 | 4 | Git-history endpoint+UI added and tested; core workflows unchanged. |
| Deployment | 3 | 3 | Compose config re-validated (exit 0 both files); image builds still unverified here — blocker unchanged, not papered over. |
| UX/UI | 4 | 4 | New panel follows existing section patterns, build+lint verified; **not** browser-click-verified in this environment (disclosed). |

No dimension is scored 5. AI quality, security posture, test depth beyond
the backend, and the in-request LLM / no-migrations / localStorage residuals
are unchanged from the master assessment.

## Known limitations / remaining roadmap

- **Docker image builds unverified locally** — no daemon available
  (`/var/run/docker.sock` absent, no passwordless sudo). Compose
  interpolation validated; CI builds all images. Verification task: run
  `docker build` for the three Dockerfiles wherever a daemon exists.
- **Calibrated confidence (N31 proper)** — needs a larger labelled corpus
  (per-status and per-language) before ECE or any probability claim.
- **Defect prediction (N23)** — still correctly deferred: needs labelled
  outcomes (e.g. bug-fix commit linkage) accumulated over time; churn
  ingestion (Slice B) is the prerequisite, not the model.
- **Reviewer routing (N20)** — author data now ingestible via Slice B;
  routing suggestions would need team/ownership semantics not yet defined.
- Pre-existing residuals unchanged: in-request LLM (~90 s worst case),
  `create_all` without migrations, tokens in `localStorage`, root
  containers, public `/metrics`+`/docs`, no frontend automated tests,
  TS/JSX/Java/C++ heuristic-only tiers.

## Verification performed

- `pytest backend/tests -q` → **160 passed** (151 baseline + 9 new:
  diff-verdict ×3 within existing files, git-history ×5, evidence-strength ×1;
  gate endpoint assertions updated to the new contract).
- `ruff check backend evaluation` → clean.
- `evaluation/evaluate.py` → deterministic/heuristic P=R=F1=1.0 (10-case
  smoke corpus, unchanged).
- `evaluation/evaluate_verification.py` → agreement 1.0 (11 checks),
  per-strength grouping added (strong 4/4, moderate 3/3, weak 4/4).
- Live git-log cross-check vs `git rev-list`/`awk` ground truth (exact match).
- `docker compose config -q` exit 0 for both compose files (with required secrets set).
- Frontend `npm run build` OK; `npm run lint` 0 errors / 49 warnings (baseline).
  GUI panels build-verified only — no browser available; disclosed, not claimed.
