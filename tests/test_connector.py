import unittest
from dataclasses import replace

from nexus.connector import Batch, Change, Coverage, FixtureConnector, FixtureHeader
from tests.examples import NOW, PR, SCOPE, pull_request


class ConnectorTests(unittest.TestCase):
    def setUp(self):
        self.source = pull_request()
        self.key = self.source.key
        self.upsert = Change(1, self.key, "upsert", record=self.source)
        self.revoke = Change(2, self.key, "permissions", allow=frozenset())
        self.delete = Change(3, self.key, "delete")
        self.coverage = Coverage("changes", True, NOW, PR, self.source.permissions)
        self.header = FixtureHeader(1, SCOPE, NOW, (self.coverage,))

    def test_protocol_with_scripted_pages(self):
        pages = {
            0: Batch((self.upsert, self.revoke), 2, False),
            2: Batch((self.delete,), 3, True),
            3: Batch((), 3, True),
        }

        class Stub:
            header = self.header

            def read(self, scope, after, limit):
                page = pages[after]
                page.validate(scope, after, limit)
                return page

        connector: FixtureConnector = Stub()
        first = connector.read(connector.header.scope, 0, 2)
        self.assertFalse(first.done)
        last = connector.read(SCOPE, first.next, 2)
        self.assertTrue(last.done)
        self.assertEqual(connector.read(SCOPE, last.next, 2).next, last.next)

    def test_reject_invalid_schema_version_and_foreign_coverage(self):
        for version in (True, "1", 1.0, 0, 2):
            with self.subTest(version=version), self.assertRaises(ValueError):
                replace(self.header, schema_version=version)
        with self.assertRaises(ValueError):
            replace(self.header, scope=("another", SCOPE[1]))

    def test_reject_wrong_operation_payload_or_key(self):
        for fields in (
            {"op": "unknown"},
            {"sequence": True},
            {"sequence": 0},
            {"key": (*SCOPE, "another")},
            {"record": None},
            {"allow": frozenset()},
            {"op": "delete"},
            {"op": "permissions", "record": None},
        ):
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                replace(self.upsert, **fields)

    def test_reject_invalid_requests_and_pages(self):
        page = Batch((self.upsert, self.revoke), 2, False)
        for scope, after, limit in (
            (SCOPE, 0, True),
            (SCOPE, 0, 0),
            (SCOPE, 0, 1),
            (SCOPE, -1, 2),
            (SCOPE, 1, 2),
            (("another", SCOPE[1]), 0, 2),
        ):
            with self.assertRaises(ValueError):
                page.validate(scope, after, limit)
        for bad in (
            replace(page, next=3),
            Batch((), 0, False),
            Batch((), 1, True),
            Batch((self.upsert, self.delete), 2, True),
        ):
            with self.assertRaises(ValueError):
                bad.validate(SCOPE, 0, 2)
