"""Deterministic half of the Phase 2 exit test."""

import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from nexus.connector import Batch, Change
from nexus.github import Limits, import_repository
from nexus.import_github import run_import
from nexus.source_store import SourceStore
from tests.test_github import REPO, SCOPE, SHA_A, SHA_B, Script, changed, commit, pull, status


class PhaseTwoExitTest(unittest.TestCase):
    def test_resume_replay_reconcile_and_compare_with_clean_snapshot(self):
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "resumed.sqlite3"
            clean_database = Path(directory) / "clean.sqlite3"
            now = datetime(2026, 12, 29, tzinfo=timezone.utc)
            received = []

            def sync(path, script):
                def fetch(*args, **kwargs):
                    result = import_repository(*args, **kwargs, transport=script, clock=lambda: now)
                    received.append(result)
                    return result

                return run_import(SourceStore(path), "lumen/checkout", SCOPE,
                                  Limits(max_pull_requests=5, max_pages=3), fetch=fetch,
                                  refresh=True, clock=lambda: now)

            initial = Script()
            initial.routes[REPO + "/pulls"] = [[pull(1), pull(2, title="Second PR")]]
            initial.routes[REPO + "/pulls/2/commits"] = [[commit(SHA_B)]]
            initial.routes[REPO + "/pulls/2/files"] = [status(429, {"Retry-After": "30"})]
            paused = sync(database, initial)
            self.assertEqual(paused["status"], "paused")
            self.assertEqual(paused["counts"]["pull_request"], 1)
            self.assertFalse(paused["last_committed_import"]["coverage_complete"])

            # Reopen the database and replay the original, committed batch.
            store = SourceStore(database)
            before = store.snapshot(SCOPE)
            changes = tuple(Change(i, record.key, "upsert", record=record)
                            for i, record in enumerate(received[-1].records, 1))
            self.assertEqual(len(changes), before.progress.checkpoint)
            store.apply(SCOPE, 0, len(changes), Batch(changes, len(changes), True))
            self.assertEqual(store.snapshot(SCOPE), before)

            now += timedelta(seconds=30)
            initial.routes[REPO + "/pulls/2/files"] = [[changed("src/second.py")]]
            resumed = sync(database, initial)
            self.assertEqual(resumed["status"], "committed")
            self.assertEqual(resumed["last_committed_import"]["reused_pull_requests"], 1)
            self.assertEqual(resumed["counts"]["pull_request"], 2)

            final = Script()
            final.routes[REPO + "/pulls"] = [[pull(1, title="Changed again")]]
            final.routes[REPO + "/pulls/1/commits"] = [[commit(SHA_B)]]
            final.routes[REPO + "/pulls/1/files"] = [[changed("src/replacement.py")]]
            final.routes[REPO + "/pulls/2"] = status(404)
            result = sync(database, final)
            self.assertEqual(result["last_committed_import"]["withdrawn"], 2)
            self.assertEqual(set(r.key[-1] for r in store.snapshot(SCOPE).records),
                             {"77", "77#1", "77@" + SHA_B})
            self.assertNotIn("77@" + SHA_A, {r.key[-1] for r in store.snapshot(SCOPE).records})

            self.assertEqual(sync(clean_database, final)["status"], "committed")

            def visible_records(path):
                # Observation times and historical checkpoints can legitimately differ.
                return [(r.key, r.kind, r.revision, r.uri, r.source_time, r.content, r.metadata, r.permissions)
                        for r in SourceStore(path).snapshot(SCOPE).records]

            clean = visible_records(clean_database)
            self.assertEqual(visible_records(database), clean)

            denied = Script()
            denied.routes[REPO] = status(404)
            self.assertEqual(sync(database, denied)["status"], "unavailable")
            self.assertEqual(visible_records(database), [])

            partial_recovery = Script()
            partial_recovery.routes[REPO + "/pulls/1/files"] = status(503)
            retry = sync(database, partial_recovery)
            self.assertEqual(retry["last_committed_import"]["scope_status"], "unavailable")
            self.assertEqual(visible_records(database), [])
            now += timedelta(seconds=5)
            self.assertEqual(sync(database, final)["status"], "committed")
            self.assertEqual(visible_records(database), clean)
