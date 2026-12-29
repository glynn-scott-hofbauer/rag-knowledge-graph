# ADR 0001 — Run the offline demo in one Python process

**Status** — Selected for [System Design v0.1](../system-design-v0.1.md). Implementation and measurement are pending.

## Context and options

The first proof needs repeatable reads, updates and access changes on a small fictional history. A local SQLite file could preserve checkpoints across restarts. A graph service could exercise a future deployment. Both introduce state that tests must isolate and reset.

## Decision and trade-offs

Use Python 3.11 or later with standard-library typed records, dictionaries keyed by scoped IDs and `unittest` discovery. Run the connector, extractor, store and four queries synchronously. Stage changes separately and swap in the validated snapshot and checkpoint together. No server, background jobs or model calls are needed.

A clean process can reproduce the run from one input file. Memory use grows with the fixture and staging a batch costs extra space. Restart requires replay. This choice gives no evidence of durable recovery, concurrency or production capacity.

## Security

Run with read access to fictional inputs only. No credentials or network access are required. The runner controls identity and owns the store. Reader isolation applies at the query boundary. Anyone with direct access to the source file can read the fiction.

## Validation

In a clean checkout with a supported interpreter, run `python3 -m unittest discover` without credentials or services. Require a nonzero test count. Repeat in a new process and compare ordered outputs. Interrupt publication and verify no partial batch becomes readable. Revisit storage when real import size and recovery time can be measured.
