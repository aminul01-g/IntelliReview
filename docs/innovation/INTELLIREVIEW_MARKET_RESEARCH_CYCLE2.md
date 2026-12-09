# IntelliReview — Market Research Refresh (Innovation Cycle 2)

**Date:** 2026-12-09. Refresh of `INTELLIREVIEW_MARKET_RESEARCH.md` (cycle 1);
only deltas and sources checked this cycle are recorded. No claim below
asserts a globally unique capability.

## What changed in the market since cycle 1

- **GitHub Copilot code review now gathers full-project context** and applies
  repository/path custom instructions (`.github/copilot-instructions.md`) —
  i.e. repo-wide context, cycle 1's "repo context is rare" observation is now
  table stakes at GitHub scale. (GitHub Docs, accessed 2026-12-09:
  docs.github.com/en/copilot/concepts/agent-capabilities/agent-powered-workflows-and-operations/code-review)
- **PR-bot pricing is per-seat and nontrivial:** publicly listed tiers for
  CodeRabbit run roughly $24–$72/developer/month (annual billing) depending
  on plan, with per-review counting on some tiers; Qodo positions on
  unlimited reviews. Figures are vendor/Secondary-listed as of late 2026 and
  will drift — cited here only to establish that hosted PR review is a
  recurring per-seat cost, not a one-off.
- **Trust gap persists:** Sonar's 2025 survey (reported by The Register,
  2026-01-09) found 96% of developers believe AI-generated code isn't
  functionally correct while only 48% say they always check it. Evidence and
  provenance (IntelliReview's `source` tiers + verification stamps) speak
  directly to this gap; unverifiable LLM comments do not.

## Competitor capability deltas relevant to cycle-2 selection

| Product class | Now offers | Still requires | Gap IntelliReview can serve |
|---|---|---|---|
| GitHub Copilot review | Full-repo context, custom instructions, auto re-review | GitHub repo + Copilot seats; LLM68 output | Offline/paste workflow; deterministic verdicts |
| CodeRabbit / Qodo / Greptile | Context-graph PR review, learnings, test gen., triage queues | GitHub/GitLab integration, per-seat billing | No-integration local analysis; CI-gate JSON; churn/routing from plain-text git log |
| SonarQube/Cloud, DeepSource, Codacy | Quality gates, architecture rules, debt trends | Platform install/seats; server-side scanning | Paste-based snapshot; factorised risk shown with factors |
| Semgrep / Snyk Code | Taint SAST, dependency CVE intel | Rulesets/accounts; network feeds for CVE | Zero-config intra/cross-file verification with visible flow chains |

**Unvalidated assumptions (labelled as such):** (a) that paste-based,
no-GitHub-App workflows matter to teams who cannot/will not install PR bots —
plausible for OSS/air-gapped/small teams, not measured here; (b) that
author-history reviewer ranking is wanted — N20 was deferred in cycle 1 for
data reasons, not demand evidence.

## Cycle-2 differentiation thesis (narrow, testable)

Hosted bots are moving up-stack (repo context, learnings, agents). The
defensible residual niche for a small self-hostable tool is **deterministic,
evidence-cited, integration-free** analysis whose every number can be
recomputed locally: onboarding briefs whose lines cite graph facts,
API-break verdicts from AST signatures, attack-surface maps from parser
markers, manifest hygiene from the files themselves, and reviewer hints
derived from pasted git history with counts shown. Cycle 2 builds exactly
that layer; it does not chase LLM PR-bot parity.
