<img src="assets/icon.svg" width="64" height="64" alt="">

# Nexus · RAG Knowledge Graph

Nexus turns GitHub activity into an explorable 3D knowledge graph. Start with a repository, see what changed recently, open a pull request and follow a file into related work. Every connection should lead back to its evidence.

## Explore imported repositories in 3D

Import a public repository, then open the explorer. It needs Python 3.11 or later and no packages or token.

```sh
mkdir -p local-data
python3 -m nexus.import_github refresh glynn-scott-hofbauer/rag-knowledge-graph --db local-data/nexus.sqlite3
python3 -m nexus.serve --db local-data/nexus.sqlite3
```

Open the address it prints. See the [explorer guide](docs/explorer.md) for navigation, refresh and limits.

## Explore this repository without importing

Download the [live explorer](docs/nexus-live.html) and open the HTML file in a browser with internet access. No installation, token or server is required. It reads public GitHub activity for this repository only.

1. Open a recent pull request. Select a work ID match to see the corresponding issue.
2. Pick a shared file such as `docs/roadmap.md`. Follow a different PR that changed it, then go Back twice.
3. Use **Copy trail** to capture the path and source link. Paste it with a note about what you expected to see. Nothing is submitted automatically.

The page checks GitHub every 90 seconds while visible. Use **Refresh** to check sooner. It shows the latest 100 issues and PRs combined, with up to 100 paths and 100 commits per PR for the six most recently updated PRs. Partial results, stale data and rate limits are labeled. This is a public usability experiment. The [offline prototype](docs/explorer-concept.html) remains available for reproducible navigation trials.

## Project roadmap

The [seven-phase roadmap](docs/roadmap.md) starts with the foundations, GitHub ingestion and the 3D explorer. The [MVP plan](docs/mvp-plan.md) defines the first release at the end of Phase 3. Dependency analysis, cited answers and enterprise deployment follow.

The [project constitution](PROJECT_CONSTITUTION.md) defines the mission and engineering principles. The [system design draft](docs/system-design-v0.1.md) describes the proposed architecture.

## First exploration

> What just changed in checkout, and where else has that file come up?

```text
checkout → PR #184 → src/cart.ts → PR #171
                   ↘ commit b7ac091
```

The two fictional PRs touch the same file. Nexus should show the supporting revisions and let the reader investigate why, without guessing that one change caused the other.

## Dependency example

> Which services could be affected by a change to the `units` library at version 2.1.0?

In this fictional example, each arrow means “depends on.” The versions are resolved versions.

```text
checkout  →  pricing@1.4.0  →  units@2.1.0
shipping  →  units@2.1.0
reports   →  units@1.9.0
```

With access to all four dependency records, the expected answer is **shipping** directly and **checkout** through **pricing**. The evidence for **reports** points to a different version. These paths show potential exposure. A breaking change would require separate evidence.

If the reader lacks access to the `pricing → units` record, only **shipping** should appear. The answer must omit the hidden path from counts and citations as well.

## Import public GitHub records locally

Use the [GitHub import CLI](docs/github-import.md) to save a bounded window of repository activity and inspect its source links, checkpoints and coverage.

## Run the offline contract tests

Start in the root of a clean checkout with Python 3.11 or later. The tests use only the standard library and need no installation, credentials, network access or services.

```sh
python3 -m unittest discover
```

Expect a nonzero test count and `OK`. To isolate the interpreter on macOS or Linux, run `python3 -m venv --without-pip .venv` and `source .venv/bin/activate` before running the same command.

The [version 1 contracts](nexus/contracts.py) and [connector protocol](nexus/connector.py) follow the [offline design](docs/system-design-v0.1.md#generic-contracts). The [tests](tests/) use small examples from the [fictional history](fixtures/phase-1/history.md), a museum policy and scripted connector pages. They verify source grants and evidence references. Loading the complete fixture and comparing query results for different readers are separate steps.

[Offline source adapters](fixtures/phase-2/offline-sources/README.md) replay local documents and fictional GitHub PR, Jira and Confluence examples through those same records. They are not loaded by the explorer.

## Contributing

The [roadmap work index](docs/roadmap.md#work-index) links each change to its phase, feature and pull request into `main`. See the [coding agent instructions](AGENTS.md) for the review workflow.

## Working in public

Use fictional fixtures or public data with appropriate licensing. Keep credentials, private source material, internal URLs, and derived indexes out of this repository. See [Article VII](PROJECT_CONSTITUTION.md#article-vii--portability-and-enterprise-boundaries).
