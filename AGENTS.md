# Working on Nexus

Read the [constitution](PROJECT_CONSTITUTION.md) and [roadmap](docs/roadmap.md) before changing the project. Keep the public repository free of private data, credentials and internal references. Use fictional fixtures or appropriately licensed public data.

## Connect each change to the roadmap

1. Identify the primary **phase** by number and name, the **high-level feature**, and the specific change. Use the phase whose deliverable this advances. Reuse the feature name across phases so related work is easy to find.
2. State the phase and feature in the work plan or first progress update. Identify the part of the phase exit test this change can verify. For shared work, note other affected phases in the PR.
3. Work on a branch based on `main` for a new change. Continue on the existing branch for PR revisions. Use `phase-<number>/<feature>/<change>` for new branches.
4. Run relevant checks and inspect the diff. Keep proposals, prototypes and verified behavior clearly distinguished.

For example, a fictional navigation prototype belongs to **Phase 1 — Foundation** and the **3D GitHub explorer** feature. Connecting that same explorer to indexed data belongs to Phase 3.

## Submit for review

- Use a pull request targeting `main`. Never push agent work directly to `main` or merge without explicit authorization.
- When authorized to publish, create or update the branch's PR using the [template](.github/pull_request_template.md). Use the title form `[Phase N] Feature — Specific change`. Link to the phase heading in a copy of the roadmap that includes it. Describe the evidence, limitations and how to review the change.
- Once GitHub assigns the PR, verify the base is `main`. Add one row to the [roadmap work index](docs/roadmap.md#work-index) on the same branch. Include the linked phase, feature name, change and actual PR URL. Update the existing row for revisions. Use GitHub for review and merge status.
- In the handoff, include the phase, feature, PR link, checks and any remaining gaps. For local-only work, report that there is no PR yet. Never guess a PR number.
