# Nexus project roadmap

**Current focus** — Reviewing the [Phase 3 MVP](validation/phase-3-mvp.md), a [3D explorer](explorer.md) of real GitHub activity. Dates for later phases remain open.

A developer opens Nexus, spots a repository with recent activity and follows a change from a pull request into the files it touched. A file leads to another pull request. Each step answers one question and offers a useful next one.

## Milestones at a glance

| Phase | Key deliverable | Demonstration |
| --- | --- | --- |
| 1. Foundation | Evidence model, fictional graph and interactive prototype | Follow a known change and retrace the path |
| 2. Source ingestion | Read-only GitHub import and repeatable refresh | Inspect current repository, PR, commit and file records |
| 3. Connected knowledge | **3D GitHub explorer MVP** | Explore recent activity across real indexed repositories |
| 4. Dependency impact analysis | Package and service paths | Find consumers of a particular library version |
| 5. Retrieval and evaluation | Cited answers and retrieval benchmarks | Compare graph, vector and hybrid results |
| 6. Integrated product | Connected explorer, analyzer and assistant | Follow a question through source evidence and work items |
| 7. Enterprise readiness | Operations, access controls and pilot assessment | Demonstrate recovery and measured capacity |

The first three phases build toward one product. The prototype tests navigation, the importer establishes real evidence, and the MVP combines them. The [MVP plan](mvp-plan.md) defines the release test. Later work builds on the same graph.

## Phase 1 — Foundation

**Outcome** — A developer can explore a fictional example and explain how each visible relationship is supported.

**Key deliverables**

- System Design v0.1 and decision records covering source identity, revisions, permissions, the connector protocol and the first graph queries.
- A fictional dataset with multiple repositories, pull requests, commits, overlapping file paths, evidence links and hand-checked results for different readers.
- A 3D interaction prototype with a repository overview, activity panel, selectable neighbors, breadcrumbs and a way home. Test the same navigation in a list.

**Exit test** — Starting at the overview, find a recent change, open its PR, pick a changed file and discover an earlier PR touching that file. Return to the original viewpoint. Verify that the expected paths differ correctly for two readers in the query tests.

## Phase 2 — Source ingestion

**Outcome** — A scoped set of public GitHub repositories supplies real, refreshable data for the explorer.

**Early feedback** — Use [Nexus on its own public repository](nexus-live.html) to try the Phase 3 navigation flow. Record a confusing path, the expected destination and the observed result. Feed those findings into the next iteration. The [browser experiment](adr/0005-live-repository-trial.md) leaves the connector and authorization exit tests open.

**Key deliverables**

- A read-only connector for repository metadata, recent open, closed and merged PRs, their commits and changed file paths. Preserve source links, revision IDs, event times and import times.
- A bounded initial import, incremental refresh, pagination, checkpoints, retries, reconciliation and handling for deleted or inaccessible sources. Show freshness and incomplete coverage.
- A repeatable import test, plus local document and fictional Jira, Confluence and PR adapters exercising the same contracts. Check portability with policy and finance samples. Keep these other sources outside the first explorer view.

**Exit test** — Import two public repositories and check selected records against GitHub. Interrupt and resume an import. Replay a batch and simulate a change, deletion and access loss. Compare visible records with a clean import of the final snapshot.

**Verification** — The [Phase 2 exit report](validation/phase-2-exit.md) records the two public imports and the repeatable failure and recovery checks.

## Phase 3 — Connected knowledge and 3D explorer MVP

**Outcome** — Someone unfamiliar with a repository can find what changed recently, inspect the evidence and discover related work without knowing what to search for.

**Key deliverables**

- Versioned, scoped identities and evidence-backed relationships for repositories, PRs, commits and file paths. Preserve ambiguity and separate identically named files across repositories.
- A navigable 3D landscape of repository clusters. Highlight recent activity, reveal neighbors on selection and keep the layout stable as the user explores. Provide search, keyboard navigation, reduced motion and a list alternative.
- A detail panel with recent changes, PR states, changed files, commits, source links and last refresh time. Keep a navigable trail across selections.
- A labeled set of relationship tests, including explicit issue references, contradictory evidence and absent links. Keep inferred relationships separate from verified ones.

**Exit test** — Complete the [MVP walkthrough](mvp-plan.md#release-walkthrough) on real indexed GitHub data. Refresh after a change and verify that the view updates without duplicates, lost context or information leaking across readers.

**Verification** — The [MVP release report](validation/phase-3-mvp.md) records the walkthrough, measurements and known gaps.

**Release boundary** — Ship the GitHub experience here. Additional source views, package analysis, model-assisted extraction and natural-language answers can follow. A shared file establishes overlap, not intent or causation.

## Phase 4 — Dependency impact analysis

**Outcome** — A developer can follow a package version through the graph to decide which services to test.

**Key deliverables**

- A manifest and lockfile parser for one ecosystem in local and indexed repositories, with declared ranges and resolved versions kept separate.
- An impact view connected to the existing explorer with direct and transitive paths, dependency scope, file and revision citations, snapshot time and coverage warnings.
- Repeatable updates, deletion and permission changes, plus a documented local setup and regression suite.

**Exit test** — Verify the [versioned dependency example](../README.md#phase-4-example) and run from a clean checkout against a second fictional project without editing code. Compare the results with a manual review, including a cycle, multiple versions and a missing lockfile. Replay, change and remove records. Verify that outdated or unauthorized paths disappear and that missing evidence never implies safety.

## Phase 5 — Retrieval and evaluation

**Outcome** — Users can ask questions in plain language and verify the answers.

**Key deliverables**

- Separately labeled model-assisted extraction for ambiguous text, checked against the hand-labeled examples.
- Graph-only, vector-only and hybrid retrieval over the same corpus, with bounded queries and a common permission model.
- Cited answers that distinguish observed facts from inference and explain uncertainty or abstain when evidence is inadequate.
- A reproducible benchmark covering precision, recall, multi-hop correctness, citation support, abstention, latency and cost. Validate a second provider adapter against the same contracts.

**Exit test** — Run all three approaches on the same labeled questions for readers with different access. Publish the results in the project evaluation report, including failures. Choose a retrieval method per question type from the measurements. Reject any approach that exposes hidden facts.

## Phase 6 — Integrated product

**Outcome** — A user can investigate a change from a single workspace without losing the supporting evidence.

**Key deliverables**

- Connect the existing 3D explorer and impact analyzer to the knowledge assistant. Carry the selected repository, revision and evidence across views.
- Navigation from an answer to a path to the original source revision, with freshness, coverage and uncertainty visible throughout.
- An end-to-end demonstration on indexed fixtures. After that passes, validate read-only Jira and Confluence connectors in an approved sandbox when available.

**Exit test** — Start with a question about a library change, inspect the affected services, open the related work item and verify a cited source. Repeat with restricted access across all three views. Report fixture and live integration results separately.

## Phase 7 — Enterprise readiness

**Outcome** — An operator has the evidence needed to decide whether a private pilot is appropriate.

**Key deliverables**

- Continuous synchronization, identity mapping, access revocation, retention and deletion across evidence, graph data, vectors and caches.
- Deployment and recovery instructions, ingestion health monitoring, audit controls and failure drills.
- Security and dependency reviews, scale and cost measurements, service targets based on observed baselines, and a pilot readiness report listing remaining risks.

**Exit test** — Reproduce the benchmark on a clean deployment, recover from an interrupted sync and demonstrate revocation across every retrieval surface. Document measured limits. Private deployment requires the approvals in [Article VII](../PROJECT_CONSTITUTION.md#article-vii--portability-and-enterprise-boundaries).

## How we work through the roadmap

- Plan the active phase in detail. Keep later phases at the outcome level until the preceding demo tells us what to change.
- End each phase with a working demonstration, regression results and a decision to advance, revise or stop. Carry unresolved risks into the next review.
- Apply provenance, default-deny access and public-data boundaries from Phase 1 onward. Phase 7 validates those controls at operational scale.
- Consider service catalogs, workflow dashboards, additional ecosystems and runtime integrations as follow-on work when a demonstrated user need justifies them.

The [system design draft](system-design-v0.1.md) and [MVP checklist](mvp-plan.md) support Phases 1–3. The [project constitution](../PROJECT_CONSTITUTION.md) remains the authority for principles and acceptance criteria.

## Work index

Follow a feature across phases using the same name in each row. Open the linked pull request for review discussion, checks and merge status. See the [agent instructions](../AGENTS.md) for how to record a change.

| Phase | High-level feature | Fixture work | PR to `main` |
| --- | --- | --- | ---: |
| [Phase 1 — Foundation](#phase-1--foundation) | 3D GitHub explorer | P1-F02-W01 Write the fictional repository history and two-reader answer key | [#13](https://github.com/glynn-scott-hofbauer/rag-knowledge-graph/pull/13) |

| Phase | High-level feature | Change | PR to `main` |
| --- | --- | --- | --- |
| [Phase 1 — Foundation](#phase-1--foundation) | 3D GitHub explorer | P1-F01-W01 Finalize System Design v0.1 and record the offline architecture | [#12](https://github.com/glynn-scott-hofbauer/rag-knowledge-graph/pull/12) |
| [Phase 1 — Foundation](#phase-1--foundation) | 3D GitHub explorer | P1-F01-W02 Implement the minimal offline contracts and test entry point | [#17](https://github.com/glynn-scott-hofbauer/rag-knowledge-graph/pull/17) |
| [Phase 1 — Foundation](#phase-1--foundation) | 3D GitHub explorer | Plan the MVP and prototype repository navigation | [#1](https://github.com/glynn-scott-hofbauer/rag-knowledge-graph/pull/1) |
| [Phase 1 — Foundation](#phase-1--foundation) | 3D GitHub explorer | P1-F04-W01 Make the prototype explain each relationship and restore the original view | [#14](https://github.com/glynn-scott-hofbauer/rag-knowledge-graph/pull/14) |
| [Phase 1 — Foundation](#phase-1--foundation) | 3D GitHub explorer | P1-F04-W02 Support the same exploration journey by keyboard and list | [#16](https://github.com/glynn-scott-hofbauer/rag-knowledge-graph/pull/16) |
| [Phase 2 — Source ingestion](#phase-2--source-ingestion) | 3D GitHub explorer | P2-F09-W01 Exercise the connector contract with documents and fictional work sources | [#31](https://github.com/glynn-scott-hofbauer/rag-knowledge-graph/pull/31) |
| [Phase 2 — Source ingestion](#phase-2--source-ingestion) | 3D GitHub explorer | P2-F06-W01 Explore Nexus’s own GitHub activity and copy navigation trails | [#18](https://github.com/glynn-scott-hofbauer/rag-knowledge-graph/pull/18) |
| [Phase 2 — Source ingestion](#phase-2--source-ingestion) | 3D GitHub explorer | P2-F07-W01 Import a bounded window of public GitHub repository activity | [#32](https://github.com/glynn-scott-hofbauer/rag-knowledge-graph/pull/32) |
| [Phase 1 — Foundation](#phase-1--foundation) | 3D GitHub explorer | P1-F02-W02 Load the offline reference fixtures | [#19](https://github.com/glynn-scott-hofbauer/rag-knowledge-graph/pull/19) |
| [Phase 2 — Source ingestion](#phase-2--source-ingestion) | 3D GitHub explorer | P2-F08-W01 Persist source records with transactional checkpoints | [#30](https://github.com/glynn-scott-hofbauer/rag-knowledge-graph/pull/30) |
| [Phase 1 — Foundation](#phase-1--foundation) | 3D GitHub explorer | P1-F03-W01 Build bounded, evidence-backed explorer queries | [#21](https://github.com/glynn-scott-hofbauer/rag-knowledge-graph/pull/21) |
| [Phase 1 — Foundation](#phase-1--foundation) | 3D GitHub explorer | P1-F03-W02 Verify reader isolation and same-revision access revocation | [#22](https://github.com/glynn-scott-hofbauer/rag-knowledge-graph/pull/22) |
| [Phase 2 — Source ingestion](#phase-2--source-ingestion) | 3D GitHub explorer | P2-F07-W02 Wire the bounded import into a local command with coverage reporting | [#33](https://github.com/glynn-scott-hofbauer/rag-knowledge-graph/pull/33) |
| [Phase 2 — Source ingestion](#phase-2--source-ingestion) | 3D GitHub explorer | P2-F08-W02 Resume incremental refresh after interruption and rate limits | [#34](https://github.com/glynn-scott-hofbauer/rag-knowledge-graph/pull/34) |
| [Phase 2 — Source ingestion](#phase-2--source-ingestion) | 3D GitHub explorer | P2-F08-W03 Reconcile deleted and inaccessible public records | [#35](https://github.com/glynn-scott-hofbauer/rag-knowledge-graph/pull/35) |
| [Phase 2 — Source ingestion](#phase-2--source-ingestion) | 3D GitHub explorer | P2-F10-W01 Run the Phase 2 exit test on two public repositories | [#36](https://github.com/glynn-scott-hofbauer/rag-knowledge-graph/pull/36) |
| [Phase 3 — Connected knowledge](#phase-3--connected-knowledge-and-3d-explorer-mvp) | 3D GitHub explorer | P3-F11-W01 Answer explorer queries from the imported GitHub database | [#43](https://github.com/glynn-scott-hofbauer/rag-knowledge-graph/pull/43) |
| [Phase 3 — Connected knowledge](#phase-3--connected-knowledge-and-3d-explorer-mvp) | 3D GitHub explorer | P3-F12-W01–W03 Open the 3D explorer on indexed data, with search, trail, list and refresh | [#44](https://github.com/glynn-scott-hofbauer/rag-knowledge-graph/pull/44) |
| [Phase 3 — Connected knowledge](#phase-3--connected-knowledge-and-3d-explorer-mvp) | 3D GitHub explorer | P3-F11-W02 Resolve explicit issue references and label uncertain links | [#45](https://github.com/glynn-scott-hofbauer/rag-knowledge-graph/pull/45) |
| [Phase 3 — Connected knowledge](#phase-3--connected-knowledge-and-3d-explorer-mvp) | 3D GitHub explorer | P3-F13-W01 Run the MVP release walkthrough and record the result | [#46](https://github.com/glynn-scott-hofbauer/rag-knowledge-graph/pull/46) |
