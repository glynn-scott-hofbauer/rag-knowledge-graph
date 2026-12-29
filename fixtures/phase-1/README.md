# Phase 1 fictional reference

Human-readable history and hand-checked answer key for **Phase 1 — Foundation**, feature **3D GitHub explorer**, work item **P1-F02-W01**.

This folder is the source of truth for later encoding and query tests. It is independent of query implementation and machine file format. All names, hosts, people and records are fictional.

| Document | Purpose |
| --- | --- |
| [history.md](history.md) | Snapshot, readers, repositories, pull requests, commits, paths, edges, evidence and the unsupported claim |
| [answer-key.md](answer-key.md) | Expected ordered results, counts and citations for the four design queries and three readers |

## Story

The README exploration path is:

```text
checkout → PR #184 → src/cart.ts → PR #171
                   ↘ commit b7ac091
```

A full reader can follow that path. A restricted reader can open checkout PR `184` and `src/cart.ts`, and sees no trace of PR `171`. A shared path means “also changed this path”. It does not mean one change caused the other.

## How to check this reference

1. Read [history.md](history.md) from the snapshot constants through the edge list.
2. Follow each source locator and confirm the revision, time and permission scope.
3. Compare [answer-key.md](answer-key.md) with those records for the full reader, the restricted reader and the unknown reader.
4. Confirm that storefront PR `184` and storefront `src/cart.ts` stay separate from checkout, that ledger remains visible while quiet, that the storefront tie breaks by pull-request number, and that the unsupported `caused_by` claim never appears in results.

Later issues encode these records, implement the queries and add visibility tests. This reference does not load a connector or run those queries.

## Machine fixtures

[snapshot.json](snapshot.json) encodes the fictional history as version 1 source records. [restricted.json](restricted.json) physically omits checkout PR 171, its commit, its coverage entry and the unsupported candidate that refers to it. It preserves all visible keys, revisions and observation times. The two files can be replayed through `JsonFixtureConnector` with `validate_engineering_record` as the record validator. These fixture files are test inputs and contain synthetic authority only.

A PR record contains repository identity, PR number, commit membership and the `changes` array. Evidence pointers `/repositoryId`, `/commits/0` and `/changes/0` name values inside that record's immutable revision. The corresponding source links come from `uri`, `content.commitsUri` and `content.filesUri`. File paths derive from PR changes, and a commit's own paths remain separate from those PR changes. Base revisions are included when recorded in the history. The `candidate` record carries no evidence and cannot support a result.

Reconcile counts and evidence locations offline with `python3 -m unittest tests.test_json_fixture`.
