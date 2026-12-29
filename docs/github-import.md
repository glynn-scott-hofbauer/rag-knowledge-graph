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

An omitted record remains stored. A truncated PR cannot replace a stored revision with more complete details. The report lists retained prior revisions and counts records outside the observed window. Those records can be older than the latest import. Reconciliation and resumable incremental refresh are covered by separate issues.

Verify with `python3 -m unittest tests.test_import_github`.
