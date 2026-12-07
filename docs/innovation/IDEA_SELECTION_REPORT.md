# Idea Selection Report — IntelliReview

## Scoring method

`score = 0.20·UV + 0.20·MD + 0.15·TF + 0.15·AID + 0.15·PU + 0.10·LTP + 0.05·COS`

UV user value · MD market differentiation · TF technical feasibility ·
AID AI/ML engineering depth · PU practical usefulness · LTP long-term potential ·
COS cost and operational sustainability. Assigned before the implementation
decision, not adjusted afterwards.

## Scores

| # | Idea | UV | MD | TF | AID | PU | LTP | COS | Weighted |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| I01 | Repository Intelligence | 9 | 8 | 9 | 7 | 9 | 9 | 9 | **8.50** |
| I02 | PR Review Intelligence | 8 | 7 | 8 | 7 | 8 | 7 | 8 | **7.55** |
| I05 | Security Dataflow Review | 8 | 8 | 6 | 7 | 8 | 8 | 6 | **7.45** |
| I08 | Intelligent Test Generation | 8 | 7 | 6 | 8 | 8 | 8 | 6 | **7.40** |
| I07 | Codebase Knowledge Explorer | 8 | 7 | 7 | 7 | 7 | 8 | 7 | **7.30** |
| I03 | Regression Risk Scoring | 8 | 6 | 9 | 5 | 8 | 7 | 9 | **7.25** |
| I11 | Review Rules Learning Loop | 7 | 7 | 8 | 6 | 7 | 7 | 8 | **7.05** |
| I04 | Architectural Fitness Functions | 7 | 7 | 8 | 5 | 7 | 8 | 8 | **7.00** |
| I12 | CI Quality Gate API | 7 | 6 | 9 | 3 | 8 | 7 | 9 | **6.75** |
| I06 | Technical Debt Trend Tracking | 7 | 6 | 8 | 4 | 7 | 7 | 8 | **6.55** |
| I10 | Duplicate Code Clustering | 6 | 5 | 9 | 6 | 6 | 6 | 9 | **6.40** |
| I09 | Dependency Risk Analysis | 7 | 5 | 8 | 3 | 8 | 6 | 8 | **6.25** |
| I13 | PR Auto-Documentation | 6 | 5 | 8 | 5 | 6 | 6 | 8 | **6.05** |
| I14 | Multi-Language AST Parity | 6 | 5 | 7 | 5 | 6 | 7 | 7 | **5.95** |
| I15 | Developer Productivity Analytics | 6 | 5 | 7 | 3 | 6 | 6 | 8 | **5.60** |

## Selected portfolio

### High priority
1. **I01 Repository Intelligence** (8.50) — the only idea that changes the unit of analysis from snippet to repository, and it subsumes impact, architecture and debt in one coherent report.
2. **I02 PR Review Intelligence** (7.55) — the natural next step once the graph exists; change-scoped findings.
3. **I05 Security Dataflow Review** (7.45) — the highest-value deterministic upgrade to the existing security scanner.

### Medium priority
4. **I08 Intelligent Test Generation** (7.40) — blast-radius-targeted tests.
5. **I07 Codebase Knowledge Explorer** (7.30) — onboarding on top of the same graph.

### Ambitious experimental
6. **I11 Review Rules Learning Loop** (7.05) — the most research-like: it turns stored feedback into an auditable calibration study. Chosen over I04 (7.00) because it is unique to this product's existing data and tests a hypothesis (does feedback improve severity?) rather than adding a conventional policy feature.

## Selection notes

- **I03 (7.25) is not given its own slot** because I01's impact module already delivers regression-risk scoring; counting it separately would double-count one implementation.
- I12 (6.75) is a strong follow-up but is policy plumbing over I01.
- I06 is deferred by the absence of Alembic migrations in the repository.

## Implementation decision

**I01 was implemented in this mission**, including regression-risk scoring (I03), forbidden-layer checks (part of I04) and debt scoring: `backend/repo_intel/` plus `POST /repo-intel/analyze` plus the Repo Intelligence UI page, with 27 tests. Everything else is a design only.
