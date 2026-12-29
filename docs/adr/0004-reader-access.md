# ADR 0004 — Build a default-deny view before traversal

**Status** — Selected for [System Design v0.1](../system-design-v0.1.md). Applies to synthetic readers only.

## Context and options

Filtering the last page can still reveal a hidden PR through a count, an empty page or recent activity. Separate precomputed graphs per reader simplify reads but duplicate data and risk stale grants on revocation.

## Decision and trade-offs

Resolve a trusted reader for each call. Require matching tenant and connector scope and an explicit current grant for every piece of evidence in a support. Construct a temporary view of supported facts and visible endpoints before traversal. Apply the [visibility rules](../system-design-v0.1.md#visibility-and-evidence) to properties, coverage and citations too. Recompute after any policy change, even when content is identical.

This costs work on each call and a missing grant can hide real work. It avoids invalidating a shared result cache and gives a direct comparison with a dataset in which forbidden records never existed.

## Security

Unknown identity or scope fails closed. A hidden target and an absent one have the same observable error. Do not reveal hidden IDs through explanations, cursors, layout, timestamps or logs. Remove stale client state on access changes. This design covers observable query results and captured logs. It does not establish timing isolation, authenticate real users or secure files against local machine access.

## Validation

Run the [worked trace](../system-design-v0.1.md#worked-trace) with both readers. Compare the restricted transcript, including logs and page boundaries, with the physically reduced input. Repeat after a same-revision revocation and an old batch replay. A still-authorized reader must retain the path. Try missing permissions, cross-tenant IDs and a direct citation request after revocation.
