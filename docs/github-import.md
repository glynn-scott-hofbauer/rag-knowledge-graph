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

A terminal checkpoint means the local batch committed. Read `last_committed_import.coverage_complete` and its coverage rows to see whether the requested source window hit a limit. A failed import exits nonzero and keeps the prior committed batch intact. Offline inspection labels its results historical. It does not check current GitHub access and is for a trusted local operator only.

An omitted record remains stored. A truncated PR cannot replace a stored revision with more complete details. The report lists retained prior revisions and counts records outside the observed window. Those records can be older than the latest import. Removal and loss of access are handled by the separate reconciliation work.

## Refresh and resume

```sh
python3 -m nexus.import_github refresh glynn-scott-hofbauer/rag-knowledge-graph \
  --db local-data/nexus.sqlite3 --max-pull-requests 5 --max-requests 20
```

Refresh overlaps the previous import by re-reading the newest PR window ordered by update time, bounded by `--max-pull-requests`. It reuses complete commit and file records when the observed PR fields, including head and base revisions, still match. Coverage for reused details retains the earlier observation time. Changed PRs and missing or incomplete details are fetched again. This window can miss work that falls behind the configured limit, so use a wide enough window for the update volume.

On a transient failure or request-budget stop, finished PRs and their coverage commit together. The run reports `paused`, exits nonzero, and includes `retry_at` in the report. Re-run the same command with the same database and repository after that time. It reads a fresh bounded listing and resumes from the committed records. GitHub retry and reset hints take precedence over the default delay. For a fixed request budget, use enough requests to re-read the listing and finish at least one outstanding PR. An interrupted PR restarts from its first detail page. The command exits on paused runs without waiting or scheduling retries.

Use `import` for a fresh read of PR details across the requested window. Neither command infers removal from absence in that window.

Verify with `python3 -m unittest tests.test_import_github tests.test_github_refresh`.
