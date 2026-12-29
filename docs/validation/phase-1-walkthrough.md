# Phase 1 explorer walkthrough

**Phase 1 — Foundation · 3D GitHub explorer · P1-F05-W01**

**Status** — Ready to run. **No participant observations yet.** An agent has rehearsed the script. That rehearsal does not count as the developer walkthrough.

This page contains the answers. Give the participant only the [participant sheet](phase-1-participant-task.md).

## Run a session

1. **Find a participant.** Ask a developer who has not seen the checkout example, this page or the project README, which spells out the route. Project contributors do not qualify.
2. **Prepare the page.** Open [the offline explorer](../explorer-concept.html) from a checkout of `main` in desktop Chrome or Edge, with a window about 1280 × 800. The file works offline and needs no server. Compare its checksum with the [baseline](#tested-baseline) and record any difference.
3. **Share the task.** Paste the participant sheet into a message or read the task aloud. Do not mention a PR number, a file name or a control.
4. **Watch round 1, then round 2.** Reload between rounds to clear the trail and camera. If a second participant is available, reverse the order. Do not compare times between rounds, because the second benefits from familiarity.
5. **Fill in the results.** Copy the notes into [Participant results](#participant-results) without identifying details. A self-guided response is acceptable. Mark it as reported, not observed.

If the participant gets stuck, wait about 30 seconds, then use the first prompt that helps. Record which one you needed.

| Hint | Say |
| --- | --- |
| H1 | “What did you expect to happen?” |
| H2 | “What else on this screen might help?” |
| H3 | Name the control. Mark that step as not completed unaided |

The repository screen already names both PRs and their shared file, so a participant may answer without opening either PR. Accept the answer and record **answered from repository screen**. Then say, “Open that earlier change and show me, then come back.” Mark the steps after this as prompted.

## Participant results

Use **Unaided**, **Hint H1–H3**, **Prompted** or **Not completed**, then describe what happened. Copy this section for each participant and label them P1, P2 and so on.

**P1** — Pending. Unfamiliar with the example: pending. Commit and file checksum: pending. Browser, window and input: pending. Observed or self-reported: pending.

| Observation | Graph | List |
| --- | --- | --- |
| Found a recent checkout change and described it | Pending | Pending |
| Found earlier work on the same file | Pending | Pending |
| Route taken, including any answer from the repository screen | Pending | Pending |
| Explained the connection using evidence on screen | Pending | Pending |
| Claimed one change caused the other | Pending | Pending |
| Returned to the start, and by Back, Home or breadcrumb | Pending | Pending |
| Original view restored, including camera if moved | Pending | Pending |
| First hesitation or mistaken destination | Pending | Pending |
| Hints needed | Pending | Pending |

- **Participant’s words** — Pending
- **What we infer** — Pending. Keep this separate from what was seen or said.
- **Follow-ups, most important first** — Pending. Include steps to reproduce each one.

The walkthrough is complete when at least one unfamiliar developer has tried both modes and this section contains their results, including any failures. It verifies navigation in a fictional prototype. Query tests cover what different readers may see.

## Expected route

For the facilitator only. Other routes are valid if the evidence supports the answer.

`checkout` → `#184 Fix cart rounding` → `src/cart.ts` → `#171 Handle empty carts` → Back to the overview

Both PRs list `src/cart.ts` as changed. That supports overlap only. The prototype does not say that one change caused the other.

## Tested baseline

| Item | Value |
| --- | --- |
| `main` commit | `91d1fc29a7c082a9430e28355eb96d5a3c228700` |
| Prototype last changed in | `42b2d47` |
| SHA-256 of `docs/explorer-concept.html` | `eac2f7fec6d225bb5e2f837b36f511192e17b5b6604b82a2e32a8919f7e715cf` |

On macOS, run `shasum -a 256 docs/explorer-concept.html` from the repository root. On Linux, use `sha256sum`.

## Agent rehearsal

**Not participant evidence.** On December 29, 2026, an AI agent that knew the route ran the baseline file in Chromium 152 on macOS at 1280 × 800, served from loopback. This checks that the script can be completed. It says nothing about whether a newcomer would find the route.

| Check | Graph, pointer | List, keyboard |
| --- | --- | --- |
| Completed the expected route | Yes, using scene labels | Yes, one Tab and one Enter per step from checkout onward |
| Shared-file evidence shown | Yes, with PR revisions and changed-path records | Yes, the same records |
| Back twice from #171 | `src/cart.ts`, then #184 | `src/cart.ts`, then #184, with visible focus on the control used |
| Returned to the overview | Back restored the moved camera. Home reset it | The breadcrumb returned focus to checkout |

A separate check used **3D graph** and **List** partway through a route. The trail and selection stayed in place. Motion was paused with the keyboard during the list route.

### Behavior to watch for

These are observed behaviors. Their effect on people is a hypothesis for the walkthrough to test.

1. **The repository screen can answer the whole task.** Open checkout. Both PRs and “changed by both PRs” are already visible. A correct answer may not exercise the file step in the Phase 1 exit test.
2. **Back and Home differ.** Zoom or orbit the overview, open checkout and return. Back and the breadcrumb restore the camera. Home resets it and clears the trail. A participant may consider either one the original view.
3. **Retracing by keyboard takes more presses.** From #171 in the list, reaching Back took eight Shift+Tab presses. The next Back took seven, because focus returns to the record list. The page defines no Back shortcut.
4. **Browser Back is not connected to the trail.** The page adds no browser history entries. Someone who presses the browser’s Back button may leave the prototype. Reload and record it if this happens.

### Limits

The agent did not test opening the file directly from disk, Safari, Firefox, touch, narrow windows, a screen reader or the system reduced-motion setting. Safari skips buttons when Tab is pressed under its default settings, so use Chrome or Edge for the keyboard round. The automated browser needed one click on empty header text before it accepted keys. That click selected nothing, and no pointer input followed on the keyboard route.
