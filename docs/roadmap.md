# Nexus project roadmap

**Current focus** — Planning the knowledge engine behind the [initiative library](initiative-library.md). The [Phase 3 MVP](validation/phase-3-mvp.md) is a [3D explorer](explorer.md) of real GitHub activity. Technology choices and dates for later phases remain open.

> **North Star** — Build a domain-agnostic, continuously synchronized enterprise knowledge platform that transforms fragmented organizational information into a connected, searchable, trustworthy and actionable intelligence layer.

Engineering is the first domain. The [initiative library](initiative-library.md#how-this-serves-the-north-star) maps each part of the North Star to a phase that must prove it.

A developer opens Nexus, spots a repository with recent activity and follows a change from a pull request into the files it touched. A file leads to another pull request. Each step answers one question and offers a useful next one.

## Milestones at a glance

| Phase | Key deliverable | Demonstration |
| --- | --- | --- |
| 1. Foundation | Evidence model, fictional graph and interactive prototype | Follow a known change and retrace the path |
| 2. Source ingestion | Read-only GitHub import and repeatable refresh | Inspect current repository, PR, commit and file records |
| 3. Connected knowledge | **3D GitHub explorer MVP** | Explore recent activity across real indexed repositories |
| 4. Knowledge engine | Text, graph storage, and keyword, vector and graph search over GitHub | Score search on labeled questions about real Kafka work |
| 5. Connected sources | Jira, Confluence and design documents linked into initiatives | Trace Tiered Storage across every source |
| 6. Initiative library | **Cited dossier and assistant handoff** | Learn an initiative from one page, then ask about it |
| 7. Dependency impact analysis | Package and service paths | Find consumers of a particular library version |
| 8. Hosted and enterprise readiness | Hosted deployment, access controls and measured capacity | Demonstrate recovery, revocation and cost |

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

## Phase 4 — Knowledge engine

**Outcome** — Nexus can find the right passages and connections in a large body of text, and we can measure how well it does.

**Key deliverables**

- About 50 [labeled questions](initiative-library.md#questions-the-library-must-answer) with expected evidence, written before retrieval is built.
- Text from Kafka's GitHub pull requests and repository documents, stored by revision and split by structure. An authenticated, resumable import starts with about 2,000 pull requests and grows.
- An indexed store for records, connections and vectors, chosen by benchmark. Updates, deletions and revocations change only what they affect. The explorer moves onto it.
- A domain-neutral core with an engineering pack. Repository and pull request rules leave the shared query code.
- Keyword, vector, graph and hybrid search behind one permission model, using local models through replaceable interfaces.

**Exit test** — Load unrelated engineering, policy and finance collections with no change to core contracts or retrieval code. Run all four search modes on the same questions and publish the scores, including failures. Show where the graph helps and where it does not. Change, delete and revoke source records, then compare with a clean build. Repeat with a restricted reader. Record import rate, latency and storage at each size.

## Phase 5 — Connected sources

**Outcome** — Records from different systems that belong to the same initiative are linked, with the reason for each link.

**Key deliverables**

- Read-only Jira and Confluence connectors, tested on fixtures first. Bulk import follows the [access rules](initiative-library.md#access-rules).
- Continuous synchronization for every connected source, using changed-since polling, checkpoints and scheduled reconciliation. Show how far each source is behind.
- Topics as entities. The engineering pack defines initiatives, anchored on proposals or epics. Every member is recorded, extracted or suggested.
- Entity resolution for tickets, proposals, components, repositories and people. Uncertain matches stay separate, and merges can be undone.
- Model-assisted extraction for decisions and relationships that rules miss, labeled and scored separately.

**Exit test** — Leave synchronization running, then change, move, delete and restrict records in a controlled source. Confirm that only affected knowledge changes and measure the delay. Trace Tiered Storage from its proposal through tickets to pull requests and documentation. Compare its members with a hand-checked list. Hide a sample of explicit links and measure how many are recovered and how many suggestions are wrong. Grow the import toward 100,000 records and chunks, and report what slows down.

## Phase 6 — Initiative library

**Outcome** — An engineer new to an initiative can learn it from one place and keep asking questions with the evidence attached.

**Key deliverables**

- A [dossier](initiative-library.md#what-a-dossier-contains) for each initiative with a summary, reading path, decisions, work, components, people to ask and gaps. Domain packs define the sections. Every statement cites its source.
- A needs-attention view of recorded blockers, conflicting sources, stale documents and changes since the last visit, each with evidence and a suggested next step. Nexus stays read-only.
- Questions in plain language, answered with citations or a clear statement that the sources do not say.
- Movement between the dossier, the 3D explorer and the original sources without losing your place.
- A bounded, cited context pack for assistants. Verify which Copilot product can open a session with it. Keep the pack independent of that product, check its destination before sending and support follow-up retrieval.

**Exit test** — Produce a dossier for a fictional finance or policy topic using only a different domain pack. Change a source and confirm that the dossier updates and flags it. Score answers for correctness, citation support and declining when evidence is missing. Someone unfamiliar with Kafka uses only the library to explain Tiered Storage, and the explanation is checked against its sources. Open an assistant session from the dossier and ask a follow-up without copying context. Repeat with a restricted reader and confirm that hidden records are absent from the dossier, the pack and the answers. Compare the results with ordinary vector search.

## Phase 7 — Dependency impact analysis

**Outcome** — A developer can follow a package version through the graph to decide which services to test.

**Key deliverables**

- A manifest and lockfile parser for one ecosystem in local and indexed repositories, with declared ranges and resolved versions kept separate.
- An impact view connected to the existing explorer with direct and transitive paths, dependency scope, file and revision citations, snapshot time and coverage warnings.
- Repeatable updates, deletion and permission changes, plus a documented local setup and regression suite.

**Exit test** — Verify the [versioned dependency example](../README.md#dependency-example) and run from a clean checkout against a second fictional project without editing code. Compare the results with a manual review, including a cycle, multiple versions and a missing lockfile. Replay, change and remove records. Verify that outdated or unauthorized paths disappear and that missing evidence never implies safety.

## Phase 8 — Hosted and enterprise readiness

**Outcome** — An operator has the evidence needed to decide whether a private pilot is appropriate.

**Key deliverables**

- A hosted deployment using the same interfaces as the local one, with hosted models scored on the same questions before any switch.
- Synchronization at operational scale with webhooks, plus identity mapping, access revocation, retention and deletion across evidence, graph data, vectors and caches.
- Deployment and recovery instructions, ingestion health monitoring, audit controls and failure drills.
- Security and dependency reviews, scale and cost measurements, service targets based on observed baselines, and a pilot readiness report listing remaining risks.

**Exit test** — Reproduce the benchmark on a clean deployment, recover from an interrupted sync and demonstrate revocation across every retrieval surface. Document measured limits. Private deployment requires the approvals in [Article VII](../PROJECT_CONSTITUTION.md#article-vii--portability-and-enterprise-boundaries).

## How we work through the roadmap

- Plan the active phase in detail. Keep later phases at the outcome level until the preceding demo tells us what to change.
- End each phase with a working demonstration, regression results and a decision to advance, revise or stop. Carry unresolved risks into the next review.
- Apply provenance, default-deny access and public-data boundaries from Phase 1 onward. Phase 8 validates those controls at operational scale.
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
| [Phase 4 — Knowledge engine](#phase-4--knowledge-engine) | Initiative library | Plan the knowledge engine around Apache Kafka | [#47](https://github.com/glynn-scott-hofbauer/rag-knowledge-graph/pull/47) |
