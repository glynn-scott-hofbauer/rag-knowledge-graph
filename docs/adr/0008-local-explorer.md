# ADR 0008 — Serve the explorer from a local Python process

**Phase 3 — Connected knowledge · 3D GitHub explorer · P3-F12-W01, W02, W03**

## Context and options

The explorer has to read SQLite through the reader boundary. A static page cannot. A web framework and a WebGL library would add packages, a build step and dependency review for one local user and small neighborhoods.

## Decision and trade-offs

Use the standard library HTTP server, plain JavaScript modules and a 2D canvas with its own 3D projection. Labels are HTML buttons, so the scene and the list share selection, focus and evidence. The page asks for one bounded neighborhood at a time and asks again on Back.

Search becomes a fifth read. It matches visible names literally, returns up to 50 rows and reports incomplete coverage when any import does. A file result names a supporting pull request, which the history read needs.

Each position comes from a hash of the entity ID. New or hidden records cannot move anything, at the cost of occasional crowding. The scene labels up to 13 neighbors and draws the rest as selectable dots. The list holds every row.

One process handles one refresh at a time. Every read loads all imported records. This needs indexes before large imports.

## Security

The reader is fixed at startup and never taken from a request. Continuations are rebuilt with that reader. The server binds to loopback, checks `Host`, `Origin` and `Sec-Fetch-Site`, sends no CORS headers and requires a same-origin JSON request to refresh. The page runs under a policy that allows only its own files. Source text is inserted as text, and only `https://github.com` links open. Nothing is logged. Other local programs can still connect.

## Validation

[`tests/test_serve.py`](../../tests/test_serve.py) covers the HTTP boundary, including a hidden pull request compared with its physical removal. [`tests/explorer-walkthrough.mjs`](../../tests/explorer-walkthrough.mjs) covers navigation, refresh, withdrawal, rate limiting and lost access in Chrome. Screen readers, touch and other browsers are untested.
