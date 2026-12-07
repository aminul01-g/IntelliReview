# Market Research — IntelliReview

Research gathered during this mission on AI code review and repository intelligence.

## Competitive landscape (public capabilities, 2026)

| Product | What it does | Strength | Limitation |
|---|---|---|---|
| **CodeRabbit** | PR review with 50+ linters orchestrated, summaries, chat | Fast, broad integrations, free for OSS | Diff-focused; no repo-wide impact model; no debt tracking |
| **Qodo** | Multi-agent review + test generation (PR-Agent lineage) | Context engine, test workflow | Credit-metered; proprietary context |
| **Greptile** | Full-repository indexed review | Whole-repo context catches cross-file breakage | Opaque model output; no deterministic report |
| **Graphite** | Stacked PRs + AI reviews | Workflow fit for stacked PRs | GitHub-only, diff-focused |
| **SonarQube** | Static analysis, 6,500+ rules, quality gates, compliance mapping | Deep deterministic rules; merge blocking | Not conversational; technical-debt tracking is its own product surface; LOC pricing |
| **CodeScene** | Behavioural code analysis: hotspots, Code Health, knowledge distribution | Genuinely repo-wide and historical | Not a security scanner; needs git history; closed models |
| **DeepSource** | Rule engine hybrid + autofix | Fix generation | Not architecture-aware |
| **GitHub Copilot Review** | Native PR review | Ubiquity | Diff-focused |

## Evidence about quality

- **Martian Code Review Bench** (Feb 2026, 200k+ PRs, refreshed monthly): *no tool
  found more than 63% of known issues*. This is the empirical case for treating AI
  review as a first filter, not a gate, and for pairing it with deterministic checks.
- Comparisons consistently split tools into "PR summarisation" and "deep static plus
  AI", noting they **fail differently** and most teams run both.
- Review-noise complaints are common for diff-only tools on large PRs; repo-wide
  context has "a materially higher ceiling on feedback quality".
- CodeScene is praised precisely for focusing refactoring where it pays (hotspots),
  and criticised for a steep learning curve and limited language support in autofix.

## Feature classification for our ideas

| Idea | Classification | Evidence |
|---|---|---|
| I01 Repository Intelligence | **Meaningful improvement / differentiated technical approach.** Pieces exist across SonarQube (rules), CodeScene (hotspots) and Greptile (repo context), but a single deterministic impact + architecture + debt report with factorised explanations is our specific angle. **Not claimed globally unique.** | CodeScene, SonarQube, Greptile, Martian bench |
| I02 PR Review Intelligence | **Already a standard feature** in competitors; our improvement is change-scoped deterministic findings. | CodeRabbit, Qodo |
| I05 Security Dataflow Review | **Meaningful improvement** over regex scanning; taint analysis is standard in SAST but not in this product. | SonarQube, Semgrep |
| I08 Intelligent Test Generation | **Already a standard feature** in Qodo/DeepSource; blast-radius targeting is the differentiator. | Qodo |
| I07 Knowledge Explorer | **Differentiated experience** for onboarding; overlaps CodeScene knowledge maps. | CodeScene |
| I11 Rules Learning Loop | **Potentially novel** as a transparent calibration dashboard; feedback-driven severity exists in this repo already. | Repo capability |
| I04 Fitness Functions | **Standard concept** (ArchUnit-style) but rarely integrated into a review product. | SonarQube architecture rules |

## Underserved needs

1. **Explainable repo-wide risk** before merging, not just diff comments.
2. **Architecture drift detection** in small teams without enterprise tooling.
3. **One report** that a reviewer can act on, with deterministic findings separated
   from AI suggestions.
4. **Debt prioritisation** without requiring a behavioural-analysis subscription.

## Differentiation and risks

Our position: deterministic, explainable repository intelligence that complements an
existing AI reviewer. The risk is being perceived as "another dashboard" if the impact
analysis is not actionable; the mitigation is a concrete "affected tests + risk factors"
output and a CI gate design. We do not claim to beat SonarQube on rules or CodeScene on
history; we claim a coherent, open workflow for small teams.
