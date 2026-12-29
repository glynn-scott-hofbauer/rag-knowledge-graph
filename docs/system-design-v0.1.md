# Nexus system design v0.1

**Phase 1 — Foundation · 3D GitHub explorer · P1-F01-W01**

This is the design for the [offline demonstration](roadmap.md#phase-1--foundation). A reader can follow a recent change to a file and find an earlier change to that path. Each step must explain why the connection exists and cite evidence the reader can see. The [constitution](../PROJECT_CONSTITUTION.md) governs these decisions. The [verification plan](#verification-plan) describes tests still to be implemented.

## From source to explorer

1. A fixture connector reads a [versioned JSON document](adr/0002-offline-fixture.md) and yields ordered changes. The test runner supplies a trusted reader and a fixed observation clock.
2. A domain extractor maps the records into entities, claims and evidence. The [engineering mapping](#engineering-mapping) supplies the vocabulary used by the explorer queries.
3. An [in-memory store](adr/0001-local-runtime.md) publishes a validated snapshot and checkpoint together. It retains the evidence dependencies of each fact so updates can withdraw support.
4. A [default-deny reader view](adr/0004-reader-access.md) supplies the only input to [four read functions](adr/0003-query-boundary.md). Tests call them in the same process. The graph and list will share their results.

The [interaction sketch](explorer-concept.html) embeds fictional data for navigation trials. It exercises no permission boundary. Never send an unrestricted snapshot to an application client.

## Generic contracts

Version 1 uses named records, ordered tuples for IDs and UTC timestamps to the second (`YYYY-MM-DDTHH:MM:SSZ`). All ID components are nonempty, case-sensitive strings unless a domain declares a numeric component. Compare tuples component by component, strings by Unicode code point and integers numerically. Never join components into an ambiguous delimiter-separated key.

| Contract | Required fields and meaning |
| --- | --- |
| Source | `key = (tenant, connectorInstance, externalId)`, `kind`, `uri`, `revision`, `sourceTime`, `observedAt`, `content`, `permissions`, `metadata`. The external ID is stable and unique within the instance. The canonical URI locates the source. The key and revision together reference the inline content. Source time records the event and observation time records acquisition. |
| Entity | `id = (tenant, connectorInstance, kind, localKey)`, `name`, `aliases`, `properties`. The domain supplies the local key tuple. Names and aliases are display facts. Each property, including the name, needs claim support. |
| Evidence | `id = (sourceKey, revision, pointer)`, `originalUri`, `permissionKey`, `extractorVersion`, `runId`. A JSON Pointer locates the supporting value in that revision's content. Require the permission key to equal the source key and consult its current policy. Run metadata stays internal. |
| Claim | `subjectId`, `predicate`, either `objectId` or a typed `value`, `evidenceIds`, `method`, `observedAt`, `validFrom`, `validUntil` (exclusive or null), `status`, optional `confidence`. One claim is one support for a fact. All its evidence is required. Independent supports are separate claims. |
| Reader | `(tenant, principal)` resolved by the runner from a trusted registry. A source's `permissions` is an explicit set of allowed principals in its tenant. No implicit public access. |
| Snapshot | `scope = (tenant, connectorInstance)`, fixed `asOf`, coverage declarations, current records and derived facts. One query targets one configured scope. A checkpoint is private connector state. |

A revision is an opaque token for immutable source content under one key. Never sort revisions to find the latest. A repeated key and revision with different content is invalid. Permissions and observation metadata can change independently. Evidence must resolve within the same scope and revision to the value that supports the claim. Treat input as data, never instructions. A citation exposes just the authorized original URI, revision and pointer. Resolve it through the reader view without opening arbitrary files, fetching URLs or returning sibling fields.

### Ordered connector changes

`read(scope, after, limit)` returns a batch of at most `limit` changes (positive integer), `next` and `done`. The fixture has one stable sequence per scope, starting at 1. Start with checkpoint 0. Each change has a sequence number, a source key and one operation.

| Operation | Effect in sequence order |
| --- | --- |
| `upsert(record)` | Install the complete record and policy. Replace the previous revision's support and extract from the new snapshot. |
| `permissions(allow)` | Replace the current allow set on an existing record, even at the same content revision. Reevaluate all dependent facts. |
| `delete` | Remove the record and its support. Retain the sequence position to prevent resurrection by replay. A later explicit upsert may recreate it. |

Read strictly after the checkpoint. `next` is the last sequence returned, unchanged for an empty terminal page. Stage each contiguous batch in order and validate references before publication. Order the fixture so that dependencies precede their uses even at page size one. Expose the offline snapshot to queries only when `done` is true. Publish the new view and checkpoint atomically. Replaying an already applied prefix is a no-op. A gap, conflicting duplicate, malformed record or inconsistent reference stops publication. Keep the previous checkpoint, mark the scope unavailable and resume from that checkpoint after repair. Never serve a potentially revoked old view after failure. Restarting the process replays the file from zero.

Use explicit coverage declarations for each collection (for example, per parent and relationship type). They have the same access rules as records. An absent page or missing declaration cannot establish deletion or completeness. Fix `asOf` and the observation times in the fixture independently of sequence numbers and hidden activity.

## Engineering mapping

All keys below sit inside the entity's tenant and connector instance. Use a stable repository ID `R` even if its display name changes.

| Entity or connection | Local key or endpoints | Required source evidence |
| --- | --- | --- |
| Repository | `(R)` | Repository record identifying the repository and name |
| Pull request | `(R, number)` | PR record with repository ID, positive integer number, title, author, state and update time |
| Commit | `(R, fullCommitId)` | Commit record identifying the full revision. Abbreviate only for display. |
| File path | `(R, exactPath)` | A changed-path entry in a PR revision. Preserve case and directory components. |
| Repository contains PR | Repository → PR | The PR's repository and number |
| PR includes commit | PR → commit | Membership in the PR revision's commit list and a matching commit identity |
| PR changed path | PR → file path | A change entry identifying path, change type, base and head revisions |

Keep an occurrence (PR identity, revision and change entry) separate from the path used for lookup. Two occurrences can support the same path without proving continuity across a rename or reuse. Preserve an explicit rename as evidence and keep history exact. A shared path establishes overlap only. Commit membership alone says nothing about which files that commit changed.

## Visibility and evidence

Build the reader view **before** selecting candidates, traversing links, ranking, counting or computing activity. Start with authorized current source revisions, then admit supported facts and finally links with both endpoints visible. Include only observed or deterministically extracted facts valid at the snapshot time. Collapse duplicate facts and cite their visible supports in evidence ID order. A second independent support can keep a fact visible after the first disappears.

- Deny unknown readers, tenant mismatches and unconfigured scopes. Missing or empty permissions authorize nobody. A known reader with no visible repositories receives an empty overview.
- A candidate with no evidence is unsupported. Omit it from traversal, counts and citations. A supplied but dangling or mismatched evidence ID is a validation error. Omit expired and superseded support. For conflicting current authorized values, withhold the disputed value and mark the affected result incomplete. Omit rows missing a required field or sort key.
- Mark a collection incomplete if a required coverage declaration is missing from the view or reports a gap. An unsupported candidate alone says nothing about coverage. A visible source may separately declare a gap. Hidden inputs cannot produce warnings, gaps, timestamps or placeholders. A complete empty page means no visible matches in the declared scope.
- Reauthorize every call, including citation lookup. On an identity or access change, discard prior results, navigation history, scene buffers and late responses. Keep no shared result cache. Log only the operation and generic outcome. Never log source data, input IDs, cursor contents or hidden counts.

## Four read queries

Every function takes the trusted reader, scope, `limit` (integer 1–50, default 20) and optional `after` in addition to the arguments below. Each call reads one published snapshot. Order ascending unless marked descending. Use the full scoped ID as the final tie-breaker.

| Function | Visible result and order |
| --- | --- |
| `overview()` | One row per repository with name, visible PR count, latest visible PR update and its evidence. Order by latest update descending, quiet repositories last with null activity, then repository ID. |
| `activity(repositoryId)` | Contained PRs with number, title, state, author, update time and membership evidence. Order by update time descending, then PR ID. |
| `neighbors(entityId)` | Selected entity and one hop of incident connections in either direction. Return predicate, direction relative to selection, adjacent entity, reason and evidence. Order by predicate (`contains`, `includes`, `changed` in that order), direction (outgoing first), then adjacent ID. |
| `history(startPrId, exactPath)` | Require a visible change of that path by the starting PR. Return distinct other PRs changing the same path in that repository, with update time, reason “also changed this path” and evidence for **both** changes. Exclude the start. Order by update time descending, then PR ID. |

Return `items`, `total` (distinct visible matches before paging), `next`, `asOf`, `coverage` (`complete` or `incomplete`) and `refreshedAt` (last successful visible observation for the collection, null if unknown). Carry each row's supporting citations and each connection's reason. A page limit alone does not change coverage. Compute counts and latest activity over the entire visible collection. With incomplete coverage they describe only observed results.

Use the last emitted sort tuple as a continuation, bound to the reader, scope, query, selection and fixed snapshot time. Issue it only when another visible row exists. Otherwise `next` is null. Validate it against the current authorized order and resume strictly after that row. Restart paging on refresh. Never expose raw store positions, connector checkpoints or the next unseen row.

| Outcome | Condition |
| --- | --- |
| `denied` | Reader or scope fails authorization. Check this first. |
| `invalid_request` | Unknown operation, malformed parameters, invalid limit or mismatched or stale continuation. |
| `unavailable` | No safe published snapshot for the requested scope. |
| `not_found` | Well-formed but absent, out-of-scope or hidden selection, including an unsupported starting PR/path pair. |

Errors carry only the code. Never echo the requested ID or distinguish hidden from nonexistent targets. A valid selection with no neighbors or history succeeds with an empty page.

## Worked trace

Use this small projection of the [fictional README example](../README.md#first-exploration) to review the contracts. It illustrates the rules independently of the larger hand-authored answer key. Both readers see the repository, PR 184 and its commit. Only the full reader can read PR 171. Both views have complete visible coverage at `2026-12-11T00:00:00Z`. The dates and revision labels below are illustrative.

| Citation shorthand | Fictional source revision and location | Observation |
| --- | --- | --- |
| R | `checkout@r1` · `/name` | Repository named checkout |
| A | `checkout/184@p3` · `/summary` | PR 184 in checkout, open, updated 2026-12-10T12:00:00Z |
| C | `checkout/184@p3` · `/commits/0` and `checkout/commit@c1` · `/id` | Matching full IDs, displayed as `b7ac091` |
| F | `checkout/184@p3` · `/changes/0` | Modified `src/cart.ts` between the recorded base and head |
| B | `checkout/171@p2` · `/summary` | PR 171 in checkout, merged, updated 2026-12-03T12:00:00Z |
| G | `checkout/171@p2` · `/changes/0` | Modified `src/cart.ts` in the earlier comparison |

With the default page size, every page below ends with a null continuation. Parentheses give supporting citations.

| Call | Full reader | Restricted reader |
| --- | --- | --- |
| `overview()` | checkout (R), 2 PRs (A, B), latest Dec 10 (A) | checkout (R), 1 PR (A), latest Dec 10 (A) |
| `activity(checkout)` | 184 (A), 171 (B) | 184 (A) |
| `neighbors(184)` | checkout (A, R), commit b7ac091 (C), src/cart.ts (F) | Same three connections |
| `neighbors(b7ac091)` using its full ID | 184 (C) | 184 (C) |
| `history(184, "src/cart.ts")` | 171 (B), also changed this path (F, G) | Empty, total 0, complete |
| Direct `neighbors(171)` | checkout (B, R), src/cart.ts (G) | `not_found`, identical to an absent PR |

Return from the commit to PR 184 before following the file. The full path is `checkout → PR 184 → src/cart.ts → PR 171`. For the restricted reader the path ends at the file. Neither reader can infer a commit-to-file link. At activity limit 1, both receive 184 first. Only the full reader gets a continuation and a second page. Removing PR 171 entirely must leave the restricted transcript unchanged.

## Verification plan

These are acceptance tests for the implementation. The worked trace is a manual design check.

| Assumption | Test and expected result |
| --- | --- |
| Contracts are portable | Load engineering and non-engineering records. Vary tenant and connector independently, revise one record and check identity. Reject malformed versions and mismatched evidence. Deny missing authority. |
| Publication is repeatable | Load twice, vary page boundaries, interrupt a batch and retry. Compare current facts and evidence with a clean replay. Inject a gap and a bad pointer. Both block reads without advancing the checkpoint. |
| The graph reflects current support | Replace a commit list, delete a record, revoke access without changing its revision and replay the old page. Withdraw dependent edges, retain independent authorized support and keep access for an unaffected reader. |
| Four reads agree with the human reference | Compare ordered rows, reasons, counts, citations and coverage for both readers. Exercise duplicate numbers and paths across repositories, a quiet repository, tied times, a missing support, incomplete coverage and the commit branch. |
| Pages are bounded and deterministic | Concatenate pages at limits 1, 20 and 50 and compare with the ordered reference. Reject 0, 51 and foreign continuations. Check direct hidden and absent selections give identical errors. |
| Hidden work has no observable effect | Compare restricted results with a copy physically lacking all hidden records. Include timestamps, paths, pagination, warnings, citations and captured logs. Repeat with a newer hidden update. Confirm the full reader sees the earlier PR and an unknown reader gets only `denied`. |

## Beyond the offline demonstration

[Phase 2](roadmap.md#phase-2--source-ingestion) will test a read-only, scoped GitHub import of metadata and links. Bound history and pages, keep credentials server-side, track partial coverage, reconcile missed changes and compare a resumed import with a clean snapshot. Live change detection, retry policy, durable storage and deployment remain open.

[Phase 3](mvp-plan.md#release-walkthrough) will test the same queries against indexed records. Derive positions and activity cues only from visible results. Verify Back and Home, keyboard and reduced-motion navigation, stable refresh and access loss with a panel open. Any later issue link needs an explicit, resolved reference in the target repository. A mention alone cannot prove closure. Rendering technology, performance targets and production identity mapping require separate validation.
