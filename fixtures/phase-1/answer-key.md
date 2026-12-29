# Phase 1 two-reader answer key

Hand-checked expected results for the four design queries against [history.md](history.md). As-of time and refresh time are `2026-12-28T16:00:00Z`. Coverage is complete for the records each reader is allowed to see.

Related documents: [index](README.md) · [history](history.md)

Queries:

1. Overview
2. Repository activity
3. Neighborhood
4. Path history

Readers: `reader-full`, `reader-restricted`, `reader-unknown`.

A shared path is cited as `also changed this path`. Results never say that one pull request caused another. The unsupported claim [`claim-unsupported-184-caused-171`](history.md#claim-unsupported-caused-by) is absent from every table below.

Unknown-reader requests are denied. The denial names no repository, pull request, path, count of hidden work, or citation.

Direct lookup of checkout PR `171` by `reader-restricted` returns the same not-found result as lookup of checkout PR `999`. Direct lookup of commit `71f426e749b985f5e965fa20ace81466ebb99f27` by `reader-restricted` is also not found.

## Citation form

Each visible row cites:

- source locator
- source revision
- evidence location from the matching edge in the history

## 1. Overview

Default limit `10`. Last activity is computed only from pull requests the reader may see.

### `reader-full`

Visible repository count: `3`. Next cursor: none.

| Order | Repository | Last observed activity | Activity source | Visible PR count | Citation |
| --- | --- | --- | --- | --- | --- |
| 1 | checkout | `2026-12-28T15:52:00Z` | checkout PR `184` | 2 | `https://git.example/lumen-retail/checkout/pull/184` at `rev-checkout-184-3` |
| 2 | storefront | `2026-12-28T12:00:00Z` | storefront PR `184` | 2 | `https://git.example/lumen-retail/storefront/pull/184` at `rev-storefront-184-1` |
| 3 | ledger | `2026-11-15T10:30:00Z` | ledger PR `12` | 1 | `https://git.example/lumen-retail/ledger/pull/12` at `rev-ledger-12-1` |

Storefront’s last-activity source is PR `184` because `184` and `190` share `2026-12-28T12:00:00Z` and the tie-breaker prefers the lower pull-request number.

### `reader-restricted`

Visible repository count: `3`. Next cursor: none. Checkout’s visible PR count is `1`. No field names PR `171`.

| Order | Repository | Last observed activity | Activity source | Visible PR count | Citation |
| --- | --- | --- | --- | --- | --- |
| 1 | checkout | `2026-12-28T15:52:00Z` | checkout PR `184` | 1 | `https://git.example/lumen-retail/checkout/pull/184` at `rev-checkout-184-3` |
| 2 | storefront | `2026-12-28T12:00:00Z` | storefront PR `184` | 2 | `https://git.example/lumen-retail/storefront/pull/184` at `rev-storefront-184-1` |
| 3 | ledger | `2026-11-15T10:30:00Z` | ledger PR `12` | 1 | `https://git.example/lumen-retail/ledger/pull/12` at `rev-ledger-12-1` |

Checkout last activity stays `2026-12-28T15:52:00Z` because PR `184` remains visible.

### `reader-unknown`

Denied. Repository list empty. Visible repository count omitted or `0` with a denial status. No last-activity timestamps.

### Limit `1`

| Reader | First page | Next cursor | Page count |
| --- | --- | --- | --- |
| `reader-full` | checkout | after `nexus-demo/github-fixture/repository/lumen-retail/checkout` | 1 of 3 visible |
| `reader-restricted` | checkout | after `nexus-demo/github-fixture/repository/lumen-retail/checkout` | 1 of 3 visible |
| `reader-unknown` | denied | none | denied |

The restricted first page still reports checkout visible PR count `1`.

## 2. Repository activity

Default limit `10`. Order: update time descending, then pull-request number ascending.

### Checkout

#### `reader-full`

Visible PR count: `2`.

| Order | PR | Title | State | Author | Updated | Citation |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 184 | Fix cart rounding | open | `mira.chen` | `2026-12-28T15:52:00Z` | `https://git.example/lumen-retail/checkout/pull/184` at `rev-checkout-184-3` |
| 2 | 171 | Handle empty carts | merged | `owen.park` | `2026-12-22T16:00:00Z` | `https://git.example/lumen-retail/checkout/pull/171` at `rev-checkout-171-2` |

#### `reader-restricted`

Visible PR count: `1`.

| Order | PR | Title | State | Author | Updated | Citation |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 184 | Fix cart rounding | open | `mira.chen` | `2026-12-28T15:52:00Z` | `https://git.example/lumen-retail/checkout/pull/184` at `rev-checkout-184-3` |

#### Limit `1` on checkout

| Reader | First page | Next cursor | Visible total |
| --- | --- | --- | --- |
| `reader-full` | PR `184` | after `nexus-demo/github-fixture/pull_request/lumen-retail/checkout#184` | 2 |
| `reader-restricted` | PR `184` | none | 1 |

The restricted cursor is empty. A cursor that pointed at PR `171` would reveal hidden work.

### Storefront, both authorized readers

Visible PR count: `2`. The tied timestamp is broken by pull-request number.

| Order | PR | Title | State | Author | Updated | Citation |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 184 | Keep search filters | open | `lina.vogel` | `2026-12-28T12:00:00Z` | `https://git.example/lumen-retail/storefront/pull/184` at `rev-storefront-184-1` |
| 2 | 190 | Add sorting options | open | `lina.vogel` | `2026-12-28T12:00:00Z` | `https://git.example/lumen-retail/storefront/pull/190` at `rev-storefront-190-1` |

Storefront PR `184` is titled `Keep search filters`. It is not checkout’s `Fix cart rounding`.

### Ledger, both authorized readers

Visible PR count: `1`.

| Order | PR | Title | State | Author | Updated | Citation |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 12 | Trace ledger writes | merged | `samir.holt` | `2026-11-15T10:30:00Z` | `https://git.example/lumen-retail/ledger/pull/12` at `rev-ledger-12-1` |

### `reader-unknown`

Denied for checkout, storefront and ledger. No titles or counts.

## 3. Neighborhood

Default limit `20`. Each row includes the reason and the evidence citation. Inverse rows are listed from the selected entity.

### Repository checkout

#### `reader-full` — neighbor count `2`

| Order | Neighbor | Reason | Citation |
| --- | --- | --- | --- |
| 1 | checkout PR `184` | repository contains pull request | `https://git.example/lumen-retail/checkout/pull/184` at `rev-checkout-184-3`, pull request repository field |
| 2 | checkout PR `171` | repository contains pull request | `https://git.example/lumen-retail/checkout/pull/171` at `rev-checkout-171-2`, pull request repository field |

#### `reader-restricted` — neighbor count `1`

| Order | Neighbor | Reason | Citation |
| --- | --- | --- | --- |
| 1 | checkout PR `184` | repository contains pull request | `https://git.example/lumen-retail/checkout/pull/184` at `rev-checkout-184-3`, pull request repository field |

### Checkout PR `184`, both authorized readers — neighbor count `5`

| Order | Neighbor | Reason | Citation |
| --- | --- | --- | --- |
| 1 | checkout | repository contains pull request | `https://git.example/lumen-retail/checkout/pull/184` at `rev-checkout-184-3`, pull request repository field |
| 2 | commit `b7ac091a8c3e1d4f6b9a0c2e5d7f8a1b3c4d5e6f` | pull request includes commit | `https://git.example/lumen-retail/checkout/pull/184/commits` at `rev-checkout-184-3`, commit list entry `b7ac091a8c3e1d4f6b9a0c2e5d7f8a1b3c4d5e6f` |
| 3 | commit `d91f0aa4b7c8d9e0f1a2b3c4d5e6f708192a3b4c` | pull request includes commit | `https://git.example/lumen-retail/checkout/pull/184/commits` at `rev-checkout-184-3`, commit list entry `d91f0aa4b7c8d9e0f1a2b3c4d5e6f708192a3b4c` |
| 4 | checkout `src/cart.ts` | pull request changed path | `https://git.example/lumen-retail/checkout/pull/184/files` at `rev-checkout-184-3`, changed-file row `src/cart.ts` |
| 5 | checkout `src/tax.ts` | pull request changed path | `https://git.example/lumen-retail/checkout/pull/184/files` at `rev-checkout-184-3`, changed-file row `src/tax.ts` |

Commit neighbors sort by full SHA: `b7ac091…` before `d91f0aa…`. Path neighbors sort by exact path: `src/cart.ts` before `src/tax.ts`. PR `184` does not list PR `171` as a neighbor. The unsupported `caused_by` claim is omitted.

### Commit checkout `b7ac091`, both authorized readers — neighbor count `2`

| Order | Neighbor | Reason | Citation |
| --- | --- | --- | --- |
| 1 | checkout PR `184` | pull request includes commit | `https://git.example/lumen-retail/checkout/pull/184/commits` at `rev-checkout-184-3`, commit list entry `b7ac091a8c3e1d4f6b9a0c2e5d7f8a1b3c4d5e6f` |
| 2 | checkout `src/cart.ts` | commit changed path | `https://git.example/lumen-retail/checkout/commit/b7ac091a8c3e1d4f6b9a0c2e5d7f8a1b3c4d5e6f`, commit diff path `src/cart.ts` |

This neighborhood does not include checkout `src/tax.ts`. That path belongs to commit `d91f0aa…` and to PR `184`, not to commit `b7ac091…`.

### Checkout PR `171`

#### `reader-full` — neighbor count `3`

| Order | Neighbor | Reason | Citation |
| --- | --- | --- | --- |
| 1 | checkout | repository contains pull request | `https://git.example/lumen-retail/checkout/pull/171` at `rev-checkout-171-2`, pull request repository field |
| 2 | commit `71f426e749b985f5e965fa20ace81466ebb99f27` | pull request includes commit | `https://git.example/lumen-retail/checkout/pull/171/commits` at `rev-checkout-171-2`, commit list entry `71f426e749b985f5e965fa20ace81466ebb99f27` |
| 3 | checkout `src/cart.ts` | pull request changed path | `https://git.example/lumen-retail/checkout/pull/171/files` at `rev-checkout-171-2`, changed-file row `src/cart.ts` |

#### `reader-restricted`

Not found. Same result as checkout PR `999`. Neighbor count is not reported as `0` with a hidden-record warning.

### Path checkout `src/cart.ts`

#### `reader-full` — neighbor count `2`

| Order | Neighbor | Reason | Citation |
| --- | --- | --- | --- |
| 1 | checkout PR `184` | also changed this path | `https://git.example/lumen-retail/checkout/pull/184/files` at `rev-checkout-184-3`, changed-file row `src/cart.ts` |
| 2 | checkout PR `171` | also changed this path | `https://git.example/lumen-retail/checkout/pull/171/files` at `rev-checkout-171-2`, changed-file row `src/cart.ts` |

Order follows pull-request update time: `184` then `171`. Storefront PR `184` is absent.

#### `reader-restricted` — neighbor count `1`

| Order | Neighbor | Reason | Citation |
| --- | --- | --- | --- |
| 1 | checkout PR `184` | also changed this path | `https://git.example/lumen-retail/checkout/pull/184/files` at `rev-checkout-184-3`, changed-file row `src/cart.ts` |

### Path storefront `src/cart.ts`, both authorized readers — neighbor count `1`

| Order | Neighbor | Reason | Citation |
| --- | --- | --- | --- |
| 1 | storefront PR `184` | also changed this path | `https://git.example/lumen-retail/storefront/pull/184/files` at `rev-storefront-184-1`, changed-file row `src/cart.ts` |

Checkout pull requests are absent. Storefront PR `190` is absent because it changed `app/search.ts` only.

### Path checkout `src/tax.ts`, both authorized readers — neighbor count `1`

| Order | Neighbor | Reason | Citation |
| --- | --- | --- | --- |
| 1 | checkout PR `184` | also changed this path | `https://git.example/lumen-retail/checkout/pull/184/files` at `rev-checkout-184-3`, changed-file row `src/tax.ts` |

### Limit `1` on checkout PR `184` neighborhood, both authorized readers

First page: checkout repository, reason `repository contains pull request`. Next cursor: after neighbor `nexus-demo/github-fixture/repository/lumen-retail/checkout`. Visible neighbor total remains `5`.

### `reader-unknown`

Denied for every neighborhood request above.

## 4. Path history

Path history returns other pull requests that changed the exact path in the same repository, excluding the starting pull request. Order: update time descending, then pull-request number ascending. Default limit `10`.

### Start at checkout PR `184`, path `src/cart.ts`

#### `reader-full` — result count `1`

| Order | PR | Title | State | Updated | Reason | Citation |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 171 | Handle empty carts | merged | `2026-12-22T16:00:00Z` | also changed this path | `https://git.example/lumen-retail/checkout/pull/171/files` at `rev-checkout-171-2`, changed-file row `src/cart.ts` |

This is the README step from `src/cart.ts` to older PR `171`. The citation supports overlap only.

#### `reader-restricted` — result count `0`

Empty list. Next cursor none. No citation. No mention of PR `171`. The empty authorized result is complete for this reader.

### Start at checkout PR `171`, path `src/cart.ts`

#### `reader-full` — result count `1`

| Order | PR | Title | State | Updated | Reason | Citation |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 184 | Fix cart rounding | open | `2026-12-28T15:52:00Z` | also changed this path | `https://git.example/lumen-retail/checkout/pull/184/files` at `rev-checkout-184-3`, changed-file row `src/cart.ts` |

#### `reader-restricted`

Not found, because the starting pull request is not found.

### Start at checkout PR `184`, path `src/tax.ts`, both authorized readers — result count `0`

Empty list. PR `171` did not change `src/tax.ts`.

### Start at storefront PR `184`, path `src/cart.ts`, both authorized readers — result count `0`

Empty list. No other storefront pull request changed storefront `src/cart.ts`. Checkout PR `184` and checkout PR `171` are excluded because they belong to another repository.

### Start at storefront PR `184`, path `app/search.ts`, both authorized readers — result count `1`

| Order | PR | Title | State | Updated | Reason | Citation |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 190 | Add sorting options | open | `2026-12-28T12:00:00Z` | also changed this path | `https://git.example/lumen-retail/storefront/pull/190/files` at `rev-storefront-190-1`, changed-file row `app/search.ts` |

### `reader-unknown`

Denied for every path-history request above.

## Exploration walkthrough

Expected authorized journey for the README story, using neighborhood and path history:

1. Overview lists checkout first.
2. Checkout activity lists PR `184` first.
3. PR `184` neighborhood includes commit `b7ac091…` and path `src/cart.ts`.
4. Commit `b7ac091…` neighborhood includes checkout `src/cart.ts` and does not include `src/tax.ts`.
5. Path history from PR `184` on checkout `src/cart.ts` returns PR `171` for `reader-full` and an empty list for `reader-restricted`.
6. Returning to PR `184` restores the same five authorized neighbors for both authorized readers.

## Why excluded records stay out

| Candidate | Why a query omits it |
| --- | --- |
| Storefront PR `184` on checkout `src/cart.ts` history | Path identity includes the repository. The storefront path is a different entity |
| Checkout PR `184` on storefront `src/cart.ts` history | Same scoped-identity rule in the other direction |
| Checkout `src/tax.ts` on commit `b7ac091…` | The commit diff lists only `src/cart.ts` |
| Claim `claim-unsupported-184-caused-171` | Evidence list is empty. Shared-path overlap is already represented by `also changed this path` |
| Checkout PR `171` for `reader-restricted` | The reader lacks a grant. Counts, activity, neighborhood, path history and citations are computed from the remaining authorized records |
| Any named record for `reader-unknown` | Authority is missing, so the request is denied |

## Hand check against source records

| Check | Result |
| --- | --- |
| README path uses checkout, PR `184`, `src/cart.ts`, PR `171` and commit `b7ac091` | Present in history with matching titles, states and times |
| Full reader path history from PR `184` / `src/cart.ts` | One row: PR `171` |
| Restricted reader path history from PR `184` / `src/cart.ts` | Zero rows |
| Restricted checkout activity count | `1` |
| Full checkout activity count | `2` |
| Overview repository count for both authorized readers | `3`, including quiet ledger |
| Storefront tie | PR `184` before PR `190` at `2026-12-28T12:00:00Z` |
| Same number and path in storefront | Isolated by scoped IDs |
| Unsupported claim | Listed in history, absent from this answer key’s result tables |
| Unknown reader | Denied on all four queries |
| Commit `b7ac091…` full SHA | `b7ac091a8c3e1d4f6b9a0c2e5d7f8a1b3c4d5e6f` |
| Snapshot times | All source times are at or before `2026-12-28T16:00:00Z` |
