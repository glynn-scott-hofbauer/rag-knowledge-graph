# Import a public GitHub repository from the command line

**Phase 2 — Source ingestion · 3D GitHub explorer · P2-F07-W02**

Run from the repository root with Python 3.11 or later. The anonymous import uses the standard library.

```sh
mkdir -p local-data
python3 -m nexus.import_github import glynn-scott-hofbauer/rag-knowledge-graph \
  --db local-data/nexus.sqlite3 --max-pull-requests 1 --max-requests 4
python3 -m nexus.import_github inspect glynn-scott-hofbauer/rag-knowledge-graph \
  --db local-data/nexus.sqlite3
```

The JSON output gives each stored record's source link, revision, source time and observation time. The last committed report includes the requested limits, finish time, and observed coverage per collection. A repeat import skips unchanged records, while its new report shows when GitHub was checked. See the [adapter limits](github-adapter.md#requests-and-bounds).

A terminal checkpoint means the local batch committed. Read `last_committed_import.coverage_complete` and its coverage rows to see whether the requested source window hit a limit. A transient import failure exits nonzero and preserves committed records. Offline inspection labels its results historical. It does not check current GitHub access and is for a trusted local operator only.

An omitted record remains stored. A truncated PR cannot replace a stored revision with more complete details. The report lists retained prior revisions and counts records outside the observed window. Those records can be older than the latest import. See [reconciliation](#reconciliation) for the evidence needed to withdraw records.

## Refresh and resume

```sh
python3 -m nexus.import_github refresh glynn-scott-hofbauer/rag-knowledge-graph \
  --db local-data/nexus.sqlite3 --max-pull-requests 5 --max-requests 20
```

Refresh overlaps the previous import by re-reading the newest PR window ordered by update time, bounded by `--max-pull-requests`. It reuses complete commit and file records when the observed PR fields, including head and base revisions, still match. Coverage for reused details retains the earlier observation time. Changed PRs and missing or incomplete details are fetched again. This window can miss work that falls behind the configured limit, so use a wide enough window for the update volume.

On a transient failure or request-budget stop, finished PRs and their coverage commit together. The run reports `paused`, exits nonzero, and includes `retry_at` in the report. Re-run the same command with the same database and repository after that time. It reads a fresh bounded listing and resumes from the committed records. GitHub retry and reset hints take precedence over the default delay. For a fixed request budget, use enough requests to re-read the listing and finish at least one outstanding PR. An interrupted PR restarts from its first detail page. The command exits on paused runs without waiting or scheduling retries.

Use `import` for a fresh read of PR details across the requested window. Both commands apply the same rules for record removal.

Verify with `python3 -m unittest tests.test_import_github tests.test_github_refresh`.


## Reconciliation

A successful, fully enumerated PR list makes a previously stored but missing PR eligible for one direct lookup. A direct GitHub `404` means that the PR is unavailable to this connector. GitHub can use this response for both nonexistent and inaccessible resources, so Nexus does not claim which occurred. A positive lookup retains the PR and marks the listing inconsistent. Partial listings never trigger missing-PR lookups. Lookups share the existing request budget.

An updated PR replaces its older file and commit membership. Commit and issue records remain while any stored PR still supports them. Withdrawals, checkpoints and the coverage report commit together. Failed retries cannot restore withdrawn records. A later successful observation can restore them.

If the adapter reports an access failure or a scope identity mismatch after a repository has been stored, the importer withdraws the scope from current local records and reports it unavailable. It keeps the original repository identity pinned. A partial recovery does not reopen the scope. Transient refresh failures report stale status and preserve previously committed records. Offline inspection shows the last stored status and performs no network check.

The store marks withdrawals logically. SQLite retention, backup cleanup and physical erasure are separate deployment concerns.

## Query imported records

The import grants the local reader access to each record it stores. A database created before this change needs one `refresh` per repository. That refresh reads PR details again.

This example lists recent PRs and other imported PRs that changed the same files. Import both repositories first, or edit the list. Run it from the repository root.

```sh
python3 - <<'PY'
from nexus.import_github import LOCAL_READER, repository_scope
from nexus.indexed_explorer import IndexedExplorer
from nexus.source_store import SourceStore

repositories = ["glynn-scott-hofbauer/rag-knowledge-graph", "psf/requests"]
explorer = IndexedExplorer(SourceStore("local-data/nexus.sqlite3"),
                           map(repository_scope, repositories), frozenset({LOCAL_READER}))
for repository in explorer.overview(LOCAL_READER).items:
    activity = explorer.activity(LOCAL_READER, repository["id"])
    print(repository["name"], activity.coverage, activity.refreshed_at)
    for pr in activity.items:
        print("  PR", pr["number"], pr["state"], pr["title"])
        for row in explorer.neighbors(LOCAL_READER, pr["id"], limit=50).items:
            if row["predicate"] == "changed":
                path = row["id"][3][1]
                related = explorer.history(LOCAL_READER, pr["id"], path).items
                if related:
                    print("    ", path, "also changed by", [other["number"] for other in related])
PY
```

`incomplete` means the import window left out activity or a list was cut short. A shared path shows overlap only. The [design record](adr/0007-indexed-queries.md) covers scopes, grants and coverage. Browse the same records in the [local explorer](explorer.md).
