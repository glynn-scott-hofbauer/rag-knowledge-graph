# ADR 0006 — Commit source batches in a local SQLite file

**Status** — Implemented for [Phase 2 — Source ingestion](../roadmap.md#phase-2--source-ingestion) in P2-F08-W01.

## Decision

Use Python's standard-library SQLite driver for durable local ingestion. The Phase 1 [in-memory store](0001-local-runtime.md) can replay its fictional history on startup. The bounded importer needs to keep its last committed position across invocations. A flat snapshot file would require coordinating atomic replacement, replay metadata and concurrent writes. SQLite keeps those writes in a single transaction and serializes writers without a service.

Each tenant and connector instance owns one ordered stream. The store validates the requested scope, checkpoint, limit and page shape through `Batch.validate`. Inside the write transaction it verifies any overlapping changes, applies the new suffix, and advances the checkpoint and stream status together. A failure rolls back the entire page. An upsert installs the supplied policy. A permissions change replaces the policy on an existing record without changing its revision. An explicit delete removes the current record. Deleting an absent key leaves it absent. A later explicit upsert can restore it.

The store keeps a fingerprint per committed sequence and per source key and revision. The sequence fingerprint covers the complete change payload, including observation metadata and policy. The revision fingerprint covers immutable content. A repeated key and revision may therefore carry updated policy or observation metadata at a new sequence. Revision identifiers are opaque. Upserts are ordered by sequence. The fingerprints let the store detect conflicting replays and reused revisions after supersession, deletion or restart. Their storage grows with the stream. Compaction, migrations and scale measurements are future work.

## Consumer boundary for #26

Use `SourceStore(path)` from `nexus.source_store` with the same local database path and scope on later invocations. The path's parent directory must exist. Start with `store.progress(scope)`, then pass its checkpoint and the requested positive page limit to the connector. Give the returned page to the store with the original request arguments.

```python
progress = store.progress(scope)
after = progress.checkpoint
batch = connector.read(scope, after, page_limit)
progress = store.apply(scope, after, page_limit, batch)
```

Use the returned progress when requesting the next page. An unused scope starts at checkpoint zero with `done=False`. A page can replay all or part of the committed prefix and use a different page size. Matching old changes leave current records and progress alone. A gap or any conflicting event raises `ValueError`. A page that advances the checkpoint replaces `done` with the page's value. An empty terminal page at the current checkpoint can also persist completion. Connector failures and application errors must be surfaced by the runner. A failed page leaves the last committed snapshot intact, so report the current attempt's failure even if an earlier attempt had completed.

Use `store.snapshot(scope)` to inspect a consistent pair of progress and current records, sorted by external ID. Records include source links, observation timestamps and policies. The runner owns collection-level coverage, freshness reporting and publication decisions. Scope identifies a stable, appendable sequence with immutable committed events. Resume or retry must use the same sequence, including its original observation timestamps. A fresh enumeration that reassigns sequence numbers needs a different scope or a fresh database. Connector orchestration and reconciliation belong to later work.

## Access and retention

The store is an ingestion interface for a trusted local runner and can contain restricted records. Keep the database and its journal in an approved directory with restricted filesystem access. It has no reader-facing query API. Downstream views must check the current record's policy and withdraw derived evidence on revocation or removal. Logical deletion removes the record from current snapshots and retains replay metadata. Physical erasure from database pages, journals and backups requires a separate retention procedure.

## Verification

Run `python3 -m unittest tests.test_source_store -v`. The offline tests use fictional documents, resume from a second Python process, inject a failure while writing the checkpoint, compare the final current records with a clean import, and cover scope isolation, permission changes, explicit removal and conflicting replay. Live GitHub import and collection-level coverage are follow-up work.
