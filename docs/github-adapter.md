# Public GitHub adapter

**Phase 2 — Source ingestion · 3D GitHub explorer · P2-F07-W01**

[`nexus/github.py`](../nexus/github.py) reads a bounded window of one explicitly named public repository and returns normalized [source records](../nexus/contracts.py). It sends anonymous `GET` requests and stores nothing. It needs Python 3.11 or later and no packages.

```python
from nexus.github import Limits, import_repository

result = import_repository(
    "glynn-scott-hofbauer/rag-knowledge-graph",
    scope=("nexus-local", "github-public"),
    permissions=frozenset(),           # principals allowed to read; empty denies all
    expected_repository_id=None,       # pin the ID from an earlier result
    limits=Limits(max_pull_requests=3, max_requests=8),
)
```

## Requests and bounds

| Read | Endpoint | Documented page and provider limits |
| --- | --- | --- |
| Metadata | [`GET /repos/{owner}/{repo}`](https://docs.github.com/en/rest/repos/repos#get-a-repository) | One object |
| Recent PRs | [`GET …/pulls?state=all&sort=updated&direction=desc`](https://docs.github.com/en/rest/pulls/pulls#list-pull-requests) | 100 per page |
| Commit membership | [`GET …/pulls/{n}/commits`](https://docs.github.com/en/rest/pulls/pulls#list-commits-on-a-pull-request) | 100 per page, at most 250 |
| Referenced issues | [`GET …/issues?state=all&sort=updated&direction=desc`](https://docs.github.com/en/rest/issues/issues#list-repository-issues) | One page of 100, then up to five direct reads |
| Changed paths | [`GET …/pulls/{n}/files`](https://docs.github.com/en/rest/pulls/pulls#list-pull-requests-files) | 100 per page, at most 3,000 |

| `Limits` field | Default | Ceiling |
| --- | ---: | ---: |
| `max_pull_requests` | 5 | 100 |
| `per_page` | 100 | 100 |
| `max_pages` (commits and files, each, per PR) | 1 | 30 |
| `max_requests` | 20 | 1,000 |

A full import costs at least `2 + 2 × PRs` requests, plus one to six when a PR description refers to an issue or PR. GitHub documents [60 anonymous requests an hour](https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api) per originating IP. Requests run one at a time and send the API version `2026-03-10`. A `Link` header with `rel="next"` signals [another page](https://docs.github.com/en/rest/using-the-rest-api/using-pagination-in-the-rest-api). The adapter builds that URL itself. The default transport times out blocking network operations after 15 seconds and rejects bodies over 10 MB.

There are no automatic retries. On `403` or `429` rate limiting, or when the remaining quota reaches zero, the import stops and reports `reset_at` or `retry_after` when GitHub supplies them. GitHub suggests [following redirects](https://docs.github.com/en/rest/using-the-rest-api/best-practices-for-using-the-rest-api). This adapter refuses them, so a renamed repository must be selected again by its new name.

## Output

`ImportResult.records` lists the repository first and each commit before the first PR that includes it.

| Record | External ID | Revision | Content |
| --- | --- | --- | --- |
| `repository` | `R`, GitHub's numeric ID | Content hash | `repositoryId`, `name`, `fullName`, `description`, `defaultBranch` |
| `commit` | `R@sha` | `sha` | `repositoryId`, `sha`, `committedAt` |
| `pull_request` | `R#number` | Content hash | `repositoryId`, `number`, `title`, `author`, `state` (`open`, `closed`, `merged`), `createdAt`, `updatedAt`, `mergedAt`, `headRevision`, `baseRevision`, `commits`, `changes` (`path`, `changeType`, `previousPath`), `commitsUri`, `filesUri`, `references` (`number`, `relation`), `referencesComplete` |
| `issue` | `R/issues/number` | Content hash | `repositoryId`, `number`, `title`, `author`, `state`, `stateReason`, `createdAt`, `updatedAt`, `closedAt` |

Each key is `(*scope, externalId)`. Each record cites its `github.com` page. `source_time` is the repository or PR update time, or the committer date. `observed_at` is the import time. A commit author's account login is in `metadata`, because an account link can change while the commit ID stays fixed. `author` is null when GitHub links no account.

PR descriptions are read only for [explicit issue references](adr/0009-issue-references.md) and then discarded. Issue descriptions, commit messages, names, email addresses, patches, file contents, blob links and response objects are discarded. Titles, paths and repository descriptions are untrusted text.

## Failures and coverage

`GitHubError` carries only a code. It is raised, with no records, in these cases.

| Code | When |
| --- | --- |
| `unsupported_scope` | Malformed selection, repository not public, different or pinned identity, or redirect |
| `inaccessible` | `401`, `403`, `404`, `410` or `451` at any point. GitHub answers [`404` for private repositories](https://docs.github.com/en/rest/using-the-rest-api/troubleshooting-the-rest-api) |
| `rate_limited`, `unavailable`, `invalid_response`, `request_limit` | The repository metadata request itself failed |

After the repository is verified, `rate_limited`, `unavailable`, `invalid_response` and `request_limit` return a result with `failure` set. It holds only PRs whose commit and file lists both finished within the limits.

`coverage` describes `pull_requests` for the repository and `commits` and `changed_paths` for each emitted PR, and `issues` for each PR with references. `complete` is true only when every list reached its end and nothing failed.

| Reason | Meaning |
| --- | --- |
| `item_limit` | More PRs exist than the requested window |
| `page_limit` | `max_pages` ended a commit or file list |
| `provider_cap` | The list reached GitHub's 250 or 3,000 maximum |
| `inconsistent` | A row repeated, or the PR head was missing from a fully paged commit list |
| A failure code | The import stopped early |

A truncated PR is still emitted. Its `metadata` has `commitsComplete` and `changedPathsComplete`.

## Boundary for storage and integration (#26)

The adapter emits normalized records and explicit reconciliation observations. The caller owns sequence numbers, `Change` and `Batch` construction, checkpoints and publication through the store from [#24](https://github.com/glynn-scott-hofbauer/rag-knowledge-graph/issues/24).

- Wrap records as `upsert` changes in the order given.
- Never derive a deletion or revocation from a missing record. The window is partial by design.
- Do not present a result with `failure` set as a snapshot. Decide explicitly whether to keep its finished records.
- A truncated PR has a new revision. Check its completeness flags before replacing a more complete stored revision.
- On `inaccessible` or `unsupported_scope`, the adapter returns nothing. Withdrawing previously stored data is the caller's job.
- `permissions` is assigned by the caller. A public source grants no Nexus reader by itself.
- Persist coverage and `limits` separately from progress. These coverage rows are not the explorer's query `Coverage` declarations.

The requests are not an atomic snapshot. The head check can detect a moved branch, but it cannot verify the file list against a head. The [refresh command](github-import.md#refresh-and-resume) reuses complete stored detail records for matching PR summaries. Conditional requests remain open. See [reconciliation](github-import.md#reconciliation) for the bounded missing-PR confirmation check.

## Checks

```sh
python3 -m unittest discover
```

[`tests/test_github.py`](../tests/test_github.py) uses a scripted transport and a fictional repository. It needs no network.

A bounded smoke import of this repository ran on December 29, 2026 with the call shown above. It used 8 requests, returned PRs #30, #20 and #22 with all their commits and paths, and reported `pull_requests: item_limit`.
