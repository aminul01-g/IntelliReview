# IntelliReview — Idea Catalog, Cycle 2 (remaining + newly-unblocked ideas)

**Date:** 2026-12-09. Cycle-1 catalog (`INTELLIREVIEW_IDEA_CATALOG.md`, 32 ideas)
is preserved; items implemented since are marked done. This catalog lists
only ideas still open, plus newly unblocked ones. Field order: Problem ·
Workflow · Differentiation hypothesis · Feasibility · Risks · Success criteria.

## Implemented since cycle 1 (not re-proposed)

I02 diff review · I05+N28 verification/cross-file · I07 explorer · I08 test
suggestions · I12+I06 gate/snapshots · N19 repeat awareness · N24 git-history
(paste-text slice) · N31 evidence-strength labels (categorical step).

## Open candidates

**C2-01 Repository onboarding brief (N16).** Problem: first contact with a
repo costs hours of archaeology. Workflow: snapshot → brief (entry points,
module map, fan-in hubs, cycles, top debt, test map, unresolved imports),
every line citing graph/debt facts. Alternatives: LLM repo summaries
(unverifiable), README archaeology. Feasibility: high — pure composition of
existing report/graph/symbols. Risk: shallow briefs. Success: fixture brief
marks known entry/hubs/cycle; every claim carries an evidence field.

**C2-02 Probable dead-code / orphan classification (N17).** Problem:
architecture rows say "fan-in=0" without distinguishing entry scripts, tests,
framework-discovered modules from probable dead code. Workflow: classify each
zero-importer file (entry-named / test / `__init__` / probable-orphan) with
reason. Alternatives: vulture/knip (per-language, local installs).
Differentiation: cross-language in one snapshot pass, conservative labelling.
Risk: false positives via dynamic loading — mitigated by "probable" language
+ reasons. Success: fixtures classify correctly incl. entry/test exemptions.

**C2-03 API-surface change detector (N18).** Problem: signature changes break
callers silently. Workflow: before/after module → public-symbol signature
diff (removed symbol, removed/renamed/reordered param, new required param)
+ importers of the module from the after-snapshot graph. Alternatives:
language-specific api-diff tools (no caller impact). Feasibility: Python AST
now; JS documented as unsupported. Risk: dynamic dispatch invisible. Success:
fixture breaks detected with caller lists; additions classified non-breaking.

**C2-04 Attack-surface map (N30).** Problem: nobody can list where untrusted
input enters a snapshot. Workflow: per-file entry markers (HTTP route
decorators, `input()`/`request.*`/`sys.argv` sources, CLI mains) + scanner
sink types, grouped by file with lines. Alternatives: manual grep. Feasibility:
AST/regex markers over existing substrate. Risk: framework variance →
conservative marker set, labelled heuristic. Success: fixtures surface known
routes/sources; counts traceable to lines.

**C2-05 Reviewer routing from author history (N20, newly unblocked).**
Problem: wrong/no reviewer → slow shallow review. Workflow: pasted git log +
changed paths (+ snapshot neighbours) → authors ranked by touches/churn on
changed files, then importers, counts shown. Alternatives: CODEOWNERS
(static), GitHub suggestions (platform-bound). Risk: ranking ≠ availability/
expertise — labelled suggestion only. Success: fixture ranks the historical
author of changed files first with evidence counts.

**C2-06 Dependency manifest hygiene (I09/N27-lite).** Problem: manifests rot
(unpinned, VCS/URL deps, duplicates, wildcards). Workflow: paste
`requirements.txt`/`package.json` → per-dep classification + counts.
**Explicitly not CVE scanning** (no feed/key): hygiene only. Alternatives:
Dependabot/Snyk (hosted, network). Risk: shallow without CVE data — stated.
Success: fixtures classify pinned/range/vcs/url/duplicate correctly.

**C2-07 Changelog draft from diff (I13, template-only).** Problem: release
notes archaeology. Workflow: unified diff → grouped Added/Changed/Removed
entries per file with symbol names from added/removed def/class lines, each
entry traceable to a hunk. Alternatives: LLM summaries (unverifiable),
release-please (commit-convention-bound). Risk: noisy symbol extraction →
conservative `def/class/function` line patterns. Success: fixture diff yields
entries whose files/symbols match the diff; empty diff → explicit empty draft.

**C2-08 Per-file complexity evolution (N22).** Needs per-file snapshot
persistence (model change). Deferred: DB schema work outweighs value this cycle.

**C2-09 Duplicate-issue clustering (N32).** Findings are already deduped at
(rule,line); cross-file clustering UI is marginal over debt duplicate groups.
Deferred.

**C2-10 Stub documentation generation (N26).** Templated doc stubs from
outlines. Deferred behind C2-01 (brief subsumes orientation value).

**C2-11 Secret-history scan (N29).** Requires pasted patch history ingestion;
heavy + FP-prone. Deferred honestly.

**C2-12 Defect prediction (N23).** Still no labelled outcomes. Deferred —
churn ingestion is prerequisite data, not a training set.

**C2-13 Embeddings/RAG retrieval.** No labelled retrieval set; lexical explorer
shipped. Deferred.

**C2-14 Calibrated confidence probabilities (N31 full).** Needs larger
labelled corpus. Deferred; categorical labels already shipped.
