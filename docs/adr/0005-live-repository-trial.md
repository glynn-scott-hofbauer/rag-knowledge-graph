# ADR 0005 — Try Nexus on its own public repository

**Phase 2 — Source ingestion · 3D GitHub explorer · P2-F06-W01**

## Context and options

We want feedback on the Phase 3 experience as agents open and merge PRs. Fixtures cannot show today's work. A webhook receiver would require a reachable service and delivery verification. A standalone browser trial lets us try the interactions while Phase 1 contracts evolve.

## Decision and trade-offs

Open [the live explorer](../nexus-live.html) locally. Read a fixed public repository with anonymous requests while the page is visible. Poll every 90 seconds after each sync, allow manual refresh and honor rate-limit pauses. Activity may lag GitHub. Reuse details for PRs with unchanged update timestamps. Reload to discard the in-memory cache.

Limit the feed to one page of 100 issues and PRs combined. Fetch one page each of files and commits for the six most recently updated PRs, with up to 100 rows per page. Show the scope and label incomplete coverage. Rebuild the small graph from the current window. Preserve the selection and camera if available. The panel lists all loaded neighbors, and the ring shows a subset. The background mesh is decorative.

Link issues and PRs by matching the work ID in their titles. This shows a naming match and makes no claim about closure. Treat PR membership and changed paths as separate observations. A file view links to the most recently updated matching PR's diff. Shared paths show overlap only.

## Security and limits

Only contact the fixed public GitHub API over HTTPS. Omit credentials, refuse redirects, render source text literally and construct GitHub links from known routes. Keep the graph in memory. Clear it on access denial. Network failures label the last successful observation as stale. Copying a trail is a local user action. No telemetry, private data or credentials belong in this trial.

The experiment does not implement durable ingestion, snapshot consistency across requests, private access, or the full Phase 2 exit test. Keep it separate from the offline runner. Replace the direct browser reads with the authorized query boundary before supporting any private sources.

## Validation

Run `node --test tests/live-explorer.test.mjs` with Node 22 for synthetic graph and refresh checks. Try the [README walkthrough](../../README.md#explore-this-repository) with a real PR. Confirm the issue and paths against GitHub, refresh while focused, then disconnect and verify stale status. Note any point where the reason for a link or the way back is unclear.
