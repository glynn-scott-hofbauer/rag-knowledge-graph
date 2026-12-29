# Explore imported repositories

**Phase 3 — Connected knowledge · 3D GitHub explorer · P3-F12**

Start with a database from the [import command](github-import.md). Import each repository you want to see into the same file, then run this from the repository root.

```sh
python3 -m nexus.serve --db local-data/nexus.sqlite3
```

Open the printed address. Use `--port` if 8765 is taken and Ctrl+C to stop.

## Find your way

1. Pick a repository. Brighter nodes changed more recently, and the time is always written beside them.
2. Open a pull request to see its files and commits.
3. Pick an issue to see which pull requests say they close it and which only mention it. **check this** marks a contradiction, such as a merged pull request whose issue is still open.
4. Pick a file to see other imported pull requests that changed it. **Source** opens the GitHub page behind each connection.
5. **Back**, the browser's Back button and the trail return to the earlier view with its camera, scroll and focus. **Home** resets the overview.

Search finds visible repositories, pull requests, issues, files and commit IDs of at least four characters. **List** offers the same records without the scene. **Pause** stops motion, which starts paused if your system asks for reduced motion. The mesh is decoration, and distance between nodes has no meaning.

## Refresh and coverage

**Refresh** re-reads every imported repository from GitHub using the limits from its last import. Anonymous access allows 60 requests an hour, and GitHub can serve a copy up to a minute old. After an interruption the saved records stay, labeled stale. `Incomplete` means the import left something out, so an empty result does not prove there is no other change. Pull requests that GitHub reports missing leave the page and trail on refresh.

## Issue links

Links come from numbers written in pull request descriptions, such as `Closes #12`. Links made elsewhere on GitHub are not read. A database from an earlier version gets them on the next **Refresh**. [ADR 0009](adr/0009-issue-references.md) has the rules.

## Limits

This is for one person on one computer. The server listens on the loopback address and refuses requests from other sites, but any program running on the computer can read it. Do not put it behind a proxy or share the port. [ADR 0008](adr/0008-local-explorer.md) records the design.

## Check it

```sh
python3 -m unittest discover
node --test tests/*.test.mjs
node tests/explorer-walkthrough.mjs
```

The last command needs Node 22 and Chrome. It drives the page over pinned fictional data by mouse, keyboard and in a narrow window. Set `CHROME` to use another Chromium path, or pass an existing directory to save screenshots.
