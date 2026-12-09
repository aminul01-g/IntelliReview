# IntelliReview Idea Catalog — 30 Innovation Candidates

**Date:** 2026-12-08. I01–I15 carry forward the prior mission's catalog (re-verified against the current tree); N16–N30 are new this mission. Field order per idea: **Problem · Target user · Workflow · Why it matters · Alternatives · Differentiation hypothesis · Feasibility (tech/data/complexity/cost) · Security · Risks · Success criteria.** Scoring happens in the selection report, not here.

## A. Repository intelligence

**I01 Repository Intelligence (implemented prior mission).** Problem: snippet review can't see blast radius. User: reviewer/maintainer. Workflow: upload snapshot → import graph → impact/architecture/debt report. Why: change decisions need repo context. Alternatives: Sonar architecture rules, CodeRabbit codegraph. Differentiation: deterministic, factorised risk with explanations, no LLM. Feasibility: done (Python AST + JS regex graph). Security: traversal rejection, no execution. Risk: JS/TS-only graphs miss dynamic imports. Success: verified by 27 prior tests + live runs.

**I07 Codebase Knowledge Explorer.** Problem: newcomers can't find symbols/neighbours fast in an unfamiliar repo. User: new contributor/reviewer. Workflow: search symbol → ranked hits with reasons → click → imports/imported-by. Why: onboarding cost dominates first-week productivity. Alternatives: IDE go-to-definition (local only), Greptile graph search (SaaS). Differentiation: transparent lexical scoring + graph neighbours in the same deterministic engine, works on pasted snapshots. Feasibility: symbol extraction (AST/regex) + token scoring — no new infra. Security: same snapshot caps. Risk: lexical recall < embeddings on vague queries. Success: correct top-hit on labelled queries; neighbour accuracy vs graph. *(implemented this mission, Slice C)*

**N16 Repository onboarding brief.** Problem: first PR in a new repo needs architecture in 5 minutes. User: new hire AI agent/human. Workflow: snapshot → generated brief (entry points, layers, hotspots, test map) from graph+outline. Why: docs rot; graph doesn't. Alternatives: README archaeology, Greptile chat. Differentiation: brief cites graph evidence (fan-in, cycles) not prose guesses. Feasibility: compose existing report+outline; templated text. Cost trivial. Security: none new. Risk: shallow briefs. Success: brief facts traceable to graph nodes (spot-audit).

**N17 Dead-code / orphan-module hunter.** Problem: unused modules mislead reviewers and bloat audits. User: maintainer. Workflow: graph → zero-importer non-entry files flagged with evidence. Why: orphans rot silently. Alternatives: vulture/knip (per-language, local). Differentiation: cross-language in one snapshot report. Feasibility: graph already distinguishes entry vs orphan heuristically — needs entry-point conventions. Risk: false positives for framework-discovered files. Success: precision on fixture repos with known orphans.

**N18 API-surface change detector.** Problem: changing a public function's signature breaks callers silently. User: library maintainer. Workflow: diff → exported symbol signature comparison → caller list from graph. Why: semver discipline needs evidence. Alternatives: API-diff tools (language-specific). Differentiation: caller impact from the same graph. Feasibility: Python AST signatures now; JS harder. Risk: dynamic dispatch invisible. Success: detects fixture signature breaks with caller paths.

## B. Intelligent code review

**I02 PR/Diff Review Intelligence.** Problem: reviewers re-litigate pre-existing issues; diff context missing. User: PR author/reviewer. Workflow: paste unified diff (+optional snapshot) → findings on added lines only, verified, + blast radius → block/warn/pass. Why: community evidence shows pre-existing-flagging is a top noise source. Alternatives: CodeRabbit/Qodo PR bots (SaaS, webhook-bound). Differentiation: added-line attribution + deterministic verdict, paste-based (no GitHub App). Feasibility: diff parser + existing scanner/verifier/graph. *(implemented, Slice B)* Success: fixture diffs attribute correctly; live sample diff blocks on added secret.

**N19 Historical-finding awareness.** Problem: same issue re-reported every review. User: repeat reviewers. Workflow: store findings per project → suppress/annotate exact repeats (file+line+rule) on re-scan. Why: repeat comments destroy trust (documented for Copilot). Alternatives: vendor dedupe (opaque). Differentiation: transparent (rule,path,line-hash) matching shown to user. Feasibility: analyses already persisted. Risk: line drift false-suppression. Success: repeat-rate on re-scan fixtures drops; zero suppression of moved-code variants (conservative).

**N20 Reviewer routing suggestion.** Problem: wrong reviewer assigned → slow, shallow reviews. User: tech lead. Workflow: changed paths → graph neighbours' recent authors?? — needs git history (not ingested). Feasibility: blocked on history ingestion (see N24). Deferred honestly. Success metric would be time-to-first-review (needs prod data).

**N21 Explanation-with-evidence panel.** Problem: "the AI said so" findings get ignored. User: author. Workflow: finding → evidence line, flow chain, rule rationale, CWE link in one panel. Why: verification cost is the top complaint. Alternatives: vendor inline comments. Differentiation: deterministic evidence first, AI labelled last. Feasibility: data already in finding contract (+verification this mission). Success: time-to-decision in usability test (not yet run — flagged).

## C. Predictive quality

**I03 Regression-risk scoring (implemented inside I01).** Factorised 0–100 from breadth/direct dependents/test coverage/cycles/unknowns. Not a probability — documented as policy score. Success: monotonic sanity on fixtures; no accuracy claim.

**I06 Technical-debt trend tracking.** Problem: one-off debt scores can't show direction. User: lead. Workflow: save snapshot per release → trend of avg debt/risk/cycles with deltas. Why: improvement programmes need trajectories. Alternatives: Sonar history dashboards. Differentiation: snapshot-based, no agent install. Feasibility: persistence table + existing report. *(implemented, Slice D)* Success: owner-scoped trend endpoints + deltas tested.

**N22 Complexity-evolution tracking.** Like I06 but per-file complexity over snapshots. Feasibility: same table, per-file JSON. Deferred: needs per-file history UI; marginal over I06 today. Success: per-file sparklines (future).

**N23 Defect-prone module prediction (ML).** Problem: where will bugs cluster? Requires labelled historical defect outcomes — **no such data exists in this product**; training on synthetic labels would fabricate validity. Deferred until snapshot history + outcome logging exist. Any future model must report calibration + AUC on held-out periods. *(explicitly not claimed)*

## D. Autonomous assistance (approval-gated)

**I08 Intelligent Test Generation.** Problem: impacted modules lack tests. User: author. Workflow: pick file → AST-derived skeleton tests (arrange/act/assert TODOs) → copy/download. Why: blank-page cost. Alternatives: Copilot/Qodo test gen (LLM-written, may hallucinate APIs). Differentiation: AST-grounded signatures (real param names), honest TODOs, never persisted/applied automatically. Feasibility: Python AST now, JS lite. *(implemented, Slice C)* Success: skeletons compile-parse; placeholders explicit.

**N24 Git-history ingestion.** Problem: churn/authorship/defect history would unlock N20/N23. User: lead. Workflow: upload .git bundle or patch series → churn metrics. Feasibility: medium (safe archive handling is security-sensitive). Deferred: archive-extraction attack surface needs dedicated hardening. Success: churn table matches `git log` on fixtures.

**N25 Suggested-patch generation (existing, bounded).** Already present via LLM auto-fix (demo-labelled without key). New constraint candidate: only attach patches to *verified* findings. Feasibility: verifier now exists. Deferred to keep LLM behaviour unchanged this mission; documented as follow-up. Success: patch attach-rate on confirmed vs unconfirmed (future study).

**N26 Documentation generation from outline.** Problem: undocumented modules. User: maintainer. Workflow: outline+docstrings → stub docs per symbol. Feasibility: trivial templating; value moderate. Deferred behind I07/N16. Success: coverage % of public symbols documented.

**N27 Dependency-upgrade analysis.** Problem: upgrade risk unknown. User: lead. Workflow: manifest parse → version/constraint report (no network CVE DB without keys/feeds). Feasibility: offline parse only → shallow. Deferred. Success: accurate constraint listing on fixtures.

## E. Security intelligence

**I05 Security Dataflow Review.** Problem: pattern matches ≠ exploitable flows; FP triage cost. User: security-minded reviewer. Workflow: scan → per-finding verdict confirmed/sanitized/unconfirmed/unknown with flow chain. Why: attacks the #1 community complaint (noise) with deterministic evidence. Alternatives: Semgrep taint (needs rulesets), Snyk (SaaS). Differentiation: zero-config intra-file lite verdicts attached to existing tiers, measured on a labelled corpus. Feasibility: Python AST taint + JS line-lite. *(implemented, Slice A)* Success: 11/11 corpus agreement; 1/7 scanner-fired findings lack flow support (measured proxy).

**N28 Cross-file taint (interprocedural).** Problem: user input flows through helpers across files. User: security engineer. Workflow: repo graph + call sites → inter-file source→sink paths. Why: most real flows cross functions/files. Alternatives: CodeQL/Semgrep Pro. Feasibility: hard (escape/summary analysis); data available (snapshot). Cost: high complexity. Risk: false confidence. Success: recall on multi-file fixtures (future). Deferred as follow-up to I05.

**N29 Secret-history scanner.** Problem: leaked secret in old snapshot line. User: security. Workflow: per-line entropy/pattern scan with rotation guidance. Feasibility: patterns exist (CWE-798); history needs N24. Deferred. Success: planted-secret fixtures.

**N30 Attack-surface visualisation.** Problem: where does untrusted input enter? User: security. Workflow: graph + source/sink markers → entry-point map. Feasibility: builds on I07+I05 markers. Deferred: UI-heavy; backend markers exist. Success: mapped entries match fixtures.

## F. Engineering research

**I11 Review-rules learning loop / verification effectiveness study.** Problem: does feedback/verification actually improve triage? User: product/research. Workflow: labelled corpus → measure verifier agreement, FP-proxy share, latency; per-user rule stats already exist. Why: turns claims into numbers. Alternatives: vendor black-box benchmarks. Differentiation: reproducible local study, publishes misses. Feasibility: done this mission as the I05 study (11 cases). *(implemented as experiment, Slice A/evaluation)* Success: agreement + latency reported; limitations stated.

**I04 Architectural fitness functions.** Partially delivered inside I01 (forbidden layers, instability). Full policy-as-code (custom predicates over graph) deferred. Success: fixture violations detected (done for layers).

**I09 Dependency-risk analysis.** Manifest parsing + known-risk patterns offline. Medium value, shallow without CVE feed. Deferred. Success: fixture manifests classified.

**I12 CI Quality Gate.** Problem: findings don't block merges. User: CI owner. Workflow: POST snapshot(+diff) → policy checks with thresholds → passed/verdict JSON for pipeline branching. Why: Sonar proved the pattern; lightweight stacks lack it. Alternatives: SonarQube gate (platform), CodeRabbit pre-merge checks (SaaS, plan-gated). Differentiation: self-hostable, deterministic inputs, every check self-explaining. Feasibility: thin policy layer over I01/I02. *(implemented, Slice D)* Success: exit-contract documented; endpoint tests green.

**I13 PR auto-documentation.** Changelog/release-note drafting from diffs. Feasibility: diff parser now exists (Slice B) — summarisation is template-only deterministically. Deferred: prose quality needs LLM key + evaluation. Success: changelog entries traceable to hunks (future).

**I14 Multi-language AST parity.** Tree-sitter for TS/Java/C++ parsers. Why: regex tiers miss shapes (method chains, aliases). Cost: heavy deps; TS via esprima impossible. Deferred: needs dependency justification exercise. Success: per-language tier precision on corpus.

**I15 Developer productivity analytics.** Vanity-metric risk high; needs outcome data. Deferred/rejected for now. Success would require prod telemetry (none).

**N31 Confidence-calibrated severity.** Problem: flat severities hide uncertainty. Workflow: combine tier+verification+feedback into calibrated display confidence. Feasibility: inputs exist post-Slice A. Deferred: needs calibration data (I11-style study) before claiming calibration. Success: ECE on labelled corpus (future).

**N32 Duplicate-issue clustering.** Problem: 40 identical findings across files overwhelm. Workflow: group by root-cause signature (rule+fingerprint) with counts. Feasibility: debt.py already fingerprints duplicates. Medium value add-on. Deferred to UI phase. Success: grouping accuracy on fixtures.

*(Count: I01–I15 = 15, N16–N32 = 17, total 32 distinct candidates ≥ the required 30.)*
