"""Query imported records through the real importer and SQLite store."""

import shutil
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from nexus.connector import Batch, Change
from nexus.contracts import Reader
from nexus.explorer import QueryError
from nexus.github import Limits, import_repository
from nexus.import_github import LOCAL_READER, repository_scope, run_import
from nexus.indexed_explorer import IndexedExplorer
from nexus.source_store import SourceStore
from tests.test_github import SHA_A, SHA_B, Script, changed, commit, pull, repo, status

ROUTE = "/repos/lumen/checkout"
CHECKOUT = repository_scope("lumen/checkout")
LEDGER = repository_scope("lumen/ledger")
SHARED = "src/rounding.py"
GRANT = frozenset({LOCAL_READER.principal})
STRANGER = Reader(LOCAL_READER.tenant, "no-grants")


def entity(scope, kind, *parts):
    return (*scope, kind, ("77" if scope == CHECKOUT else "88", *parts))


def script(name="checkout", repository_id=77):
    """Two PRs sharing one path. Both repositories reuse the same numbers and path."""
    base = {"sha": "c" * 40, "repo": {"id": repository_id}}
    route = f"/repos/lumen/{name}"
    result = Script()
    result.routes = {
        route: repo(id=repository_id, name=name, full_name=f"lumen/{name}"),
        route + "/pulls": [[pull(2, title="Newer", base=base, updated_at="2026-12-05T10:00:00Z"),
                            pull(1, title="Older", base=base, head={"sha": SHA_A})]],
        route + "/pulls/2/commits": [[commit(SHA_B)]],
        route + "/pulls/2/files": [[changed(SHARED), changed("README.md")]],
        route + "/pulls/1/commits": [[commit(SHA_A)]],
        route + "/pulls/1/files": [[changed(SHARED)]],
    }
    return result


class IndexedExplorerTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "nexus.sqlite3"
        self.now = datetime(2026, 12, 29, tzinfo=timezone.utc)
        self.sync(script())
        self.sync(script("ledger", 88), "lumen/ledger")
        self.explorer = self.open(self.path)

    def open(self, path):
        return IndexedExplorer(SourceStore(path), [CHECKOUT, LEDGER], frozenset({LOCAL_READER, STRANGER}))

    def sync(self, transport, name="lumen/checkout", *, permissions=GRANT, limit=5):
        def fetch(*args, **kwargs):
            return import_repository(*args, **kwargs, transport=transport, clock=lambda: self.now)

        return run_import(SourceStore(self.path), name, repository_scope(name),
                          Limits(max_pull_requests=limit), fetch=fetch, refresh=True,
                          clock=lambda: self.now, permissions=permissions)

    def apply(self, path, *changes):
        store = SourceStore(path)
        snapshot = store.snapshot(CHECKOUT)
        after = snapshot.progress.checkpoint
        batch = tuple(Change(after + i, key, op, **extra) for i, (key, op, extra) in enumerate(changes, 1))
        store.apply(CHECKOUT, after, len(batch), Batch(batch, after + len(batch), True), report=snapshot.report)

    def assert_error(self, code, query, *args, **kwargs):
        with self.assertRaises(QueryError) as caught:
            query(*args, **kwargs)
        self.assertEqual(caught.exception.args, (code,))

    def test_walk_from_overview_to_an_earlier_pr_on_the_same_path(self):
        overview = self.explorer.overview(LOCAL_READER)
        self.assertEqual([(r["name"], r["pr_count"]) for r in overview.items],
                         [("lumen/checkout", 2), ("lumen/ledger", 2)])
        self.assertEqual((overview.coverage, overview.refreshed_at), ("complete", "2026-12-29T00:00:00Z"))
        repository = overview.items[0]["id"]
        activity = self.explorer.activity(LOCAL_READER, repository)
        self.assertEqual([(r["number"], r["state"]) for r in activity.items], [(2, "merged"), (1, "merged")])

        newer, older = (row["id"] for row in activity.items)
        neighbors = self.explorer.neighbors(LOCAL_READER, newer)
        self.assertEqual([r["predicate"] for r in neighbors.items], ["contains", "includes", "changed", "changed"])
        # A repeated number, path and commit ID in the other repository never joins this one.
        path = entity(CHECKOUT, "path", SHARED)
        self.assertEqual([r["id"] for r in self.explorer.neighbors(LOCAL_READER, path).items], [older, newer])
        self.assertEqual([r["id"] for r in self.explorer.neighbors(
            LOCAL_READER, entity(CHECKOUT, "commit", SHA_B)).items], [newer])
        history = self.explorer.history(LOCAL_READER, newer, SHARED)
        self.assertEqual([r["id"] for r in history.items], [older])
        self.assertEqual([c.uri for c in history.items[0]["citations"]],
                         [f"https://github.com/lumen/checkout/pull/{n}/files" for n in (2, 1)])

    def test_continuation_is_bound_to_the_visible_snapshot(self):
        repository = entity(CHECKOUT, "repository")
        first = self.explorer.activity(LOCAL_READER, repository, limit=1)
        rest = self.explorer.activity(LOCAL_READER, repository, limit=1, after=first.next)
        self.assertEqual([r["number"] for r in first.items + rest.items], [2, 1])
        self.assertIsNone(rest.next)
        self.assert_error("invalid_request", self.explorer.activity, LOCAL_READER,
                          entity(LEDGER, "repository"), after=first.next)
        update = script()
        update.routes[ROUTE + "/pulls"][0][0]["title"] = "Renamed"
        self.sync(update)
        self.assert_error("invalid_request", self.explorer.activity, LOCAL_READER, repository, after=first.next)

    def test_default_deny(self):
        self.assertEqual(self.explorer.overview(STRANGER).items, ())
        self.assertIsNone(self.explorer.overview(STRANGER).as_of)
        self.assert_error("not_found", self.explorer.activity, STRANGER, entity(CHECKOUT, "repository"))
        for reader in (None, Reader(LOCAL_READER.tenant, "unknown"), Reader("other", LOCAL_READER.principal)):
            self.assert_error("denied", self.explorer.overview, reader)

    def test_hidden_pr_matches_physical_removal(self):
        # The hidden PR is newest and truncated, so a leak would show in several fields.
        truncated = script()
        truncated.routes[ROUTE + "/pulls"][0][0]["updated_at"] = "2026-12-20T10:00:00Z"
        truncated.routes[ROUTE + "/pulls/2/files"] = [[changed(SHARED)], [changed("README.md")]]
        self.path.unlink()
        self.sync(truncated)
        self.sync(script("ledger", 88), "lumen/ledger")
        hidden, orphan = (*CHECKOUT, "77#2"), (*CHECKOUT, f"77@{SHA_B}")
        reduced = self.path.with_name("reduced.sqlite3")
        shutil.copy(self.path, reduced)
        path = entity(CHECKOUT, "path", SHARED)
        self.assertEqual(self.explorer.neighbors(LOCAL_READER, path).coverage, "incomplete")
        deny = {"allow": frozenset()}
        self.apply(self.path, (hidden, "permissions", deny), (orphan, "permissions", deny))
        self.apply(reduced, (hidden, "delete", {}), (orphan, "delete", {}))

        older = entity(CHECKOUT, "pull_request", 1)
        reference = self.open(reduced)
        self.assertEqual(reference.neighbors(LOCAL_READER, path).coverage, "complete")
        for name, args in [("overview", ()), ("activity", (entity(CHECKOUT, "repository"),)),
                           ("neighbors", (entity(CHECKOUT, "repository"),)), ("neighbors", (older,)),
                           ("neighbors", (path,)), ("history", (older, SHARED))]:
            for limit in (1, 50):
                with self.subTest(query=name, args=args, limit=limit):
                    self.assertEqual(getattr(self.explorer, name)(LOCAL_READER, *args, limit=limit),
                                     getattr(reference, name)(LOCAL_READER, *args, limit=limit))
        for selection in (entity(CHECKOUT, "pull_request", 2), entity(CHECKOUT, "commit", SHA_B),
                          entity(CHECKOUT, "path", "README.md"), entity(CHECKOUT, "pull_request", 999)):
            self.assert_error("not_found", self.explorer.neighbors, LOCAL_READER, selection)

    def test_import_grants_and_revokes_records_outside_the_window(self):
        window = script()
        window.routes[ROUTE + "/pulls"][0].pop()  # PR 1 is no longer listed
        window.routes[ROUTE + "/pulls"].append([pull(1)])  # more pages remain, so it is not withdrawn
        before = SourceStore(self.path).snapshot(CHECKOUT)
        revoked = self.sync(window, permissions=frozenset(), limit=1)
        self.assertEqual((revoked["status"], revoked["upserts"], revoked["counts"]["pull_request"]),
                         ("committed", 3, 2))
        self.assertEqual([r["name"] for r in self.explorer.overview(LOCAL_READER).items], ["lumen/ledger"])
        granted = self.sync(window, limit=1)
        self.assertEqual(granted["counts"]["pull_request"], 2)
        activity = self.explorer.activity(LOCAL_READER, entity(CHECKOUT, "repository"))
        self.assertEqual([r["number"] for r in activity.items], [2, 1])
        self.assertEqual(activity.coverage, "incomplete")
        self.assertEqual({(r.key, r.revision, r.permissions) for r in before.records},
                         {(r.key, r.revision, r.permissions) for r in
                          SourceStore(self.path).snapshot(CHECKOUT).records})

    def test_truncated_paths_make_shared_path_results_incomplete(self):
        update = script()
        update.routes[ROUTE + "/pulls"][0][0]["title"] = "Now larger"
        update.routes[ROUTE + "/pulls/2/files"] = [[changed(SHARED)], [changed("README.md")]]
        self.sync(update)
        older, path = entity(CHECKOUT, "pull_request", 1), entity(CHECKOUT, "path", SHARED)
        self.assertEqual(self.explorer.history(LOCAL_READER, older, SHARED).coverage, "incomplete")
        self.assertEqual(self.explorer.neighbors(LOCAL_READER, path).coverage, "incomplete")
        self.assertEqual(self.explorer.neighbors(LOCAL_READER, older).coverage, "complete")
        self.assertEqual(self.explorer.neighbors(LOCAL_READER, entity(LEDGER, "path", SHARED)).coverage, "complete")

    def test_failed_refresh_keeps_results_without_claiming_a_new_observation(self):
        repository = entity(CHECKOUT, "repository")
        before = self.explorer.activity(LOCAL_READER, repository)
        self.now += timedelta(hours=1)
        for route in (ROUTE, ROUTE + "/pulls"):
            failing = script()
            failing.routes[route] = status(503) if route == ROUTE else [status(503)]
            self.assertEqual(self.sync(failing)["status"], "paused")
            after = self.explorer.activity(LOCAL_READER, repository)
            self.assertEqual((after.items, after.coverage, after.refreshed_at),
                             (before.items, "incomplete", "2026-12-29T00:00:00Z"))
            self.now += timedelta(hours=1)

    def test_withdrawal_and_lost_access_apply_to_the_next_call(self):
        newer = entity(CHECKOUT, "pull_request", 2)
        update = script()
        update.routes[ROUTE + "/pulls"][0].pop()
        update.routes[ROUTE + "/pulls/1"] = status(404)
        self.sync(update)
        self.assertEqual(self.explorer.history(LOCAL_READER, newer, SHARED).items, ())
        self.assert_error("not_found", self.explorer.neighbors, LOCAL_READER, entity(CHECKOUT, "pull_request", 1))
        denied = script()
        denied.routes[ROUTE] = status(404)
        self.sync(denied)
        self.assertEqual([r["name"] for r in self.explorer.overview(LOCAL_READER).items], ["lumen/ledger"])
        self.assert_error("not_found", self.explorer.neighbors, LOCAL_READER, newer)

    def test_inconsistent_snapshot_is_unavailable(self):
        self.apply(self.path, ((*CHECKOUT, f"77@{SHA_B}"), "delete", {}))
        self.assert_error("unavailable", self.explorer.overview, LOCAL_READER)


if __name__ == "__main__":
    unittest.main()
