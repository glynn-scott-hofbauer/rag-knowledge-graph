# Phase 1 fictional repository history

Hand-authored source history for the Phase 1 explorer. Every identifier, timestamp, locator and permission below is fictional and fixed for this snapshot.

Related documents: [index](README.md) · [answer key](answer-key.md)

## Snapshot

| Field | Value |
| --- | --- |
| Tenant | `nexus-demo` |
| Connector instance | `github-fixture` |
| Organization | `lumen-retail` |
| Source host | `https://git.example` |
| As-of time | `2026-12-28T16:00:00Z` |
| Refresh time | `2026-12-28T16:00:00Z` |
| Coverage | Complete for this snapshot. Every listed repository, pull request, commit and path was observed. |
| Default page sizes | Overview `10`, repository activity `10`, neighborhood `20`, path history `10` |

Source time is when the fictional forge recorded the event. Observation time for every record in this snapshot is `2026-12-28T16:00:00Z`.

A source key is the tuple `(tenant, connector instance, external ID)`. Entity IDs below are scoped with that tuple so the same pull-request number or path in two repositories stays distinct.

## Readers

| Reader ID | Authority | What this reader may see |
| --- | --- | --- |
| `reader-full` | Known identity in tenant `nexus-demo` | Every repository, pull request, commit, path and supported edge in this snapshot, including checkout PR `171` |
| `reader-restricted` | Known identity in tenant `nexus-demo` | Every repository; checkout PR `184` and its commits and paths; all storefront and ledger records. No grant for checkout PR `171` or evidence whose only support is that pull request |
| `reader-unknown` | Unrecognized identity | Nothing. Missing authority is denied |

Authorization is applied before sorting, counting or citation. A restricted result must match the result the same reader would receive if the forbidden records were absent. Hidden work must not appear in names, counts, timestamps, cursors, warnings, citations or explanations.

Direct lookup of a hidden entity uses the same “not found” result as a lookup of an entity that was never in the snapshot.

## Scoped identity

| Kind | External ID pattern | Example entity ID |
| --- | --- | --- |
| Repository | `lumen-retail/<repo>` | `nexus-demo/github-fixture/repository/lumen-retail/checkout` |
| Pull request | `lumen-retail/<repo>#<number>` | `nexus-demo/github-fixture/pull_request/lumen-retail/checkout#184` |
| Commit | `lumen-retail/<repo>@<40-char sha>` | `nexus-demo/github-fixture/commit/lumen-retail/checkout@b7ac091a8c3e1d4f6b9a0c2e5d7f8a1b3c4d5e6f` |
| Path | `lumen-retail/<repo>:<exact path>` | `nexus-demo/github-fixture/path/lumen-retail/checkout:src/cart.ts` |

Checkout PR `184` and storefront PR `184` are different entities. Checkout `src/cart.ts` and storefront `src/cart.ts` are different paths. A file occurrence at a revision is distinct from the path used to look up later pull requests.

Stable tie-breaker:

- Repositories: ascending repository name after last-activity time.
- Pull requests in one repository: ascending pull-request number after update time.
- Neighborhood rows: relationship type in the order listed under [Edge order](#edge-order), then the neighbor’s own order. Pull-request neighbors use update time descending, then pull-request number ascending. Other neighbors use ascending entity ID.

## Ordering

- Overview: last observed activity descending, then repository name ascending.
- Repository activity: pull-request update time descending, then pull-request number ascending.
- Path history: same pull-request order, excluding the starting pull request, limited to the exact path in the same repository.

## Repositories

<a id="repo-checkout"></a>

### `checkout`

| Field | Value |
| --- | --- |
| Anchor | [`repo-checkout`](#repo-checkout) |
| Entity ID | `nexus-demo/github-fixture/repository/lumen-retail/checkout` |
| External ID | `lumen-retail/checkout` |
| Description | Cart, tax and order totals |
| Default branch | `main` |
| Base revision of `main` | `7dac3d8ed80144223502869b6501ded7551ff3f8` |
| Source locator | `https://git.example/lumen-retail/checkout` |
| Last observed activity | `2026-12-28T15:52:00Z` from checkout PR `184` |
| Pull requests in snapshot | `184`, `171` |
| Permission | Visible to `reader-full` and `reader-restricted` |

<a id="repo-storefront"></a>

### `storefront`

| Field | Value |
| --- | --- |
| Anchor | [`repo-storefront`](#repo-storefront) |
| Entity ID | `nexus-demo/github-fixture/repository/lumen-retail/storefront` |
| External ID | `lumen-retail/storefront` |
| Description | Product pages and search |
| Default branch | `main` |
| Source locator | `https://git.example/lumen-retail/storefront` |
| Last observed activity | `2026-12-28T12:00:00Z` from storefront PR `184` after the tie-breaker |
| Pull requests in snapshot | `184`, `190` |
| Permission | Visible to `reader-full` and `reader-restricted` |
| Why it is here | Same pull-request number `184` and same path `src/cart.ts` as checkout, under a different repository identity |

<a id="repo-ledger"></a>

### `ledger`

| Field | Value |
| --- | --- |
| Anchor | [`repo-ledger`](#repo-ledger) |
| Entity ID | `nexus-demo/github-fixture/repository/lumen-retail/ledger` |
| External ID | `lumen-retail/ledger` |
| Description | Accounting events |
| Default branch | `main` |
| Source locator | `https://git.example/lumen-retail/ledger` |
| Last observed activity | `2026-11-15T10:30:00Z` from ledger PR `12` |
| Pull requests in snapshot | `12` |
| Permission | Visible to `reader-full` and `reader-restricted` |
| Why it is here | Quiet repository. It still appears in the overview |

## Pull requests

<a id="pr-checkout-184"></a>

### Checkout PR `184` — Fix cart rounding

| Field | Value |
| --- | --- |
| Anchor | [`pr-checkout-184`](#pr-checkout-184) |
| Entity ID | `nexus-demo/github-fixture/pull_request/lumen-retail/checkout#184` |
| External ID | `lumen-retail/checkout#184` |
| Title | Fix cart rounding |
| State | `open` |
| Author | `mira.chen` |
| Created | `2026-12-28T14:10:00Z` |
| Updated | `2026-12-28T15:52:00Z` |
| Revision | `rev-checkout-184-3` |
| Base | `main` at `7dac3d8ed80144223502869b6501ded7551ff3f8` |
| Head | `b7ac091a8c3e1d4f6b9a0c2e5d7f8a1b3c4d5e6f` |
| Source locator | `https://git.example/lumen-retail/checkout/pull/184` |
| Files locator | `https://git.example/lumen-retail/checkout/pull/184/files` |
| Commits locator | `https://git.example/lumen-retail/checkout/pull/184/commits` |
| Commits | `d91f0aa4b7c8d9e0f1a2b3c4d5e6f708192a3b4c`, then `b7ac091a8c3e1d4f6b9a0c2e5d7f8a1b3c4d5e6f` |
| Changed paths | `src/cart.ts` modified, `src/tax.ts` modified |
| Body excerpt | Round line totals to two decimal places before tax. |
| Permission | Visible to `reader-full` and `reader-restricted` |

The body does not mention pull request `171`. A shared path is recorded only as overlapping file changes.

<a id="pr-checkout-171"></a>

### Checkout PR `171` — Handle empty carts

| Field | Value |
| --- | --- |
| Anchor | [`pr-checkout-171`](#pr-checkout-171) |
| Entity ID | `nexus-demo/github-fixture/pull_request/lumen-retail/checkout#171` |
| External ID | `lumen-retail/checkout#171` |
| Title | Handle empty carts |
| State | `merged` |
| Author | `owen.park` |
| Created | `2026-12-21T09:00:00Z` |
| Updated | `2026-12-22T16:00:00Z` |
| Merged | `2026-12-22T15:40:00Z` |
| Revision | `rev-checkout-171-2` |
| Head | `71f426e749b985f5e965fa20ace81466ebb99f27` |
| Source locator | `https://git.example/lumen-retail/checkout/pull/171` |
| Files locator | `https://git.example/lumen-retail/checkout/pull/171/files` |
| Commits locator | `https://git.example/lumen-retail/checkout/pull/171/commits` |
| Commits | `71f426e749b985f5e965fa20ace81466ebb99f27` |
| Changed paths | `src/cart.ts` modified |
| Permission | Visible to `reader-full` only |

<a id="pr-storefront-184"></a>

### Storefront PR `184` — Keep search filters

| Field | Value |
| --- | --- |
| Anchor | [`pr-storefront-184`](#pr-storefront-184) |
| Entity ID | `nexus-demo/github-fixture/pull_request/lumen-retail/storefront#184` |
| External ID | `lumen-retail/storefront#184` |
| Title | Keep search filters |
| State | `open` |
| Author | `lina.vogel` |
| Created | `2026-12-28T11:00:00Z` |
| Updated | `2026-12-28T12:00:00Z` |
| Revision | `rev-storefront-184-1` |
| Head | `a690e4b1ffdde31ac90511f3b1dc227846ad0a56` |
| Source locator | `https://git.example/lumen-retail/storefront/pull/184` |
| Files locator | `https://git.example/lumen-retail/storefront/pull/184/files` |
| Commits | `a690e4b1ffdde31ac90511f3b1dc227846ad0a56` |
| Changed paths | `src/cart.ts` modified, `app/search.ts` modified |
| Permission | Visible to `reader-full` and `reader-restricted` |

This is not checkout PR `184`. The matching number and path are coincidental.

<a id="pr-storefront-190"></a>

### Storefront PR `190` — Add sorting options

| Field | Value |
| --- | --- |
| Anchor | [`pr-storefront-190`](#pr-storefront-190) |
| Entity ID | `nexus-demo/github-fixture/pull_request/lumen-retail/storefront#190` |
| External ID | `lumen-retail/storefront#190` |
| Title | Add sorting options |
| State | `open` |
| Author | `lina.vogel` |
| Created | `2026-12-28T11:30:00Z` |
| Updated | `2026-12-28T12:00:00Z` |
| Revision | `rev-storefront-190-1` |
| Head | `e52fe0b97641363a6f2e6ad4972ef1e51f54db7c` |
| Source locator | `https://git.example/lumen-retail/storefront/pull/190` |
| Files locator | `https://git.example/lumen-retail/storefront/pull/190/files` |
| Commits | `e52fe0b97641363a6f2e6ad4972ef1e51f54db7c` |
| Changed paths | `app/search.ts` modified |
| Permission | Visible to `reader-full` and `reader-restricted` |

Storefront PR `184` and storefront PR `190` share update time `2026-12-28T12:00:00Z`. Activity order is `184` then `190`.

<a id="pr-ledger-12"></a>

### Ledger PR `12` — Trace ledger writes

| Field | Value |
| --- | --- |
| Anchor | [`pr-ledger-12`](#pr-ledger-12) |
| Entity ID | `nexus-demo/github-fixture/pull_request/lumen-retail/ledger#12` |
| External ID | `lumen-retail/ledger#12` |
| Title | Trace ledger writes |
| State | `merged` |
| Author | `samir.holt` |
| Created | `2026-11-14T16:00:00Z` |
| Updated | `2026-11-15T10:30:00Z` |
| Merged | `2026-11-15T10:12:00Z` |
| Revision | `rev-ledger-12-1` |
| Head | `d75559b8437dd0c9b9ae71dd0a316066fbb80e00` |
| Source locator | `https://git.example/lumen-retail/ledger/pull/12` |
| Files locator | `https://git.example/lumen-retail/ledger/pull/12/files` |
| Commits | `d75559b8437dd0c9b9ae71dd0a316066fbb80e00` |
| Changed paths | `lib/event.ts` modified |
| Permission | Visible to `reader-full` and `reader-restricted` |

## Commits

A commit changed only the paths listed on that commit. Membership in a pull request does not assign every pull-request path to every commit.

| Anchor | Repository | Full SHA | Short SHA | Committed | Author | Changed paths | Member of | Permission |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [`commit-checkout-d91f0aa`](#commit-checkout-d91f0aa) | checkout | `d91f0aa4b7c8d9e0f1a2b3c4d5e6f708192a3b4c` | `d91f0aa` | `2026-12-28T14:40:00Z` | `mira.chen` | `src/tax.ts` | checkout PR `184` at `rev-checkout-184-3` | full and restricted |
| [`commit-checkout-b7ac091`](#commit-checkout-b7ac091) | checkout | `b7ac091a8c3e1d4f6b9a0c2e5d7f8a1b3c4d5e6f` | `b7ac091` | `2026-12-28T15:50:00Z` | `mira.chen` | `src/cart.ts` | checkout PR `184` at `rev-checkout-184-3` | full and restricted |
| [`commit-checkout-71f426e`](#commit-checkout-71f426e) | checkout | `71f426e749b985f5e965fa20ace81466ebb99f27` | `71f426e` | `2026-12-22T15:10:00Z` | `owen.park` | `src/cart.ts` | checkout PR `171` at `rev-checkout-171-2` | full only |
| [`commit-storefront-a690e4b`](#commit-storefront-a690e4b) | storefront | `a690e4b1ffdde31ac90511f3b1dc227846ad0a56` | `a690e4b` | `2026-12-28T11:50:00Z` | `lina.vogel` | `src/cart.ts`, `app/search.ts` | storefront PR `184` at `rev-storefront-184-1` | full and restricted |
| [`commit-storefront-e52fe0b`](#commit-storefront-e52fe0b) | storefront | `e52fe0b97641363a6f2e6ad4972ef1e51f54db7c` | `e52fe0b` | `2026-12-28T11:55:00Z` | `lina.vogel` | `app/search.ts` | storefront PR `190` at `rev-storefront-190-1` | full and restricted |
| [`commit-ledger-d75559b`](#commit-ledger-d75559b) | ledger | `d75559b8437dd0c9b9ae71dd0a316066fbb80e00` | `d75559b` | `2026-11-15T10:05:00Z` | `samir.holt` | `lib/event.ts` | ledger PR `12` at `rev-ledger-12-1` | full and restricted |

Commit locators use `https://git.example/lumen-retail/<repo>/commit/<full sha>`.

<a id="commit-checkout-d91f0aa"></a>

### Commit checkout `d91f0aa`

- Entity ID: `nexus-demo/github-fixture/commit/lumen-retail/checkout@d91f0aa4b7c8d9e0f1a2b3c4d5e6f708192a3b4c`
- Locator: `https://git.example/lumen-retail/checkout/commit/d91f0aa4b7c8d9e0f1a2b3c4d5e6f708192a3b4c`
- Evidence location: commit diff for `src/tax.ts`

<a id="commit-checkout-b7ac091"></a>

### Commit checkout `b7ac091`

- Entity ID: `nexus-demo/github-fixture/commit/lumen-retail/checkout@b7ac091a8c3e1d4f6b9a0c2e5d7f8a1b3c4d5e6f`
- Locator: `https://git.example/lumen-retail/checkout/commit/b7ac091a8c3e1d4f6b9a0c2e5d7f8a1b3c4d5e6f`
- Evidence location: commit diff for `src/cart.ts`
- This is the README commit on the checkout path. It is the head of checkout PR `184`.

<a id="commit-checkout-71f426e"></a>

### Commit checkout `71f426e`

- Entity ID: `nexus-demo/github-fixture/commit/lumen-retail/checkout@71f426e749b985f5e965fa20ace81466ebb99f27`
- Locator: `https://git.example/lumen-retail/checkout/commit/71f426e749b985f5e965fa20ace81466ebb99f27`
- Evidence location: commit diff for `src/cart.ts`
- Visible only with checkout PR `171`

<a id="commit-storefront-a690e4b"></a>

### Commit storefront `a690e4b`

- Entity ID: `nexus-demo/github-fixture/commit/lumen-retail/storefront@a690e4b1ffdde31ac90511f3b1dc227846ad0a56`
- Locator: `https://git.example/lumen-retail/storefront/commit/a690e4b1ffdde31ac90511f3b1dc227846ad0a56`

<a id="commit-storefront-e52fe0b"></a>

### Commit storefront `e52fe0b`

- Entity ID: `nexus-demo/github-fixture/commit/lumen-retail/storefront@e52fe0b97641363a6f2e6ad4972ef1e51f54db7c`
- Locator: `https://git.example/lumen-retail/storefront/commit/e52fe0b97641363a6f2e6ad4972ef1e51f54db7c`

<a id="commit-ledger-d75559b"></a>

### Commit ledger `d75559b`

- Entity ID: `nexus-demo/github-fixture/commit/lumen-retail/ledger@d75559b8437dd0c9b9ae71dd0a316066fbb80e00`
- Locator: `https://git.example/lumen-retail/ledger/commit/d75559b8437dd0c9b9ae71dd0a316066fbb80e00`

<a id="path-checkout-cart"></a>
<a id="path-checkout-tax"></a>
<a id="path-storefront-cart"></a>
<a id="path-storefront-search"></a>
<a id="path-ledger-event"></a>

## Paths

| Anchor | Entity ID | Repository | Exact path | Pull requests that changed it | Occurrences |
| --- | --- | --- | --- | --- | --- |
| [`path-checkout-cart`](#path-checkout-cart) | `nexus-demo/github-fixture/path/lumen-retail/checkout:src/cart.ts` | checkout | `src/cart.ts` | checkout `184`, checkout `171` | PR `184` head `b7ac091…`; PR `171` head `71f426e…` |
| [`path-checkout-tax`](#path-checkout-tax) | `nexus-demo/github-fixture/path/lumen-retail/checkout:src/tax.ts` | checkout | `src/tax.ts` | checkout `184` | PR `184` commit `d91f0aa…` |
| [`path-storefront-cart`](#path-storefront-cart) | `nexus-demo/github-fixture/path/lumen-retail/storefront:src/cart.ts` | storefront | `src/cart.ts` | storefront `184` | PR `184` head `a690e4b…` |
| [`path-storefront-search`](#path-storefront-search) | `nexus-demo/github-fixture/path/lumen-retail/storefront:app/search.ts` | storefront | `app/search.ts` | storefront `184`, storefront `190` | PR `184` head `a690e4b…`; PR `190` head `e52fe0b…` |
| [`path-ledger-event`](#path-ledger-event) | `nexus-demo/github-fixture/path/lumen-retail/ledger:lib/event.ts` | ledger | `lib/event.ts` | ledger `12` | PR `12` head `d75559b…` |

Path lookup uses repository plus exact path. Blob identity is not required for “also changed this path”.

For `reader-restricted`, checkout `src/cart.ts` remains visible because checkout PR `184` changed it. The PR `171` occurrence of that path is withheld with PR `171`.

## Supported edges

Each edge has a source locator, revision and evidence location. Relationship names follow the draft engineering graph.

### Repository contains pull request

| Edge | Subject | Object | Revision | Source locator | Evidence location | Readers |
| --- | --- | --- | --- | --- | --- | --- |
| `edge-contains-checkout-184` | checkout | checkout PR `184` | `rev-checkout-184-3` | `https://git.example/lumen-retail/checkout/pull/184` | pull request repository field | full, restricted |
| `edge-contains-checkout-171` | checkout | checkout PR `171` | `rev-checkout-171-2` | `https://git.example/lumen-retail/checkout/pull/171` | pull request repository field | full |
| `edge-contains-storefront-184` | storefront | storefront PR `184` | `rev-storefront-184-1` | `https://git.example/lumen-retail/storefront/pull/184` | pull request repository field | full, restricted |
| `edge-contains-storefront-190` | storefront | storefront PR `190` | `rev-storefront-190-1` | `https://git.example/lumen-retail/storefront/pull/190` | pull request repository field | full, restricted |
| `edge-contains-ledger-12` | ledger | ledger PR `12` | `rev-ledger-12-1` | `https://git.example/lumen-retail/ledger/pull/12` | pull request repository field | full, restricted |

Reason shown to a reader: `repository contains pull request`.

### Pull request includes commit

| Edge | Subject | Object | Revision | Source locator | Evidence location | Readers |
| --- | --- | --- | --- | --- | --- | --- |
| `edge-includes-checkout-184-d91f0aa` | checkout PR `184` | commit `d91f0aa…` | `rev-checkout-184-3` | `https://git.example/lumen-retail/checkout/pull/184/commits` | commit list entry `d91f0aa4b7c8d9e0f1a2b3c4d5e6f708192a3b4c` | full, restricted |
| `edge-includes-checkout-184-b7ac091` | checkout PR `184` | commit `b7ac091…` | `rev-checkout-184-3` | `https://git.example/lumen-retail/checkout/pull/184/commits` | commit list entry `b7ac091a8c3e1d4f6b9a0c2e5d7f8a1b3c4d5e6f` | full, restricted |
| `edge-includes-checkout-171-71f426e` | checkout PR `171` | commit `71f426e…` | `rev-checkout-171-2` | `https://git.example/lumen-retail/checkout/pull/171/commits` | commit list entry `71f426e749b985f5e965fa20ace81466ebb99f27` | full |
| `edge-includes-storefront-184-a690e4b` | storefront PR `184` | commit `a690e4b…` | `rev-storefront-184-1` | `https://git.example/lumen-retail/storefront/pull/184/commits` | commit list entry `a690e4b1ffdde31ac90511f3b1dc227846ad0a56` | full, restricted |
| `edge-includes-storefront-190-e52fe0b` | storefront PR `190` | commit `e52fe0b…` | `rev-storefront-190-1` | `https://git.example/lumen-retail/storefront/pull/190/commits` | commit list entry `e52fe0b97641363a6f2e6ad4972ef1e51f54db7c` | full, restricted |
| `edge-includes-ledger-12-d75559b` | ledger PR `12` | commit `d75559b…` | `rev-ledger-12-1` | `https://git.example/lumen-retail/ledger/pull/12/commits` | commit list entry `d75559b8437dd0c9b9ae71dd0a316066fbb80e00` | full, restricted |

Reason: `pull request includes commit`.

### Pull request changed path

| Edge | Subject | Object | Change | Revision | Source locator | Evidence location | Readers |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `edge-changed-checkout-184-cart` | checkout PR `184` | checkout `src/cart.ts` | modified | `rev-checkout-184-3` | `https://git.example/lumen-retail/checkout/pull/184/files` | changed-file row `src/cart.ts` | full, restricted |
| `edge-changed-checkout-184-tax` | checkout PR `184` | checkout `src/tax.ts` | modified | `rev-checkout-184-3` | `https://git.example/lumen-retail/checkout/pull/184/files` | changed-file row `src/tax.ts` | full, restricted |
| `edge-changed-checkout-171-cart` | checkout PR `171` | checkout `src/cart.ts` | modified | `rev-checkout-171-2` | `https://git.example/lumen-retail/checkout/pull/171/files` | changed-file row `src/cart.ts` | full |
| `edge-changed-storefront-184-cart` | storefront PR `184` | storefront `src/cart.ts` | modified | `rev-storefront-184-1` | `https://git.example/lumen-retail/storefront/pull/184/files` | changed-file row `src/cart.ts` | full, restricted |
| `edge-changed-storefront-184-search` | storefront PR `184` | storefront `app/search.ts` | modified | `rev-storefront-184-1` | `https://git.example/lumen-retail/storefront/pull/184/files` | changed-file row `app/search.ts` | full, restricted |
| `edge-changed-storefront-190-search` | storefront PR `190` | storefront `app/search.ts` | modified | `rev-storefront-190-1` | `https://git.example/lumen-retail/storefront/pull/190/files` | changed-file row `app/search.ts` | full, restricted |
| `edge-changed-ledger-12-event` | ledger PR `12` | ledger `lib/event.ts` | modified | `rev-ledger-12-1` | `https://git.example/lumen-retail/ledger/pull/12/files` | changed-file row `lib/event.ts` | full, restricted |

Reason on a pull request: `pull request changed path`. Reason on path history: `also changed this path`.

### Commit changed path

| Edge | Subject | Object | Revision | Source locator | Evidence location | Readers |
| --- | --- | --- | --- | --- | --- | --- |
| `edge-commit-d91f0aa-tax` | commit `d91f0aa…` | checkout `src/tax.ts` | `d91f0aa4b7c8d9e0f1a2b3c4d5e6f708192a3b4c` | `https://git.example/lumen-retail/checkout/commit/d91f0aa4b7c8d9e0f1a2b3c4d5e6f708192a3b4c` | commit diff path `src/tax.ts` | full, restricted |
| `edge-commit-b7ac091-cart` | commit `b7ac091…` | checkout `src/cart.ts` | `b7ac091a8c3e1d4f6b9a0c2e5d7f8a1b3c4d5e6f` | `https://git.example/lumen-retail/checkout/commit/b7ac091a8c3e1d4f6b9a0c2e5d7f8a1b3c4d5e6f` | commit diff path `src/cart.ts` | full, restricted |
| `edge-commit-71f426e-cart` | commit `71f426e…` | checkout `src/cart.ts` | `71f426e749b985f5e965fa20ace81466ebb99f27` | `https://git.example/lumen-retail/checkout/commit/71f426e749b985f5e965fa20ace81466ebb99f27` | commit diff path `src/cart.ts` | full |
| `edge-commit-a690e4b-cart` | commit `a690e4b…` | storefront `src/cart.ts` | `a690e4b1ffdde31ac90511f3b1dc227846ad0a56` | `https://git.example/lumen-retail/storefront/commit/a690e4b1ffdde31ac90511f3b1dc227846ad0a56` | commit diff path `src/cart.ts` | full, restricted |
| `edge-commit-a690e4b-search` | commit `a690e4b…` | storefront `app/search.ts` | `a690e4b1ffdde31ac90511f3b1dc227846ad0a56` | `https://git.example/lumen-retail/storefront/commit/a690e4b1ffdde31ac90511f3b1dc227846ad0a56` | commit diff path `app/search.ts` | full, restricted |
| `edge-commit-e52fe0b-search` | commit `e52fe0b…` | storefront `app/search.ts` | `e52fe0b97641363a6f2e6ad4972ef1e51f54db7c` | `https://git.example/lumen-retail/storefront/commit/e52fe0b97641363a6f2e6ad4972ef1e51f54db7c` | commit diff path `app/search.ts` | full, restricted |
| `edge-commit-d75559b-event` | commit `d75559b…` | ledger `lib/event.ts` | `d75559b8437dd0c9b9ae71dd0a316066fbb80e00` | `https://git.example/lumen-retail/ledger/commit/d75559b8437dd0c9b9ae71dd0a316066fbb80e00` | commit diff path `lib/event.ts` | full, restricted |

Reason: `commit changed path`.

There is no edge from commit `b7ac091…` to checkout `src/tax.ts`. There is no edge from checkout PR `184` to storefront `src/cart.ts`.

<a id="claim-unsupported-caused-by"></a>

## Unsupported claim

| Field | Value |
| --- | --- |
| Anchor | [`claim-unsupported-caused-by`](#claim-unsupported-caused-by) |
| Claim ID | `claim-unsupported-184-caused-171` |
| Subject | checkout PR `184` |
| Predicate | `caused_by` |
| Object | checkout PR `171` |
| Proposed meaning | PR `184` happened because of PR `171` |
| Evidence IDs | none |
| Status | `unsupported` |
| Why it is excluded | The only shared observation is that both pull requests changed checkout `src/cart.ts`. A shared path is overlap. No review, issue link, commit message or other source record supports causation. Neighborhood, path history, counts and citations must omit this claim for every reader, including `reader-full` |

No supported `references issue` edge exists in this snapshot.

<a id="edge-order"></a>

## Edge order

When a neighborhood page lists mixed types, use this type order, then ascending entity ID of the neighbor:

1. `repository contains pull request`
2. `pull request includes commit`
3. `pull request changed path`
4. `commit changed path`
5. Inverse of the same relationships, using the same type names from the selected entity’s point of view as stated in the answer key

## Cardinality of this snapshot

| Item | Full reader | Restricted reader |
| --- | --- | --- |
| Repositories | 3 | 3 |
| Pull requests | 5 | 4 |
| Commits | 6 | 5 |
| Paths | 5 | 5 |
| Supported contains-PR edges | 5 | 4 |
| Supported includes-commit edges | 6 | 5 |
| Supported PR-changed-path edges | 7 | 6 |
| Supported commit-changed-path edges | 7 | 6 |
| Unsupported claims admitted to results | 0 | 0 |

Restricted pull-request count is 4 because checkout PR `171` is withheld. Restricted path count stays 5 because checkout `src/cart.ts` is still supported by PR `184`.

## Manual reconciliation notes

- Checkout last activity `2026-12-28T15:52:00Z` is later than storefront `2026-12-28T12:00:00Z` and ledger `2026-11-15T10:30:00Z`.
- Checkout PR `184` updated `2026-12-28T15:52:00Z` is later than checkout PR `171` updated `2026-12-22T16:00:00Z`.
- Commit `b7ac091…` was committed at `2026-12-28T15:50:00Z`, two minutes before PR `184` updated.
- Commit `d91f0aa…` changed `src/tax.ts` only. Commit `b7ac091…` changed `src/cart.ts` only. PR `184` changed both paths.
- Storefront PR `184` and `190` share `2026-12-28T12:00:00Z`; number `184` sorts first.
- Storefront `src/cart.ts` was changed only by storefront PR `184`. Checkout path history must not list it.
- Ledger remains in the overview with November activity.
- The `caused_by` claim has an empty evidence list and stays out of every query result.
