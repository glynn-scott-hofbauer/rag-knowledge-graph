# ADR 0002 — Replay ordered changes from versioned JSON

**Status** — Selected for [System Design v0.1](../system-design-v0.1.md). The human reference and machine inputs are separate deliverables.

## Context and options

An editable history must reproduce the same revisions, evidence and access changes on every run. A table of final rows loses event order. Python objects couple the format to the runner and execute code on load. A database dump requires a matching engine and schema.

## Decision and trade-offs

Use one UTF-8 JSON object per scope. Require `schemaVersion` (integer 1), `scope`, `asOf`, `coverage` and an ordered `changes` array. Encode tuples as arrays, named records as objects and allow sets as arrays of distinct principal IDs. Use explicit UTC times and no generated IDs. Each change carries `sequence`, `key` and `op` plus `record` for an upsert or `allow` for a permissions replacement. Deletion has no payload. Follow the [connector rules](../system-design-v0.1.md#ordered-connector-changes).

A coverage entry names a collection and optional parent ID, its completeness, observation time and permissions. Use a local logical URI per source. Resolve evidence pointers relative to the content of the keyed revision, so changing batch boundaries cannot move a citation. For example, `/changes/0` selects the first change inside a source record. It never indexes the connector event stream.

The format is reviewable and needs no parser dependency. It repeats metadata and assumes the input fits in memory. The answer key stays outside the connector. A filtered test copy can renumber its own sequence from 1 without changing visible identities or times.

## Security

Read only the configured fictional file. Reject duplicate object keys, unsupported versions, malformed fields, scope mismatches and unresolved references. Treat missing authority as denial. A candidate with an empty support list may be represented for a negative test. It can never prove a fact. Never dereference a URI supplied by the file.

## Validation

Replay with different page sizes and inspect the same citations. Compare reloading, replacement and deletion against the final expected state. Try a bad revision, a broken pointer and an unsupported candidate separately. The first two must fail validation and the last must produce no edge. Check that no query reads the answer key.
