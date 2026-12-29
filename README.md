<img src="assets/icon.svg" width="64" height="64" alt="">

# Nexus · RAG Knowledge Graph

Nexus aims to connect code, pull requests, work items, and documentation so people can trace an answer back to the source revision that supports it.

**Project stage** — Foundation. The [project constitution](PROJECT_CONSTITUTION.md) defines the mission, engineering principles, and acceptance criteria. There is no application to run yet.

## First question to answer

> Which services could be affected by a change to the `units` library at version 2.1.0?

In this fictional example, each arrow means “depends on.” The versions are resolved versions.

```text
checkout  →  pricing@1.4.0  →  units@2.1.0
shipping  →  units@2.1.0
reports   →  units@1.9.0
```

With access to all four dependency records, the expected answer is **shipping** directly and **checkout** through **pricing**. The evidence for **reports** points to a different version. These paths show potential exposure. A breaking change would require separate evidence.

If the reader lacks access to the `pricing → units` record, only **shipping** should appear. The answer must omit the hidden path from counts and citations as well.

## Where to start

The next deliverable is **System Design v0.1**, described in [Article X](PROJECT_CONSTITUTION.md#article-x--non-goals-and-governance).

1. Define the source record, claim, evidence, and permission contracts for the example above.
2. Choose one package ecosystem and record the decision in an architecture decision record.
3. Build a small offline fixture with source revisions and test both access scenarios. Verify that replaying, updating, and deleting records produces the expected paths.

## Working in public

Use fictional fixtures or public data with appropriate licensing. Keep credentials, private source material, internal URLs, and derived indexes out of this repository. See [Article VII](PROJECT_CONSTITUTION.md#article-vii--portability-and-enterprise-boundaries).
