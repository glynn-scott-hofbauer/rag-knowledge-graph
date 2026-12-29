# Nexus MVP · 3D GitHub explorer

**Release at the end of [Phase 3](roadmap.md).** Help a developer answer “What changed here, and what should I look at next?” without needing a search term. The [interactive concept](explorer-concept.html) is a local sketch with fictional data. The release must work from indexed GitHub records.

## What the user experiences

1. **See the landscape.** Each repository anchors a small constellation of activity. Light up recent changes against a quiet background. Keep labels readable and positions stable. Let users orbit, zoom, search by name or select from a list.
2. **Pick a repository.** Focus the camera and open an activity panel. Show recent PR titles, state, event time, author and the last successful refresh. Keep nearby repositories in view.
3. **Open a PR.** Reveal its commits and changed files. Show what each connection means and offer a link to GitHub. Preserve the repository in the breadcrumb trail.
4. **Follow a file.** Show other indexed PRs that changed the same path in this repository. Open one to continue exploring, or select a commit to inspect its revision and associated PRs.
5. **Retrace the path.** Back restores the previous selection, camera and panel. Home returns to the overview. Never force the user to restart after a dead end.

## What makes the graph feel alive

- Give recent verified changes a brief pulse. Fade to a steady glow as activity ages. On refresh, animate newly observed events once. Respect reduced motion and offer a pause control.
- Use a readable timestamp and status alongside intensity. Show when data was last refreshed. An idle repository can still be important.
- Start at repository scale. Expand only the selected neighborhood. Draw semantic links only for supported relationships. Proximity alone carries no claim.
- Rank PRs by the most recent observed update, with a stable ID as a tie-breaker. Show a reason for related results, such as “also changed src/cart.ts”. Do not rank contributors.
- Keep the same actions available through keyboard-accessible lists. The 3D scene is one way to explore the data.

## Delivery sequence

### Phase 1 · Prove the interaction

- [ ] Define a small fictional graph and expected results for two readers. Include identical paths in separate repositories, overlapping PRs, a quiet repository and missing evidence.
- [ ] Test the [concept](explorer-concept.html) with a developer. Can they find a recent change and an earlier related PR, explain the connection and return home?
- [ ] Finalize the [design](system-design-v0.1.md), record the initial technical decisions and prove the visibility rules with executable query tests.

### Phase 2 · Bring in GitHub

- [ ] Select at least two public repositories, including one with overlapping PRs. Document the import window and what is excluded. Begin with metadata and links. Keep raw source code and diffs outside the MVP.
- [ ] Import PRs, commits and changed paths with revision evidence. Check samples against source pages and expose incomplete or stale imports.
- [ ] Test interrupted imports, retries, repeated events, updates and revoked access. Make refresh available on demand before adding scheduled sync.

### Phase 3 · Ship the explorer

- [x] Serve the overview, activity panel and neighborhood queries from the indexed graph. Remove the prototype dataset from the real-data path.
- [x] Implement the exploration trail, search, bounded expansion, accessible list, reduced motion and distinct loading, empty, incomplete and failure states.
- [x] Run the release walkthrough from a clean setup. Record navigation failures, source mismatches, refresh latency and interaction performance before setting targets.

## Release walkthrough

The [Phase 3 release report](validation/phase-3-mvp.md) records the results.

Use a public repository with two verified PRs touching one path. Keep a pinned test snapshot for reproducibility, and repeat the flow on a fresh import.

| Action | Pass condition |
| --- | --- |
| Select a repository | Recent items and their states agree with GitHub within the displayed scope and refresh time |
| Open a PR, then a commit | The revision and source link match that PR |
| Return to the PR and select a file | Another PR touching that path appears with an explanation. An identical path in a different repository stays separate |
| Follow the older PR and go back twice | The same file and then the original PR return with the prior camera and panel state |
| Refresh after a change | New activity appears once, unchanged nodes stay stable and the selected item remains in focus if still visible |
| Run the access tests on a restricted fixture | Hidden records never affect payloads, positions, counts, brightness, suggestions, history or citations |
| Repeat via keyboard with motion disabled | The same evidence and navigation remain available |

Do not require a chat assistant, dependency parser, live enterprise connector or hosted deployment to pass this walkthrough. Review what users explored before planning [Phase 4](roadmap.md#phase-4--dependency-impact-analysis).
