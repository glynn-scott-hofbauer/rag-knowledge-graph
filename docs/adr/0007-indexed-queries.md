# ADR 0007 — Query imported records across repositories

**Phase 3 — Connected knowledge · 3D GitHub explorer · P3-F11-W01**

## Context and options

The four explorer reads worked on one fixture scope. The importer stores each repository in its own scope and assigned no reader, so nothing it saved could be shown. The overview needs several repositories at once. Merging them into one scope would weaken the identity boundary that keeps repeated PR numbers and paths apart. A separate query engine for stored data would duplicate the visibility rules.

## Decision and trade-offs

`IndexedExplorer` reuses the Phase 1 reads and ordering over a configured set of scopes in one tenant. The overview spans those scopes. Every other read follows a selection inside its own scope, and connections never cross scopes. This extends the one-scope query rule in the [system design](../system-design-v0.1.md#four-read-queries).

Each call reloads and validates the stored records. Access changes apply to the next call with no cache to invalidate. Each scope is read in its own transaction, so an overview can combine imports from different moments. Cost grows with everything stored. Measure it with the explorer before adding indexes.

Coverage comes from the last import report and each PR's completeness flags. Results for a file or commit are incomplete when the PR listing was cut short or any visible PR in that repository has a truncated list. An interrupted listing does not advance the refresh time. A scope with no published import contributes nothing.

## Security

The import command grants `nexus-local/local-owner`, the person running it. Calling `run_import` without permissions still grants nobody. The allow set applies to every current record in the scope when an import commits, including records outside its window. A failed attempt that commits no records changes no grants. Access to the SQLite file bypasses reader checks.

A malformed stored graph returns `unavailable` for every configured scope. Counts, coverage and times derive only from visible records.

## Validation

Run `python3 -m unittest tests.test_indexed_explorer -v`. It drives the real importer and SQLite store with scripted responses, and compares a hidden PR with its physical removal. See [querying imported records](../github-import.md#query-imported-records) for a live check.
