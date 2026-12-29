import sqlite3
import subprocess
import sys
import tempfile
import unittest
from contextlib import closing
from dataclasses import replace
from pathlib import Path

from nexus.connector import Batch, Change
from nexus.contracts import Reader, SourceRecord
from nexus.source_store import ImportProgress, SourceSnapshot, SourceStore


class SourceStoreTest(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.path = Path(directory) / "sources.sqlite3"
        self.store = SourceStore(self.path)
        self.scope = ("fictional", "example-docs")
        self.key = (*self.scope, "handbook")
        self.record = SourceRecord(
            self.key, "document", "https://example.test/handbook", "r1",
            "2026-12-01T00:00:00Z", "2026-12-02T00:00:00Z",
            {"sections": ["time off", {"published": True, "offset": -0.0}]},
            {"language": "en"}, frozenset({"alex", "sam"}),
        )
        self.created = Change(1, self.key, "upsert", record=self.record)

    def test_restart_resumes_from_a_committed_incomplete_page(self):
        self.assertEqual(self.store.progress(self.scope), ImportProgress())
        self.store.apply(self.scope, 0, 1, Batch((self.created,), 1, False))
        result = subprocess.run(
            [sys.executable, "-c", """
import sys
from nexus.connector import Batch, Change
from nexus.source_store import ImportProgress, SourceStore

scope = ("fictional", "example-docs")
store = SourceStore(sys.argv[1])
snapshot = store.snapshot(scope)
assert snapshot.progress == ImportProgress(1, False)
assert snapshot.records[0].content["sections"][0] == "time off"
change = Change(2, (*scope, "handbook"), "permissions", allow=frozenset({"sam"}))
store.apply(scope, snapshot.progress.checkpoint, 1, Batch((change,), 2, True))
""", str(self.path)],
            capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        snapshot = self.store.snapshot(self.scope)
        self.assertEqual(snapshot.progress, ImportProgress(2, True))
        self.assertEqual(snapshot.records, (replace(self.record, permissions=frozenset({"sam"})),))

    def test_permission_change_and_removal_match_current_clean_snapshot(self):
        first = Batch((self.created,), 1, True)
        self.store.apply(self.scope, 0, 1, first)
        revoked = Change(2, self.key, "permissions", allow=frozenset({"sam"}))
        self.store.apply(self.scope, 1, 1, Batch((revoked,), 2, False))
        self.store.apply(self.scope, 0, 1, first)
        snapshot = self.store.snapshot(self.scope)
        self.assertEqual(snapshot.progress, ImportProgress(2, False))
        current, = snapshot.records
        self.assertEqual(current.revision, self.record.revision)
        self.assertFalse(current.allows(Reader("fictional", "alex"), self.scope))
        self.assertTrue(current.allows(Reader("fictional", "sam"), self.scope))
        removed = Change(3, self.key, "delete")
        other = replace(self.record, key=(*self.scope, "calendar"))
        added = Change(4, other.key, "upsert", record=other)
        self.store.apply(self.scope, 2, 2, Batch((removed, added), 4, True))
        self.store.apply(self.scope, 0, 1, first)
        clean = SourceStore(self.path.with_name("clean.sqlite3"))
        clean.apply(self.scope, 0, 1, Batch((replace(added, sequence=1),), 1, True))
        self.assertEqual(self.store.snapshot(self.scope).records, clean.snapshot(self.scope).records)
        self.assertEqual(self.store.progress(self.scope), ImportProgress(4, True))

    def test_commit_failure_rolls_back_records_history_and_progress(self):
        self.store.apply(self.scope, 0, 1, Batch((self.created,), 1, True))
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("""
                CREATE TRIGGER fail_progress BEFORE UPDATE ON progress BEGIN
                    SELECT RAISE(ABORT, 'checkpoint failure');
                END
            """)
        update = replace(self.record, revision="r2", content={"published": False})
        revised = Change(2, self.key, "upsert", record=update)
        with self.assertRaisesRegex(sqlite3.IntegrityError, "checkpoint failure"):
            self.store.apply(self.scope, 1, 1, Batch((revised,), 2, True))
        reopened = SourceStore(self.path)
        self.assertEqual(
            reopened.snapshot(self.scope), SourceSnapshot(ImportProgress(1, True), (self.record,))
        )
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("DROP TRIGGER fail_progress")
        changed = replace(revised, record=replace(update, content={"published": True}))
        reopened.apply(self.scope, 1, 1, Batch((changed,), 2, True))
        self.assertEqual(reopened.snapshot(self.scope).records, (changed.record,))

    def test_replay_checks_payload_and_can_resume_with_a_different_page_size(self):
        self.store.apply(self.scope, 0, 1, Batch((self.created,), 1, False))
        altered = replace(self.created, record=replace(self.record, permissions=frozenset()))
        removed = Change(2, self.key, "delete")
        with self.assertRaisesRegex(ValueError, "conflicting replay"):
            self.store.apply(self.scope, 0, 2, Batch((altered, removed), 2, True))
        self.assertEqual(self.store.snapshot(self.scope).records, (self.record,))
        self.store.apply(self.scope, 0, 2, Batch((self.created, removed), 2, True))
        self.assertEqual(self.store.snapshot(self.scope), SourceSnapshot(ImportProgress(2, True), (), withdrawn=frozenset({self.key})))
        with self.assertRaisesRegex(ValueError, "conflicting replay"):
            self.store.apply(self.scope, 0, 1, Batch((altered,), 1, False))

    def test_revision_content_conflict_is_retained_after_removal_and_restart(self):
        removed = Change(2, self.key, "delete")
        self.store.apply(self.scope, 0, 2, Batch((self.created, removed), 2, True))
        reopened = SourceStore(self.path)
        different = replace(self.record, content={"sections": ["time off", {"published": 1, "offset": 0.0}]})
        with self.assertRaisesRegex(ValueError, "conflicting content"):
            reopened.apply(self.scope, 2, 1, Batch((Change(3, self.key, "upsert", different),), 3, True))
        self.assertEqual(reopened.snapshot(self.scope), SourceSnapshot(ImportProgress(2, True), (), withdrawn=frozenset({self.key})))
        restored = replace(self.record, content={"sections": ["time off", {"offset": 0.0, "published": True}]},
                           permissions=frozenset({"sam"}))
        reopened.apply(self.scope, 2, 1, Batch((Change(3, self.key, "upsert", restored),), 3, True))
        self.assertEqual(reopened.snapshot(self.scope).records, (restored,))

    def test_keeps_records_revisions_and_checkpoints_separate_by_scope(self):
        self.store.apply(self.scope, 0, 1, Batch((self.created,), 1, False))
        other_scopes = (("another-tenant", self.scope[1]), (self.scope[0], "other-docs"))
        for scope in other_scopes:
            with self.subTest(scope=scope):
                self.assertEqual(self.store.progress(scope), ImportProgress())
                other = replace(self.record, key=(*scope, self.key[-1]), content=False)
                self.store.apply(scope, 0, 1, Batch((Change(1, other.key, "upsert", other),), 1, True))
                self.assertEqual(
                    self.store.snapshot(scope), SourceSnapshot(ImportProgress(1, True), (other,))
                )
                with self.assertRaisesRegex(ValueError, "contiguous changes in scope"):
                    self.store.apply(scope, 0, 1, Batch((self.created,), 1, True))
        removed = Change(2, self.key, "delete")
        self.store.apply(self.scope, 1, 1, Batch((removed,), 2, True))
        for scope in other_scopes:
            self.assertEqual(self.store.progress(scope), ImportProgress(1, True))
            self.assertEqual(len(self.store.snapshot(scope).records), 1)

    def test_validates_checkpoint_and_supports_empty_terminal_pages(self):
        with self.assertRaisesRegex(ValueError, "after the committed checkpoint"):
            self.store.apply(self.scope, 1, 1, Batch((), 1, True))
        denied = Change(2, (*self.scope, "missing"), "permissions", allow=frozenset())
        with self.assertRaisesRegex(ValueError, "existing record"):
            self.store.apply(self.scope, 0, 2, Batch((self.created, denied), 2, True))
        self.assertEqual(self.store.snapshot(self.scope), SourceSnapshot(ImportProgress(), ()))
        first = Batch((self.created,), 1, False)
        self.store.apply(self.scope, 0, 1, first)
        self.assertEqual(self.store.apply(self.scope, 1, 1, Batch((), 1, True)), ImportProgress(1, True))
        self.assertEqual(self.store.apply(self.scope, 0, 1, first), ImportProgress(1, True))


if __name__ == "__main__":
    unittest.main()
