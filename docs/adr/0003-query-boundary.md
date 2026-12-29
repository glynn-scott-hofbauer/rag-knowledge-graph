# ADR 0003 — Expose four bounded reads

**Status** — Selected for [System Design v0.1](../system-design-v0.1.md). Transport and rendering remain open.

## Context and options

A reader needs to find activity, inspect a relationship and continue from a file. Sending the entire graph to a client makes the client responsible for filtering. A general graph query language permits arbitrary expansion and requires its own validation and cost controls.

## Decision and trade-offs

Expose [overview, activity, neighbors and history](../system-design-v0.1.md#four-read-queries) as read-only in-process functions. Accept typed selection arguments and a page bound. Execute against one authorized snapshot per call. Return ordered rows with reasons, revision citations, visible totals and coverage. Both visual and list presentations can use the same data.

One hop per expansion makes paths explainable. Longer investigations require more calls. A limit of 50 bounds rows returned, while computing exact visible totals may still scan an entire collection. This is acceptable for a small fixture. Measure before choosing indexes or a service protocol.

## Security

No caller supplies predicates, executable text or traversal programs. Validate selections and continuations in the current reader view. Never let a continuation confer access. Display source text literally. Distinguish incomplete visible coverage from an empty collection without explaining omissions caused by permissions.

## Validation

Compare all four reads against the hand-checked results for each reader. Page through tied updates, try an invalid bound and reuse a continuation with another reader or selection. Check an unrelated repository with the same path, the reverse commit edge and the lack of a commit-to-file assertion. Confirm reads leave the snapshot unchanged.
