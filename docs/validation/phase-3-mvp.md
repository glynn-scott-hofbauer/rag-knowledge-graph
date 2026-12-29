# Phase 3 MVP release report

**Phase 3 — Connected knowledge · 3D GitHub explorer · P3-F13-W01**

**Result** — Every row of the [release walkthrough](../mvp-plan.md#release-walkthrough) passed on December 29, 2026, from a fresh clone of `38f885d`. One wording fix followed, described under [live refresh](#live-refresh). No one unfamiliar with the project has tried the explorer. The project owner chose to release without that walkthrough.

## Setup

```sh
git clone https://github.com/glynn-scott-hofbauer/rag-knowledge-graph.git && cd rag-knowledge-graph
mkdir -p local-data
python3 -m nexus.import_github refresh glynn-scott-hofbauer/rag-knowledge-graph \
  --db local-data/nexus.sqlite3 --max-pull-requests 12 --max-requests 34
python3 -m nexus.import_github refresh psf/requests \
  --db local-data/nexus.sqlite3 --max-pull-requests 3 --max-requests 14
python3 -m nexus.serve --db local-data/nexus.sqlite3
```

The anonymous imports took 14 seconds and 27 requests for Nexus, and 4 seconds and 8 requests for Requests. Both correctly reported older pull requests outside the window.

## Walkthrough

"Live" is the imported data above in headless Chrome. "Pinned" is `node tests/explorer-walkthrough.mjs` over fictional data.

| Action | Result | Evidence |
| --- | --- | --- |
| Select a repository | Pass | Live. Titles, states, update times, heads, commits, changed paths and links of all 15 PRs matched GitHub, as did the title, state and link of all 14 issues. |
| Open a PR, then a commit | Pass | Live. Commit `3abe24c` listed PR #35. |
| Select a file | Pass | Live. `nexus/github.py` from PR #35 led to PR #34, marked "Also changed this file". Pinned data kept the same path in a second repository separate. |
| Follow the older PR and go back twice | Pass | Live and pinned. The file and PR returned with every label in the same place. |
| Refresh after a change | Pass | Live, see [below](#live-refresh). Pinned data also covered withdrawal, a rate limit and lost access. |
| Restricted reader | Pass | Offline tests compare hidden records with their physical removal, in process and over HTTP. |
| Keyboard with motion disabled | Pass | Live and pinned, using the list. |

All 110 Python tests passed on 3.11 and 3.14, along with 7 JavaScript tests and 11 browser checks.

### Live refresh

The page stayed open on PR #35 while [PR #46](https://github.com/glynn-scott-hofbauer/rag-knowledge-graph/pull/46), which adds this report, was opened.

1. A refresh about three seconds later found nothing. GitHub marks anonymous responses as cacheable for 60 seconds.
2. The next refresh, shortly afterwards, took 1.5 seconds and reported two updated items. PR #46 appeared once, PR #35 stayed selected and no label moved.

The page said only "Nothing new" the first time. It now adds that GitHub can take a minute to show the latest changes.

## Baseline measurements

One Apple computer, a local connection and median times. These describe the release and set no targets.

| Measure | Observed |
| --- | --- |
| Scene frame time, 1280 × 800 | 16.7 ms median and 95th percentile |
| Overview and search, 15 PRs | 4–15 ms |
| Overview, 300 synthetic PRs | 138 ms |
| Overview, 1,200 synthetic PRs | 589 ms |

Each read loads every imported record, so time grows with the database. Indexes are worth adding before imports reach thousands of pull requests.

## Known gaps

- [#10](https://github.com/glynn-scott-hofbauer/rag-knowledge-graph/issues/10) and [#11](https://github.com/glynn-scott-hofbauer/rag-knowledge-graph/issues/11) remain open. There is no evidence yet on whether a newcomer finds the path without help.
- Screen readers, touch and browsers other than Chrome are untested.
- Anonymous GitHub access allows 60 requests an hour. During development this limit paused imports several times. Saved records stayed available and were labeled.
- Imports cover a bounded window of public repositories. Private repositories are unsupported.
- Reader isolation uses fictional readers. The local server has one reader and no sign-in.
