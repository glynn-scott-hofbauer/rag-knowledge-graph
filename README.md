<img src="assets/icon.svg" width="64" height="64" alt="">

# Nexus · RAG Knowledge Graph

Nexus turns GitHub activity into an explorable 3D knowledge graph. Start with a repository, see what changed recently, open a pull request and follow a file into related work. Every connection should lead back to its evidence.

**Project stage** — Planning Phase 1. The [interactive concept](docs/explorer-concept.html) uses fictional data. Download the HTML file and open it locally to try the navigation.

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

## Phase 4 example

> Which services could be affected by a change to the `units` library at version 2.1.0?

In this fictional example, each arrow means “depends on.” The versions are resolved versions.

```text
checkout  →  pricing@1.4.0  →  units@2.1.0
shipping  →  units@2.1.0
reports   →  units@1.9.0
```

With access to all four dependency records, the expected answer is **shipping** directly and **checkout** through **pricing**. The evidence for **reports** points to a different version. These paths show potential exposure. A breaking change would require separate evidence.

If the reader lacks access to the `pricing → units` record, only **shipping** should appear. The answer must omit the hidden path from counts and citations as well.

## Contributing

The [roadmap work index](docs/roadmap.md#work-index) links each change to its phase, feature and pull request into `main`. See the [coding agent instructions](AGENTS.md) for the review workflow.

## Working in public

Use fictional fixtures or public data with appropriate licensing. Keep credentials, private source material, internal URLs, and derived indexes out of this repository. See [Article VII](PROJECT_CONSTITUTION.md#article-vii--portability-and-enterprise-boundaries).
