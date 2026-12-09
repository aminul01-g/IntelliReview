# IntelliReview — Target Architecture (post-discovery)

Design principle: **Deterministic analysis provides evidence. AI provides contextual reasoning. Developers retain control.** Modular monolith (FastAPI + React) — no microservices, no new infra without a measured trigger.

## Analysis pipeline (snippet flow)
```
POST /review/analyze
→ validate (size caps before parse where possible, auth, rate limit)
→ language detect (explicit > extension > default python)
→ parse check (Python ast / JS esprima → syntax_error finding; TS/Java/C++ regex-only, labelled)
→ deterministic AST rules (Python/JS)        ┐ source=deterministic
→ heuristic text rules (regex scanners,     ├ source=heuristic
  duplication, quality, custom YAML rules)   ┘
→ AI agents (only real provider; demo mode produces NO findings)
                                                source=ai (or demo, machine-flagged)
→ normalize (coerce/clamp/validate)  ← before calibration
→ dedupe (deterministic preferred over AI at same rule+line)
→ calibrate (per-user ignore/demote from own feedback only; project plan overrides)
→ persist (Analysis.issues JSON incl. source) → respond (Issue schema incl. source)
```
Repo-intel flow unchanged (deterministic-only endpoint, separate) but its impact output becomes citable context in docs/UI; wiring into snippet AI prompts is a later, evidence-gated step.

## Finding contract (`backend/api/schemas.py:Issue`)
Adds: `source: deterministic|heuristic|ai|demo` (default heuristic for back-compat), `rule_id` (defaults to `type`), `end_line: int|None`, `evidence: str|None` (the matched line/snippet), `is_demo: bool` (derived from source=demo). Severity stays separate from confidence (0–1, clamped; regex heuristics capped ≤0.9, AI ≤0.8 unless corroborated — corroboration = same rule+line already deterministic, in which case dedup keeps the deterministic one).

## Language support matrix (honest)
| Language | Parser live | Tier |
|---|---|---|
| Python | `ast` | AST rules (eval/exec, shell, pickle, SQLi interpolation, assert, mktemp) + regex heuristics |
| JavaScript | esprima | AST validation + pattern rules (eval, Function, innerHTML, template SQL) |
| TypeScript/JSX | none (esprima limits) | Regex heuristics only — labelled as such in docs/UI |
| Java | none | Regex heuristics (Runtime.exec, ScriptEngine, execute+concat) |
| C/C++ | none | Regex heuristics (strcpy/gets/system) |

## Components changed
- `backend/analyzer/rules/custom_rules.py` — `regex` module with timeout, pattern-length cap.
- `backend/ml_models/pattern_learner.py` — per-user scoping (`user_id` required), cached per request by caller.
- `backend/analyzer/feedback/severity_orchestrator.py` — passes `user_id`, single stats fetch.
- `backend/api/routes.py` — normalize-before-calibrate, dedup, source stamping, rate limits on expensive endpoints, history returns `original_code`+`metrics`, capped `limit`.
- `backend/ml_models/generators/suggestion_generator.py` — secret redaction + injection delimiting in `_call_gemini`, `is_demo_mode` property.
- `backend/api/auth.py` — `is_active` enforcement; refresh checks `is_active` too.
- Frontend — source badges + demo labelling, Monaco marker effect fix, history hydration, honest analytics (computed or empty-state), real GitHub OAuth redirect/callback (configured-client gated), sidebar collapse, valid Tailwind shades.

## Deferred (with triggers)
Tree-sitter (trigger: TS/JSX AST need or 5th language) · taint analysis (trigger: eval corpus shows regex precision inadequate on security tier) · Celery/async (trigger: p95 analyze latency >10s at caps in benchmark) · Alembic (trigger: first schema-breaking migration) · PR webhooks (trigger: core flows evaluated).

## Trust boundaries
Untrusted input (code, YAML rules, LLM output, feedback) validated at the boundary it enters; LLM output never trusted for severity/confidence/IDs; user code never executed; secrets redacted before provider egress; per-user feedback isolation.
