"""Reconciliation uses source observations rather than the local PR window."""

import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit

from nexus.github import Limits, import_repository
from nexus.import_github import run_import
from nexus.source_store import SourceStore
from tests.test_github import REPO, SCOPE, SHA_A, SHA_B, Script, changed, commit, pull, status


class ReconcileTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "source.sqlite3"
        self.now = datetime(2026, 12, 29, tzinfo=timezone.utc)

    def sync(self, script, *, count=5, refresh=False):
        clock = lambda: self.now

        def fetch(*args, **kwargs):
            return import_repository(*args, **kwargs, transport=script, clock=clock)

        return run_import(SourceStore(self.path), "lumen/checkout", SCOPE,
                          Limits(max_pull_requests=count, max_pages=5), fetch=fetch,
                          refresh=refresh, clock=clock)

    def records(self):
        return {r.key[-1]: r for r in SourceStore(self.path).snapshot(SCOPE).records}

    def test_bounded_window_does_not_probe_or_delete_omissions(self):
        self.sync(Script())
        short = Script()
        short.routes[REPO + "/pulls"] = [[pull(2)], [pull(1)]]
        short.routes[REPO + "/pulls/2/commits"] = [[commit(SHA_B)]]
        short.routes[REPO + "/pulls/2/files"] = [[changed("b.py")]]
        result = self.sync(short, count=1)
        self.assertFalse(result["last_committed_import"]["coverage_complete"])
        self.assertIn("77#1", self.records())
        self.assertNotIn(REPO + "/pulls/1", [urlsplit(url).path for url, _ in short.calls])

    def test_complete_listing_requires_confirmation_and_preserves_shared_commit(self):
        initial = Script()
        initial.routes[REPO + "/pulls"] = [[pull(1), pull(2)]]
        initial.routes[REPO + "/pulls/2/commits"] = [[commit(SHA_B)]]
        initial.routes[REPO + "/pulls/2/files"] = [[changed("b.py")]]
        self.sync(initial)
        second = initial
        second.routes[REPO + "/pulls"] = [[pull(2)]]
        second.routes[REPO + "/pulls/1"] = pull(1)
        found = self.sync(second, refresh=True)
        self.assertFalse(found["last_committed_import"]["coverage_complete"])
        self.assertIn("77#1", self.records())
        second.routes[REPO + "/pulls/1"] = status(404)
        withdrawn = self.sync(second, refresh=True)
        self.assertEqual(withdrawn["last_committed_import"]["withdrawn"], 2)
        self.assertEqual(set(self.records()), {"77", "77#2", "77@" + SHA_B})

    def test_replacement_withdraws_superseded_paths_and_unreferenced_commits(self):
        self.sync(Script())
        newer = Script()
        newer.routes[REPO + "/pulls/1/commits"] = [[commit(SHA_B)]]
        newer.routes[REPO + "/pulls/1/files"] = [[changed("new.py")]]
        result = self.sync(newer)
        self.assertEqual(result["last_committed_import"]["withdrawn"], 1)
        records = self.records()
        self.assertNotIn("77@" + SHA_A, records)
        self.assertEqual([entry["path"] for entry in records["77#1"].content["changes"]], ["new.py"])

    def test_scope_withdrawal_survives_partial_recovery_and_keeps_identity_pin(self):
        self.sync(Script())
        denied = Script()
        denied.routes[REPO] = status(404)
        self.assertEqual(self.sync(denied, refresh=True)["status"], "unavailable")
        snapshot = SourceStore(self.path).snapshot(SCOPE)
        self.assertEqual(snapshot.records, ())
        self.assertEqual(snapshot.report["repository_id"], "77")

        partial = Script()
        partial.routes[REPO + "/pulls/1/files"] = status(503)
        result = self.sync(partial, refresh=True)
        self.assertEqual(result["last_committed_import"]["scope_status"], "unavailable")
        self.assertEqual(self.records(), {})

        self.now += timedelta(seconds=5)
        changed_identity = Script()
        changed_identity.routes[REPO]["id"] = 78
        self.assertEqual(self.sync(changed_identity)["status"], "unavailable")
        self.assertEqual(self.records(), {})

    def test_failed_refresh_cannot_restore_withdrawn_pr(self):
        self.sync(Script())
        gone = Script()
        gone.routes[REPO + "/pulls"] = [[]]
        gone.routes[REPO + "/pulls/1"] = status(404)
        self.sync(gone)
        self.assertEqual(set(self.records()), {"77"})
        partial = Script()
        partial.routes[REPO + "/pulls"] = [[pull(1), pull(2)]]
        partial.routes[REPO + "/pulls/2/commits"] = status(503)
        paused = self.sync(partial, refresh=True)
        self.assertEqual(paused["status"], "paused")
        self.assertEqual(set(self.records()), {"77"})
        self.now += timedelta(seconds=5)
        confirmed = self.sync(Script(), refresh=True)
        self.assertEqual(confirmed["status"], "committed")
        self.assertIn("77#1", self.records())
