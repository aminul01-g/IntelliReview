# Evaluation Report — IntelliReview

## What was measured

| Check | Command | Result |
|---|---|---|
| New repo-intel tests | `pytest backend/tests/test_repo_intel.py` | **27 passed** |
| Full backend suite | `pytest backend/tests` | **87 passed** (baseline 60) |
| Lint | `ruff check backend` | clean |
| Frontend build/typecheck | not runnable (`frontend/node_modules` absent) | **Not verified** |

## Behavioural evidence (from tests)

- **Path safety:** `/etc/passwd`, `../secret.py`, `a/../../b.py`, `C:/windows/x.py` and the
  empty path are all rejected.
- **Python resolution:** absolute imports, relative imports (`from ..core.base`) and
  `from . import submodule` produce the correct edges.
- **JS resolution:** `./b` resolves to `b.ts`; `require('./d')` resolves to `d.js`.
- **Unresolved externals:** `requests` and `fastapi` are recorded, and alias expansions
  do not pollute the set.
- **Cycles:** a→b→c→a is returned as one component; members are reported.
- **Impact:** changing `models.py` reaches `repository.py`, `service.py`, `main.py` and
  `tests/test_service.py`; risk factors are non-empty.
- **Risk sensitivity:** an untested blast radius is penalised.
- **Architecture:** cycles, orphans, forbidden layers (high severity) and stable→unstable
  dependencies are flagged.
- **Debt:** identical 40-line functions share a duplicate group; cycle members are marked.
- **Service limits:** empty, binary and >60-file payloads raise.
- **API:** 401 without a token, 200 with a report, 400 for traversal.

## What was NOT measured

- **Accuracy of import resolution on real repositories.** Tests use small fixtures. A
  run over this repository itself (or a large open-source monorepo) was not done, so
  dynamic imports, conditional imports and path aliases remain unquantified risks.
- **Risk-score validity.** No defect dataset was used to check whether high scores
  correlate with real regressions. The score is a documented heuristic.
- **Debt-score correlation** with maintainability outcomes: untested.
- **Frontend behaviour.** No browser test; the page was not built.
- **Performance at the caps.** 60 files × 400 KB was not timed.

## Honest assessment

The implementation is a working, tested program-analysis pipeline with honest scoring
formulas. Its weakest point is external validity: the graph heuristics have only been
validated on hand-made fixtures. The next evaluation must run it on several real
repositories and compare impacted-test sets against actual failing tests from their
history.
