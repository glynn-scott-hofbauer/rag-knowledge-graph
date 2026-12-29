# Phase 2 source ingestion exit report

**Phase 2 — Source ingestion · 3D GitHub explorer · P2-F10-W01**

**Result** — The bounded live import and deterministic recovery checks passed. Tested code was `589117d0b37193325cbc607f17a1baab56df41b4` on December 29, 2026, with Python 3.14.5 and Node 22.23.5.

## Live GitHub verification

From a clean checkout, create a temporary SQLite database and run the anonymous importer. Counts and specific PRs can change as GitHub receives updates.

```sh
trial=$(mktemp -d)
for repo in glynn-scott-hofbauer/rag-knowledge-graph psf/requests; do
  python3 -m nexus.import_github import "$repo" --db "$trial/exit.sqlite3" \
    --max-pull-requests 2 --max-pages 3 --max-requests 12
  python3 -m nexus.import_github refresh "$repo" --db "$trial/exit.sqlite3" \
    --max-pull-requests 2 --max-pages 3 --max-requests 12
done
```

| Repository | First import | Repeat refresh | Coverage |
| --- | --- | --- | --- |
| Nexus | 7 records, 6 requests, checkpoint 7 | 0 upserts, 2 requests, 2 PRs reused | Both PR detail lists complete. Repository PR list ended at the configured item limit. |
| Requests | 6 records, 6 requests, checkpoint 6 | 0 upserts, 2 requests, 2 PRs reused | Both PR detail lists complete. Repository PR list ended at the configured item limit. |

Both repositories shared one database and used separate scopes. The first run matched repository identity and links against GitHub. For each PR, the stored source URL, title, state, update time, head and base matched the individual GitHub PR. All commit SHA sequences and changed path, status and previous path sets matched as well.

| GitHub PR | Head | Commits | Changed paths |
| --- | --- | ---: | ---: |
| [Nexus #34](https://github.com/glynn-scott-hofbauer/rag-knowledge-graph/pull/34) | `a5ec2a25cfd156a897fb27ca450ee1289e4efbd5` | 2 | 6 |
| [Nexus #35](https://github.com/glynn-scott-hofbauer/rag-knowledge-graph/pull/35) | `3abe24c7480c5a66b504bcad7f4471b9f9c19310` | 2 | 9 |
| [Requests #7619](https://github.com/psf/requests/pull/7619) | `d0b8ec6d2ec494ee7e9a50b2b7064faa2f93bb02` | 2 | 1 |
| [Requests #7660](https://github.com/psf/requests/pull/7660) | `511127469096bcff59c1a1a3019d3b1622181e87` | 1 | 1 |

Use `gh api "repos/$repo"` to check the repository and `gh api "repos/$repo/pulls/$pr"` to check each PR. Compare its `/commits?per_page=100` and `/files?per_page=100` endpoints with the PR record's `commits` and `changes` in `SourceStore.snapshot(("nexus-local", f"github-public:{repo}"))`. All sampled detail collections fit a single API page. Do not save GitHub response bodies in the project.

### Live pause and resume

```sh
repo=glynn-scott-hofbauer/rag-knowledge-graph
python3 -m nexus.import_github refresh "$repo" --db "$trial/resumed.sqlite3" \
  --max-pull-requests 2 --max-pages 3 --max-requests 4
# Expect a nonzero exit and status paused after one PR completes.
python3 -m nexus.import_github refresh "$repo" --db "$trial/resumed.sqlite3" \
  --max-pull-requests 2 --max-pages 3 --max-requests 4
```

The first invocation paused at checkpoint 4 with `request_limit`. The second reused the saved PR, wrote three records and reached checkpoint 7. Its current records matched the independent Nexus import on scoped IDs, revisions, content, metadata, permissions and source timestamps. Local observation times can differ.

## Deterministic failure and replay verification

Run `python3 -m unittest tests.test_phase_2_exit -v`. The scripted GitHub test uses the same importer and SQLite store as the live check.

| Scenario | Observed result |
| --- | --- |
| Rate limit halfway through the second PR | The first PR committed with incomplete coverage. A reopened database resumed after the retry window. |
| Replay the exact committed batch | Records, coverage and progress were unchanged. |
| Change the surviving PR and confirm a missing PR by direct lookup | The old path, unavailable PR and unreferenced commit were withdrawn. A shared commit remained. |
| Compare the reconciled store with a clean import | Current records matched, including revision, content and policy. |
| Lose repository access, then fail a recovery attempt | The scope stayed unavailable with no current records. A later successful observation restored the clean result. |

## Portability and suite results

- `python3 -m unittest tests.test_offline_adapters -v` passed 10 tests. Local documents and fictional GitHub PR, Jira and Confluence sources use the same contracts across engineering, policy and finance.
- `python3 -m unittest discover` passed 81 tests. `node --test tests/live-explorer.test.mjs` passed 4 tests.

The live part verifies two bounded public repositories. Repository-wide coverage was intentionally incomplete, and the live interruption used the CLI's request budget. Rate limiting, deletion and access loss were exercised with scripted responses. Private integrations, scheduled refresh and full-history ingestion remain outside this exit test.
