# Phase 2 offline source adapters

Fictional inputs for **Phase 2 — Source ingestion**, feature **3D GitHub explorer**, work item **P2-F09-W01**.

These examples exercise the [version 1 contracts](../../../nexus/contracts.py) and [connector protocol](../../../nexus/connector.py) with a local document adapter plus mapped GitHub pull request, Jira and Confluence payloads. They are independent of the [Phase 1 snapshot](../../phase-1/README.md), the live explorer, public GitHub HTTP import (#23) and the checkpoint store (#24).

All names, hosts, people and records are fictional. There is no live Jira or Confluence access and no employer data.

| Path | Adapter | Normalized kinds |
| --- | --- | --- |
| [documents/](documents/) | Local UTF-8 files plus a manifest | `document` for engineering, policy and finance notes |
| [github-pr/](github-pr/) | Fictional GitHub REST-shaped bundle | `repository`, `commit`, `pull_request` |
| [jira/](jira/) | Fictional Jira issue payloads | `work_item` |
| [confluence/](confluence/) | Fictional Confluence page payloads | `document` |

Vendor JSON may contain extra source fields. Adapters copy only the normalized record fields. Core `SourceRecord` fields stay unchanged.

## Readers and isolation

Tenant `nexus-demo` is shared. Each adapter uses its own connector instance, so identical display names do not share keys.

| Principal | Visible domains |
| --- | --- |
| `reader-full` | Engineering, policy and finance |
| `reader-restricted` | Engineering and policy only |
| anyone else | Denied (default deny, including empty grants) |

Finance records omit `reader-restricted`. Missing or empty permissions authorize nobody.

## How to check

From a clean checkout, with Python 3.11 or later and no network:

```sh
python3 -m unittest tests.test_offline_adapters
```

Expect a nonzero test count and `OK`. The suite reloads each adapter, varies page size, resolves JSON Pointer citations, and checks that unknown readers cannot see finance records. `Explorer` still validates engineering snapshots only; these fixtures are not a live or prototype view.

## Limitations

- Payloads are hand-authored. They are not captured from GitHub, Jira or Confluence APIs.
- Revisions are opaque tokens taken from content hashes, Git SHAs, Jira update times or Confluence version numbers. Do not sort them.
- Confluence storage HTML is flattened to plain text. Jira descriptions in these files are already plain strings.
- URIs are logical `*.example` locators. Nothing is fetched.
- Replay is in-process through `JsonFixtureConnector`. There is no durable checkpoint, webhook or incremental HTTP sync.
- Shared titles (for example visitor policy) are not resolved as one entity. Cross-source linking is later work.
- These records stay outside the first explorer view.
