"""Offline replay and evidence checks for the hand-checked Phase 1 graph."""

import json
import tempfile
import unittest
from collections import Counter
from pathlib import Path

from nexus.contracts import Evidence, Reader
from nexus.engineering_fixture import validate_engineering_record
from nexus.json_fixture import JsonFixtureConnector

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "phase-1"


class FixtureTests(unittest.TestCase):
    def test_replay_is_stable_across_pages_and_file_loads(self):
        snapshot = JsonFixtureConnector.load(FIXTURES / "snapshot.json")
        records = snapshot.replay(page_size=1, validate_record=validate_engineering_record)
        self.assertEqual(records, JsonFixtureConnector.load(FIXTURES / "snapshot.json").replay())
        self.assertEqual(Counter(r.kind for r in records.values()),
                         {"repository": 3, "pull_request": 5, "commit": 6, "candidate": 1})
        paths = set()
        changes = commits = 0
        for record in records.values():
            if record.kind != "pull_request":
                continue
            commits += len(record.content["commits"])
            for index, entry in enumerate(record.content["changes"]):
                changes += 1
                paths.add((record.content["repositoryId"], entry["path"]))
                evidence = Evidence((record.key, record.revision, f"/changes/{index}"),
                                    record.content["filesUri"], record.key, "1", "fixture-test")
                self.assertEqual(evidence.resolve(record), entry)
        self.assertEqual((len(paths), changes, commits), (5, 7, 6))

    def test_filtered_fixture_has_only_the_visible_inputs(self):
        full = JsonFixtureConnector.load(FIXTURES / "snapshot.json")
        reduced = JsonFixtureConnector.load(FIXTURES / "restricted.json")
        reader = Reader(full.header.scope[0], "reader-restricted")
        visible = {k: v for k, v in full.replay().items() if v.allows(reader, full.header.scope)}
        self.assertEqual(visible, reduced.replay(validate_record=validate_engineering_record))
        self.assertEqual(
            tuple(c for c in full.header.coverage if reader.principal in c.permissions),
            reduced.header.coverage,
        )
        self.assertNotIn("171", (FIXTURES / "restricted.json").read_text())

    def test_bad_document_and_pr_reference_fail(self):
        data = json.loads((FIXTURES / "snapshot.json").read_text())
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "fixture.json"
            path.write_text('{"schemaVersion":1,"schemaVersion":1}')
            with self.assertRaisesRegex(ValueError, "duplicate JSON field"):
                JsonFixtureConnector.load(path)
            pr = next(c for c in data["changes"] if c["record"]["kind"] == "pull_request")
            pr["record"]["content"]["commits"] = ["absent"]
            path.write_text(json.dumps(data))
            with self.assertRaisesRegex(ValueError, "unresolved commit"):
                JsonFixtureConnector.load(path).replay(validate_record=validate_engineering_record)
            pr["sequence"] += 1
            path.write_text(json.dumps(data))
            with self.assertRaisesRegex(ValueError, "contiguous"):
                JsonFixtureConnector.load(path)

    def test_permission_replacement_and_deletion(self):
        data = json.loads((FIXTURES / "snapshot.json").read_text())
        changes = data["changes"]
        updated = next(c["key"] for c in changes if c["key"][-1].endswith("checkout#171"))
        deleted = changes[-1]["key"]
        changes.extend([
            {"sequence": len(changes) + 1, "key": updated, "op": "permissions", "allow": []},
            {"sequence": len(changes) + 2, "key": deleted, "op": "delete"},
        ])
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "fixture.json"
            path.write_text(json.dumps(data))
            snapshot = JsonFixtureConnector.load(path)
            result = snapshot.replay(page_size=2, validate_record=validate_engineering_record)
            self.assertEqual(result[tuple(updated)].revision, "rev-checkout-171-2")
            self.assertEqual(result[tuple(updated)].permissions, frozenset())
            self.assertNotIn(tuple(deleted), result)
            terminal = snapshot.read(snapshot.header.scope, len(changes), 1)
            self.assertTrue(terminal.done)
            self.assertEqual(terminal.changes, ())
