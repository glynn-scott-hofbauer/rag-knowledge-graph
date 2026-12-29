# Nexus system design v0.1

**Draft for the [MVP plan](mvp-plan.md).** The [constitution](../PROJECT_CONSTITUTION.md) governs the project. The interfaces below are proposals to test with fictional data. Record major choices in architecture decision records (ADRs) as we adopt them.

## From source to explorer

1. A **connector** reads an explicitly selected source and yields versioned records. For offline tests a local fixture supplies revisions, permissions, and an observation time so a test can replay the same sequence offline.
2. An **extractor** turns a record into claims with precise evidence locations. Domain-specific parsing and vocabulary live here. The core never needs to import a vendor SDK.
3. A **store** tracks the current revision and supporting evidence per source. It exposes a read view scoped to the caller and tenant.
4. A **query** operates only on that view. It returns structured results with supporting references, an as-of time, and any limits that the caller is allowed to see.
5. The **3D explorer and equivalent list** render the same results. The browser receives only authorized results and excerpts. It has no direct access to the unrestricted store.

## Minimum contracts

| Object | Fields to exercise in the first tests |
| --- | --- |
| Source record | Tenant, connector instance, external ID, canonical URI, source type, revision, source and observation times, content reference, permissions, metadata |
| Entity | Scoped stable ID, type, canonical name, aliases and properties |
| Claim | Subject, predicate, object or value, evidence IDs, extraction method, observation time, validity interval, status and optional confidence |
| Evidence | Source key and revision, location in the original, original reference, permission scope, extractor version and run ID |
| Request | Tenant, trusted reader identity, query parameters and traversal limits |

A source key is the tuple of tenant, connector instance and external ID. A revision identifies a snapshot of that source. The fixture runner supplies synthetic identities for tests only. A deployed service would need authenticated identity mapping.

## Changes and access

The offline connector returns an ordered batch of upserts, permission changes and deletions plus a next checkpoint. Publish a batch and its checkpoint together. If validation fails, leave the checkpoint unchanged and flag the affected scope as unavailable. A retry must yield the same current facts as a single successful run.

Apply permission changes even when the content revision is unchanged. On replacement or deletion, retract support supplied by the old revision. Keep a claim visible only if current, authorized evidence still supports it. Replaying an older batch must never restore withdrawn access.

Deny unknown identities or missing permission information. Filter evidence before constructing candidate entities, paths, counts or citations. Test this by comparing a restricted reader's result with the result from a dataset where the forbidden record never existed. Include warnings and captured logs in the comparison. Keep shared result caches out of the first release.

## First executable path

Use fictional records in Phase 1, a read-only GitHub adapter in Phase 2 and the same query interfaces for the indexed explorer in Phase 3. The [concept](explorer-concept.html) contains synthetic examples directly in the browser to try the interaction. It exercises no access controls. Keep that shortcut out of the application.

### Ingestion

- Configure an explicit set of public repositories and a history window. Capture repository metadata, PRs of all states updated in that window, associated commits and changed paths. Keep event timestamps, revision references, source links and retrieval times separate.
- Fetch bounded pages and checkpoint each successfully applied batch. Track coverage independently for PRs, commits and files. Distinguish a complete empty list from missing pages, a rate limit or a failed fetch.
- Re-fetch changes with an overlap window and deduplicate by scoped source identity and revision. Reconcile periodically for missed events and access changes. Retire unsupported relationships when a PR's commit list changes. Never infer deletion from a partial page.
- Keep credentials on the server. Validate source destinations and render untrusted titles and paths as plain text. Do not ingest secrets or publish fetched records into this repository.

### Engineering graph

| Relationship | Identity and supporting evidence |
| --- | --- |
| Repository contains PR | Source instance and stable repository ID plus PR number. Link to the observed PR revision |
| PR includes commit | Repository and full commit ID. Retain the PR revision at which the membership was observed |
| PR changed file path | Repository and exact path in the PR change list, with base and head revisions and change type |
| PR references issue | An explicit, resolved reference scoped to the target repository. A mention alone does not establish closure |

The generic core stores these as claims. The engineering domain supplies their names and matching rules. Keep a file occurrence at a revision distinct from the path used to look up related PRs. A shared path can refer to different files over time. Show the overlap as “also changed this path”. Only connect renamed paths when the source provides evidence. Do not infer a commit changed every file in its containing PR.

### Read-only queries

| Query | Response after authorization |
| --- | --- |
| Overview | Bounded page of repositories, last observed activity, coverage and refresh time |
| Repository activity | Recent PRs ordered by update time then stable ID, with state, author, timestamp and next cursor |
| Neighborhood | Selected entity, one page of typed adjacent relationships, reason and evidence link for each |
| Path history | PRs changing the exact path in the same repository, excluding the starting PR, ordered by recent activity |

Apply authorization before sorting, aggregating or computing visual weight. Limit expansion per request and validate all entity IDs and cursors. Distinguish incomplete coverage from no matching visible records. Use the same response for absent and unauthorized entities.

### Presentation and refresh

Render an overview from visible repository IDs with stable positions. Derive activity cues from authorized events relative to the displayed snapshot. Fetch one neighborhood at a time and preserve the user's camera, focus and panel scroll in local history. Support search, keyboard navigation, a list alternative and reduced motion. The graph and list consume the same results.

On refresh, update by stable ID. Keep unchanged nodes still and animate new events once. On an identity or access change, clear stale selections, scene buffers, history and cached details, discard late responses and reauthorize before rendering. Test access loss while a panel is open.

## Decisions to validate

- **Rendering** — Compare a browser 3D library with a projected canvas on the same scene. Measure selection accuracy, interaction latency, frame time and readability with motion disabled.
- **Storage** — Start the fixture tests in memory. Compare a persistent local store with a graph database using real import volume, restart recovery and neighborhood query latency.
- **Sync** — Start with manual refresh. Choose the default history window, refresh cadence and rate budget after measuring imports.
- **Scope** — Defer package resolution to [Phase 4](roadmap.md#phase-4--dependency-impact-analysis). Keep graph layout independent of the retrieval and model providers selected later.
