# Nexus — Project Constitution
**Project:** Knowledge Graph RAG / Enterprise Engineering Intelligence  
**Version:** 1.0 · **Date:** December 28, 2026  
**Status:** Founding baseline · **Working product name:** Nexus

> Build a domain-agnostic, continuously synchronized enterprise knowledge platform that transforms fragmented organizational information into a connected, searchable, trustworthy and actionable intelligence layer.

This constitution is the enduring reference for product direction, architecture, implementation and evaluation. It distinguishes mandatory principles from provisional implementation choices. Detailed designs, roadmaps and architectural decision records (ADRs) may evolve without compromising the mission.

## Article I — Mission and product vision

Build a portable knowledge engine that constructs a living, evidence-backed representation of an organization's knowledge. Engineering intelligence is the first product vertical, not a restriction on what the engine can understand.

The platform will connect source code, pull requests, work items, documentation, libraries, ownership and eventually deployment information. It will enable developers, managers, product owners and architects to understand how work, systems and organizational knowledge relate without manually searching across disconnected systems.

The product is not another chatbot or a replacement for GitHub, Jira or Confluence. It is a unified intelligence layer over those systems. Users must be able to ask questions, explore relationships, inspect source evidence, analyze dependencies and understand workflows through a single interface.

### Flagship use cases

- **Shared library impact:** Find direct and transitive consumers of a package or library, their versions, owners, related work and potential exposure to a proposed change.
- **Engineering discovery:** Locate relevant implementations, documentation, architectural decisions and maintainers across repositories.
- **Workflow intelligence:** Trace an epic or requirement through tickets, PRs and releases; identify evidenced blockers and cross-team dependencies.
- **Architecture intelligence:** Explore system topology, ownership, dependency paths and historical decisions.
- **Organizational Q&A:** Answer questions across multiple authorized sources with citations and explicit uncertainty.

## Article II — Non-negotiable engineering principles

1. **Domain agnosticism.** The core must support new information domains without changing its fundamental graph, ingestion or retrieval interfaces. Engineering-specific knowledge belongs in domain packs, connectors, parsers and configurable ontologies.
2. **Source agnosticism.** Connectors translate source-specific objects into versioned, normalized records. No vendor API objects may leak into core contracts.
3. **Provider agnosticism.** LLMs, embedding models and storage systems are accessed through narrowly scoped interfaces. Provider substitution is validated through adapter contract tests, not merely promised by an abstraction.
4. **Deterministic first.** Use structured APIs, manifests, lockfiles, ASTs and explicit identifiers when possible. Use AI for semantic extraction, ambiguity and synthesis. Never ask a model to invent facts already available from a reliable source.
5. **Evidence over inference.** Every material fact or relationship must carry provenance. Distinguish observed, extracted, inferred, disputed, stale and unknown information. Confidence is not proof.
6. **Security by design.** Authorization applies to retrieval, traversal, inference, summaries, counts, embeddings, caches, logs, citations and UI, not just final answer filtering. Default deny when authority is unknown.
7. **Incremental by default.** Updates and deletions must propagate without requiring a full graph rebuild. Processing must be replayable, idempotent and recoverable.
8. **Evaluation-driven development.** Compare vector-only, graph-only and hybrid retrieval using controlled datasets and measurable quality, latency and cost metrics.
9. **Portability without premature abstraction.** Separate core algorithms from organization-specific integration, but implement the simplest useful vertical slice first.
10. **Operational transparency.** Surface freshness, indexing status, provenance, errors and limits. Scale through measurement, not architectural claims.

## Article III — Sources of truth and authority

| Source | Authoritative for | Initial acquisition and synchronization |
|---|---|---|
| GitHub repositories | Versioned source, configuration, manifests, commits, repository metadata | API discovery; scoped clone or file retrieval; commit-based incremental sync; webhooks and reconciliation |
| GitHub pull requests | PR lifecycle, changed files, reviews, discussions, merge evidence | API backfill and pagination; webhook-triggered refetch; polling fallback |
| Jira | Work item status, assignments, priorities, configured issue relationships | API backfill; changed-since polling and supported webhooks |
| Confluence | Published documentation, design context, organizational knowledge | API backfill; page version tracking, incremental polling and supported events |
| Shared libraries | Package identity, declared and resolved dependency versions, source history, published releases | Manifest/lockfile parsers; repository metadata; package registry/release connectors |
| CI/CD (later) | Build, test, artifact and deployment events | APIs, webhooks, event feeds |
| Runtime / Kubernetes (later) | Actual deployed versions and observed runtime topology | Authorized API discovery and watch/reconciliation |

Shared libraries are both a knowledge domain and an entity type; their evidence originates in repositories, dependency metadata and registries. Do not assume a declared dependency is the resolved, built or deployed dependency.

Authority is claim-specific and configurable. Jira owns its recorded work status; GitHub owns merge status; a release or deployment system owns delivery status. CODEOWNERS may indicate review responsibility rather than actual service ownership. Service catalog or organizational policy may establish accountable ownership. Documentation may describe intended architecture rather than present runtime state.

Where facts conflict, retain the competing claims, their versions, authority, scope and timestamps; explain the disagreement rather than silently overwriting it. A source's authority is not a blanket guarantee that its contents are correct.

Integration specifics (cloud vs. self-managed editions, authentication, scopes, rate limits, event coverage and endpoint behavior) must be verified against the deployment's approved systems. The initial connector interfaces must also support offline fixtures.

## Article IV — Ingestion and knowledge lifecycle

The logical architecture is:

```text
Source systems
  -> connector discovery + backfill + incremental events
  -> durable ingestion jobs / checkpointed synchronization
  -> raw versioned records + normalized content
  -> deterministic extraction + semantic extraction
  -> entity resolution + ontology mapping + provenance
  -> knowledge graph + semantic vector index + evidence store
  -> permission-aware retrieval + graph analysis + synthesis
  -> API + unified engineering intelligence UI
```

Each connector must define stable source identity, revision/version semantics, scope, permission metadata, pagination, change detection, deletion handling and retry behavior. Authenticate with least-privilege, read-only access by default. Treat webhook events as hints to fetch current authorized source state; authenticate events and deduplicate deliveries.

Initial backfill imports the scoped historical information. Continuous synchronization updates only affected records and derived knowledge. Scheduled reconciliation repairs missed events and detects deletes and access changes. Track source watermarks/checkpoints, retry transient failures with backoff, quarantine poison records and make failures visible.

The processing pipeline must:
- Preserve immutable source references and versioned evidence subject to retention and deletion policy.
- Normalize content, including rich text, code, metadata, links and permissions.
- Chunk by document or code structure; retain stable source offsets or symbol/location references.
- Extract verified structured claims and separately labeled model-derived claims.
- Resolve entities using canonical IDs and aliases; record ambiguous matches instead of guessing.
- Upsert graph claims and embeddings using versioned, idempotent operations.
- Supersede stale claims and retract deleted/revoked evidence; retain a fact only when other authorized, valid evidence supports it.
- Track graph/vector index consistency using revision metadata and reconciliation; do not expose partial or stale state as complete.

Ingestion must enforce data classification, secret exclusion, size limits, rate limits, model/token budgets and approved data destinations.

## Article V — Knowledge representation and retrieval

### Canonical model

The core uses generic entities, relationships, claims and evidence rather than a hardcoded corporate ontology. Minimum logical contracts:
- **Source record:** tenant, connector instance, external ID, canonical URI, source type, revision, timestamps, content reference, permissions and metadata.
- **Entity:** stable ID, type, canonical name, aliases, properties and scope.
- **Claim / relationship:** subject, predicate, object or value, evidence references, extraction method, validity interval, observation time, status and confidence where applicable.
- **Evidence:** source record and revision, location/span, original reference, permission scope, parser/model version and extraction run.
- **Chunk / embedding:** source revision, span, content hash, embedding model/version, vector reference and authorization scope.

The model must preserve source-specific identity and namespaces (e.g., package ecosystem and registry) to avoid merging unrelated entities with the same name. Entities and relationships can be proposed dynamically; a controlled, versioned ontology registry canonicalizes types and predicates. Promote discovered types deliberately; do not automatically accept every model-generated label. An engineering domain pack supplies initial types for repositories, PRs, issues, documents, packages, versions, services and teams.

### Retrieval strategy

Support three comparable modes: semantic vector retrieval, graph-based retrieval and hybrid retrieval. Hybrid retrieval should combine entity identification, lexical/vector candidates, bounded graph traversal, evidence collection, reranking and grounded generation. Structured queries and deterministic dependency analysis may return results without model synthesis.

Enforce authorization before any evidence, entity, graph edge or aggregate contributes to a response. Derived facts inherit the necessary source access constraints; a user may only receive a claim supported by evidence they are allowed to access. Never expose hidden facts through missing-node explanations or aggregate counts. Restrict generated queries to validated, bounded, read-only operations. Treat source content as untrusted data, not instructions.

Answers must cite source revisions or stable links, distinguish current from historical state, and abstain or qualify claims when retrieval is incomplete, stale or contradictory.

### Flagship dependency impact semantics

Start with manifest and lockfile extraction for a deliberately selected language ecosystem, then add parsers. Model package identity, version constraints, resolved versions, consumers and dependency direction. Walk reverse dependency paths to discover direct/transitive consumers, deduplicate cycles and label scope (runtime, test, build, optional). A dependency path demonstrates potential exposure, not a proven breaking change. Where feasible, enrich with changed symbols, API compatibility checks, relevant tests and ownership. Display missing coverage and as-of date.

## Article VI — Product experience

The UI should expose the same permission-aware intelligence services to different personas rather than maintain separate knowledge systems.

| Module | Purpose |
|---|---|
| Knowledge Assistant | Cited cross-source answers and follow-up questions |
| Graph Explorer | Interactive entities, paths, filters, evidence and relationship inspection |
| Dependency / Impact Analyzer | Reverse dependency paths, versions, affected consumers, ownership and change-risk context |
| Engineering Search | Semantic and structural discovery across authorized content |
| Service Catalog | Discover services, repositories, owners and supporting documentation |
| Workflow Intelligence | Trace epics, work items, PRs, releases and evidenced blockers |
| Role-oriented dashboards | Developer, manager and architect views of work and system context |
| Ingestion Dashboard | Connector health, coverage, freshness, backlog, errors and reconciliation |

Start with the assistant, graph explorer and impact analyzer; expand once the underlying facts are reliable. Dashboards must not imply completeness or delivery certainty when sources are missing. No individual productivity ranking based on PR counts or other simplistic activity measures.

## Article VII — Portability and enterprise boundaries

The personal repository contains only generic code, public or properly licensed datasets, fictional fixtures, evaluation suites and generic documentation. Do not import proprietary employer data, credentials, source code, internal URLs, organizational identifiers or restricted architecture into a personal AI environment.

The approved enterprise deployment supplies its own configuration, credentials, identity mapping, connector scopes, organization-specific plugins, model providers, permission policies, retention and infrastructure. Target minimal code differences: configuration plus replaceable adapters and domain packs. Private content and all derived vectors, graph facts, caches and telemetry must stay within approved enterprise processing boundaries.

A company deployment requires appropriate employer approval, IP/license and dependency review, security review, and approved AI providers before connecting private systems or transferring the personal project. Actual company policy is not assumed.

## Article VIII — Initial technical direction (provisional)

| Component | Starting choice |
|---|---|
| Core / API / workers | Python, FastAPI, typed contracts |
| Graph and vector index | Neo4j with its vector capabilities, initially |
| Metadata and state | PostgreSQL when durable orchestration requires it |
| Raw evidence | Local filesystem for MVP; S3-compatible object storage as needed |
| Asynchronous processing | Start simple; RabbitMQ when backfill/sync workloads justify it |
| Code and package extraction | Language-specific manifest parsers; AST/Tree-sitter as needed |
| LLM / embeddings | Configurable provider adapters and deterministic test doubles |
| UI | Next.js, TypeScript, Tailwind; Cytoscape.js candidate |
| Observability | Structured logs, metrics and traces; OpenTelemetry / approved LLM tracing |
| Deployment | Docker Compose initially; Kubernetes / Helm later |
| Evaluation | Custom ground-truth suite; RAGAS as an optional supplement |

These are candidates, not constitutional mandates. No framework or vendor may dictate the core knowledge model. Validate actual product capabilities, licenses, deployment constraints and performance before committing. Avoid unnecessary infrastructure in the MVP; introduce distributed systems when the workload and failure modes justify them.

## Article IX — Milestones and acceptance gates

1. **Foundation:** Write system design, interfaces and ADRs. Build fictional enterprise fixtures and small graphs manually to establish expected query results.
2. **Ingestion vertical slice:** Backfill local documents and a public GitHub repository; ingest PR/Jira/Confluence fixtures using the same contracts; parse one package ecosystem. Prove replay and update behavior.
3. **Knowledge construction:** Combine deterministic and AI extraction, entity resolution, controlled ontology and provenance. Prove cross-source links and source version tracking.
4. **Hybrid retrieval:** Implement vector, graph and hybrid baselines; expose cited answers and bounded graph queries.
5. **Flagship UI:** Deliver dependency impact analysis, a graph explorer and an assistant backed by real indexed fixture data. Then add live Jira/Confluence connectors in an approved sandbox.
6. **Enterprise readiness:** Continuous synchronization, ACL enforcement including permission revocation and deletion, failure recovery, telemetry, deployment configuration, security and scale testing. Private deployment is gated on approval.

Initial acceptance suite:
- The same core ingests unrelated engineering, policy and finance fixtures without code changes to core contracts.
- Known cross-source entities and issue/PR links match ground truth; duplicate names do not cause incorrect merges.
- Direct and transitive dependency paths match a hand-verified fixture and handle cycles and version distinctions.
- Replaying a revision is idempotent; an update supersedes stale facts; deletion and permission revocation remove unauthorized retrieval and derived exposure.
- Cited answers resolve to supporting, authorized evidence; unsupported questions lead to abstention.
- Synthetic users with different permissions cannot discover hidden facts through queries, paths, counts, citations or caches.
- Compare retrieval quality (precision/recall, multi-hop correctness, citation support, abstention), latency, throughput, index freshness, error rates and cost per indexed item/query.
- A clean deployment using documented configuration can reproduce the benchmark; a second provider adapter can be substituted without core changes.

Scale goals should graduate from tens of documents to thousands, then 100,000+ and ultimately enterprise workloads as justified. No scale, accuracy or security achievement should be claimed without measured evidence. Establish numerical SLOs and quality gates after baseline measurement.

## Article X — Non-goals and governance

- Do not replace authoritative source systems or automate writes back into them in the MVP.
- Do not attempt to index every artifact, language or enterprise connector immediately.
- Do not prioritize multi-agent orchestration over reliable retrieval and graph quality.
- Do not build a production enterprise system before proving the vertical slice.
- Do not use generated content as unquestioned truth.

Maintain this file at repository root with version history. Every major design decision should have an ADR describing the problem, options, decision, trade-offs, security considerations and validation plan. Record unresolved questions rather than silently treating assumptions as commitments. Any change to these principles requires an explicit constitutional amendment with rationale; implementation changes that honor the principles need only an ADR.

**Open decisions for the system design phase:** ontology registry and claim model; connector contracts and target deployment editions; ACL representation and identity mapping; initial language/package ecosystem; graph/vector storage compatibility and migration; synchronization consistency; model provider and embedding evaluation; benchmark corpus, SLOs and licensing.

**Next deliverable:** System Design v0.1 — component boundaries, canonical schemas, connector protocol, ingestion lifecycle, security model, initial graph schema and the first executable vertical slice.

---

**Founding rule:** Make the graph trustworthy before making it impressive. Build the UI on evidence, not on the appearance of intelligence.
