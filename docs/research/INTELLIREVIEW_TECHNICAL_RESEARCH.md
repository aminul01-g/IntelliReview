# IntelliReview — Technical Research

**Question:** What analysis techniques make an AI-assisted code review platform *credible* — i.e. findings a developer can verify — and which of them can this codebase adopt without a rewrite?

**Method note:** competitor capabilities below consolidate the prior in-repo research (`docs/innovation/MARKET_RESEARCH.md`, gathered from public product/docs pages in the earlier mission round) with established public references (CWE database, OWASP, Semgrep/tree-sitter/esprima documentation). No benchmark numbers are claimed for IntelliReview itself; external figures are quoted as reported by their sources and flagged as such.

## 1. What the market actually does

| Product | Deterministic core | AI layer | Lesson for IntelliReview |
|---|---|---|---|
| SonarQube/SonarCloud | 6,500+ rules, AST/dataflow, quality gates | Assist features secondary | Rule depth is a moat we won't match; don't pretend otherwise. Quality-gate thinking (explicit thresholds) matters. |
| Semgrep | Pattern rules over ASTs (many languages), taint mode | None core | Proves multi-language **pattern** rules beat regex and are maintainable as data. Our YAML custom rules are a mini-Semgrep; they need the same timeouts/safety Semgrep has. |
| CodeRabbit / Qodo | Orchestrates existing linters (50+), diff-scoped | Summaries, inline comments, chat | Winners scope AI to the diff and ground it in linter output — AI explains evidence, deterministic tools produce it. |
| Greptile | Repo indexing | Whole-repo reasoning | Cross-file context is the differentiator AI-only tools sell; our `repo_intel` graph is exactly this substrate, currently siloed. |
| DeepSource/Codacy | Rule engines + autofix | Fix generation | Autofix acceptance needs verification (tests/diff review); never silent-apply. |
| Snyk Code | Proprietary semantic analysis | — | Taint/dataflow is the credible security tier above regex. |
| GitHub Copilot review | Diff-based | Native | Ubiquity wins distribution; quality bar is "useful first filter". |

**Empirical caution (reported, not ours):** the Martian Code Review Bench (per prior research) found no tool recovering >63% of known issues in 200k+ PRs. Conclusion adopted here: AI review is a first filter; deterministic evidence and repo context are where a small OSS project can be genuinely strong, and **precision/label honesty matter more than recall theatre**.

## 2. Techniques assessed

### Parsing / AST
- **Python `ast`** (stdlib): real AST, zero deps — already live in repo-intel and partially in scanners. Best cost/benefit in this codebase.
- **esprima** (already a dependency): real JS AST but no TypeScript/JSX in `parseScript` mode. Honest options: (a) JS-only AST validation, TS clearly labelled regex-only; (b) evaluate tree-sitter later. Not adoptable silently.
- **tree-sitter**: one grammar per language, incremental, error-tolerant — the right long-term polyglot answer, but adds native-build complexity across Docker/CI. Deferred; trigger: adding a 5th language or needing TS/JSX AST.
- **JavaParser / clang tooling**: heavy JVM/native stacks; unjustified. Java/C++ stay regex-structural and must be **labelled heuristic**, never "AST".

### Security analysis tiers
1. Lexical regex (current) — cheap, noisy, fires in comments/strings. Keep only for secret-shaped patterns, labelled heuristic with capped confidence.
2. AST pattern rules (Semgrep-style) — Python now (eval/exec, shell=True, pickle, SQL interpolation), JS via esprima. This mission's Slice C.
3. Taint/dataflow — correct tier for SQLi/XSS confirmation; intra-procedural Python taint was designed in prior round (I05). Deferred behind measured evaluation; regex hits must never be called "confirmed vulnerabilities".

### Safe user regex
Python `re` has no timeout and catastrophic backtracking is trivially weaponised (P1 in discovery). The maintained **`regex`** package supports per-call `timeout=` — adopted for custom rules. Alternatives rejected: signal alarms (main-thread only, unsafe in async), subprocess isolation (heavy; revisit if regex pkg unavailable), pattern-complexity static analysis (research project).

### AI integration pattern
Winning pattern from §1: deterministic tools produce evidence → AI explains/ranks with context → provenance preserved. Requirements adopted: structured outputs validated against a schema; line references checked against submitted code; secrets redacted before egress; untrusted code delimited as data (prompt-injection defence-in-depth, not a guarantee); demo/no-key output machine-labelled, never presented as analysis. Provider abstraction stays thin (Groq/Gemini via one dispatcher) — a second provider fallback is config-cheap later.

### Repo context
Existing `repo_intel` (Python AST + JS regex import graph, Tarjan SCC, factorised risk/debt) is the credible substrate. Research implication: wire it as *context provider* for explanation (impacted tests/modules cited in AI prompts/findings) rather than building embeddings/vector search — no evidence in this codebase that semantic search would beat the exact import graph for impact questions, and it would add infra (pgvector) for unproven gain.

## 3. Recommendations (mapped to mission slices)
1. Finding contract with `source` provenance + dedup before any new features (Slice B).
2. `regex`-module timeouts + pattern caps for custom rules (Slice A).
3. Live AST tiers: Python expanded AST rules; JS esprima syntax/pattern checks; TS/Java/C++ honest regex labelling (Slice C).
4. AI grounding: validate line ranges, redact secrets, delimit untrusted code, label demo (Slice D).
5. Evaluation corpus with ground truth before any precision/recall claim (Slice F).
6. Defer: tree-sitter, taint engine, PR webhook, embeddings — each needs a measured trigger, documented in target architecture.

## 4. Risks/limitations of this research
Competitor pages change; pricing/limits not relied upon for decisions. No external benchmark was re-run. The 63% figure is as-reported by its source via prior research, not independently re-verified in this mission.
