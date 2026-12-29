# ADR 0009 — Link issues from explicit pull request references

**Phase 3 — Connected knowledge · 3D GitHub explorer · P3-F11-W02**

## Context and options

A pull request often names the issue behind it. GitHub's own closing links need an authenticated GraphQL request. Matching titles or work IDs is cheap but guesses. The pull request list that the importer already reads includes each description.

## Decision and trade-offs

Read references from the description and store only the number and relation. A GitHub closing keyword gives `closes`. Any other explicit reference gives `mentions`. Ignore code, comments, link labels for other sites and other repositories. Titles, comments, commit messages and links added in GitHub's sidebar are not read, so some real links are missed.

A reference becomes a connection only when GitHub confirms that the number is an issue in the same repository. One request lists the 100 most recently updated issues, and up to five numbers beyond that are read directly. No request is made when nothing is referenced. Only referenced issues are stored, with title, state, author and dates. The issue description is discarded.

The explorer sets the statement beside the issue's state.

| Status | Meaning |
| --- | --- |
| `consistent` | The pull request merged and the issue is closed as completed |
| `pending` | The pull request is still open |
| `conflicting` | The issue is open, was closed for another reason or closed before the merge, or the pull request never merged |
| `mentioned` | A mention only. It says nothing about completion |

None of these claims that the pull request caused the closure. Nexus creates no inferred links. If a later phase adds them, they need their own predicate.

## Security

Both records must be visible to the reader. An unresolved number gives no connection. Incomplete coverage says that something was not read, without giving the number. Descriptions are untrusted, and hostile input is tested for run time. A missing or transferred issue withdraws that issue. Lost access to the repository still withdraws everything.

## Validation

[`tests/references.json`](../../tests/references.json) holds the hand-labeled descriptions. [`tests/test_references.py`](../../tests/test_references.py) runs them and covers contradictions, absent numbers, limits, withdrawal, hidden issues and upgrades from an older database.
