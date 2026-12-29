"""Offline visibility checks using the physically reduced fixture as the reference."""

import unittest
from dataclasses import replace
from pathlib import Path

from nexus.connector import Change, Coverage
from nexus.contracts import Reader
from nexus.explorer import Citation, Explorer, QueryError
from nexus.json_fixture import JsonFixtureConnector

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "phase-1"
SCOPE = ("nexus-demo", "github-fixture")
FULL = Reader(SCOPE[0], "reader-full")
RESTRICTED = Reader(SCOPE[0], "reader-restricted")
NO_GRANTS = Reader(SCOPE[0], "reader-empty")
OTHER_TENANT = Reader("other-tenant", FULL.principal)
READERS = frozenset({FULL, RESTRICTED, NO_GRANTS, OTHER_TENANT})

REPO = "lumen-retail/checkout"
CHECKOUT = (*SCOPE, "repository", (REPO,))
START = (*SCOPE, "pull_request", (REPO, 184))
OLDER = (*SCOPE, "pull_request", (REPO, 171))
OLDER_KEY = (*SCOPE, f"{REPO}#171")
OLDER_COMMIT = (*SCOPE, "commit", (REPO, "71f426e749b985f5e965fa20ace81466ebb99f27"))
CART = "src/cart.ts"


def visible_queries(reduced):
    # Enumerate selections from the separate input, never from query results.
    yield "overview", ()
    for entry in reduced.header.coverage:
        if entry.collection in ("activity", "neighbors"):
            yield entry.collection, (entry.parent_id,)
    for record in reduced.replay().values():
        if record.kind == "pull_request":
            data = record.content
            pr = (*SCOPE, "pull_request", (data["repositoryId"], data["number"]))
            for change in data["changes"]:
                yield "history", (pr, change["path"])


def with_permissions(fixture, key, *readers):
    allow = frozenset(reader.principal for reader in readers)
    update = Change(len(fixture.changes) + 1, key, "permissions", allow=allow)
    return replace(fixture, changes=fixture.changes + (update,))


class VisibilityTests(unittest.TestCase):
    def setUp(self):
        # The offline boundary is silent, including failed reads and cursor validation.
        self.enterContext(self.assertNoLogs(level="DEBUG"))
        self.snapshot = JsonFixtureConnector.load(FIXTURES / "snapshot.json")
        self.reduced = JsonFixtureConnector.load(FIXTURES / "restricted.json")
        self.explorer = Explorer(self.snapshot, READERS)
        self.reference = Explorer(self.reduced, READERS)

    def assert_error(self, code, query, *args, **kwargs):
        with self.assertRaises(QueryError) as caught:
            query(*args, **kwargs)
        self.assertEqual(caught.exception.args, (code,))
        self.assertEqual(vars(caught.exception), {"code": code})

    def assert_matches_reduced(self, explorer):
        for name, args in visible_queries(self.reduced):
            with self.subTest(query=name, selection=args):
                query = getattr(explorer, name)
                reference = getattr(self.reference, name)
                whole = reference(RESTRICTED, *args)
                self.assertEqual(query(RESTRICTED, *args), whole)
                self.assertEqual(query(RESTRICTED, *args, limit=50), whole)
                self.assertEqual(whole.total, len(whole.items))
                self.assertIsNone(whole.next)

                # Compare entire pages, including cursor fields, then resume each
                # transcript with its own cursor. Exercise empty collections too.
                after = expected_after = None
                for index in range(max(1, whole.total)):
                    expected = reference(RESTRICTED, *args, limit=1, after=expected_after)
                    page = query(RESTRICTED, *args, limit=1, after=after)
                    self.assertEqual(page, expected)
                    self.assertEqual(replace(page, next=None),
                                     replace(whole, items=whole.items[index:index + 1]))
                    self.assertEqual(page.next is not None, index + 1 < whole.total)
                    after, expected_after = page.next, expected.next

    def test_restricted_reads_match_physical_removal(self):
        self.assert_matches_reduced(self.explorer)

    def test_newest_update_and_coverage_gap_are_hidden(self):
        older = self.explorer.records[OLDER_KEY]
        newest = "2026-12-28T15:59:00Z"
        updated = replace(older, revision="rev-checkout-171-3", source_time=newest,
                          content={**older.content, "updatedAt": newest})
        change = Change(len(self.snapshot.changes) + 1, OLDER_KEY, "upsert", record=updated)
        header = self.snapshot.header
        gap = Coverage("activity", False, newest, CHECKOUT, frozenset({FULL.principal}))
        fixture = replace(self.snapshot, header=replace(header, coverage=header.coverage + (gap,)),
                          changes=self.snapshot.changes + (change,))
        explorer = Explorer(fixture, READERS)
        self.assertEqual(explorer.overview(FULL).items[0]["latest_update"], newest)
        self.assertEqual(explorer.activity(FULL, CHECKOUT).coverage, "incomplete")
        self.assert_matches_reduced(explorer)

    def test_hidden_and_absent_selections_have_only_the_same_error_code(self):
        absent_pr = (*SCOPE, "pull_request", (REPO, 999))
        absent_commit = (*SCOPE, "commit", (REPO, "0" * 40))
        for explorer in (self.explorer, self.reference):
            for selection in (OLDER, absent_pr, OLDER_COMMIT, absent_commit):
                self.assert_error("not_found", explorer.neighbors, RESTRICTED, selection)
            for pr in (OLDER, absent_pr):
                self.assert_error("not_found", explorer.history, RESTRICTED, pr, CART)

    def test_denial_precedes_selection_and_page_validation(self):
        unknown = Reader(SCOPE[0], "reader-unknown")
        for reader in (None, unknown, OTHER_TENANT):
            with self.subTest(reader=reader):
                self.assert_error("denied", self.explorer.overview, reader)
                self.assert_error("denied", self.explorer.overview, reader, limit=0)
                self.assert_error("denied", self.explorer.activity, reader, CHECKOUT)
                self.assert_error("denied", self.explorer.neighbors, reader, OLDER)
                self.assert_error("denied", self.explorer.history, reader, START, CART)

    def test_known_reader_without_grants_sees_no_data_or_refresh_time(self):
        page = self.explorer.overview(NO_GRANTS)
        self.assertEqual((page.items, page.total, page.next), ((), 0, None))
        self.assertEqual((page.coverage, page.refreshed_at), ("incomplete", None))
        self.assert_error("not_found", self.explorer.activity, NO_GRANTS, CHECKOUT)

    def test_same_local_ids_in_another_tenant_or_connector_are_absent(self):
        for scope in ((OTHER_TENANT.tenant, SCOPE[1]), (SCOPE[0], "other-connector")):
            with self.subTest(scope=scope):
                repository = (*scope, *CHECKOUT[2:])
                pr = (*scope, *START[2:])
                self.assert_error("not_found", self.explorer.activity, FULL, repository)
                self.assert_error("not_found", self.explorer.neighbors, FULL, pr)
                self.assert_error("not_found", self.explorer.history, FULL, pr, CART)

    def test_candidate_without_evidence_cannot_connect_visible_endpoints(self):
        *records, candidate = self.snapshot.changes
        self.assertEqual(candidate.record.content["evidenceIds"], ())
        self.assertIn(FULL.principal, candidate.record.permissions)
        without = Explorer(replace(self.snapshot, changes=tuple(records)), READERS)
        for pr in (START, OLDER):
            self.assertEqual(self.explorer.neighbors(FULL, pr), without.neighbors(FULL, pr))
            self.assertEqual(self.explorer.history(FULL, pr, CART), without.history(FULL, pr, CART))

    def test_commit_without_a_grant_loses_its_edge_and_citations(self):
        sha = "b7ac091a8c3e1d4f6b9a0c2e5d7f8a1b3c4d5e6f"
        commit = (*SCOPE, "commit", (REPO, sha))
        fixture = with_permissions(self.snapshot, (*SCOPE, f"{REPO}@{sha}"))
        explorer = Explorer(fixture, READERS)
        visible = self.explorer.neighbors(RESTRICTED, START)
        remaining = tuple(row for row in visible.items if row["id"] != commit)
        self.assertEqual(explorer.neighbors(RESTRICTED, START),
                         replace(visible, items=remaining, total=visible.total - 1))
        self.assert_error("not_found", explorer.neighbors, RESTRICTED, commit)

    def test_revocation_at_same_revision_removes_history_and_invalidates_cursor(self):
        granted = with_permissions(self.snapshot, OLDER_KEY, FULL, RESTRICTED)
        before = Explorer(granted, READERS)
        history = before.history(FULL, START, CART)
        self.assertEqual([row["id"] for row in history.items], [OLDER])
        self.assertEqual(history.items[0]["citations"], (
            Citation(f"https://git.example/{REPO}/pull/184/files", "rev-checkout-184-3", "/changes/0"),
            Citation(f"https://git.example/{REPO}/pull/171/files", "rev-checkout-171-2", "/changes/0"),
        ))
        self.assertEqual(before.history(RESTRICTED, START, CART), history)
        cursor = before.activity(RESTRICTED, CHECKOUT, limit=1).next
        self.assertIsNotNone(cursor)
        self.assertEqual(before.activity(RESTRICTED, CHECKOUT, after=cursor).items[0]["id"], OLDER)

        revoked = with_permissions(granted, OLDER_KEY, FULL)
        after = Explorer(revoked, READERS)
        self.assertEqual(before.records[OLDER_KEY].revision, after.records[OLDER_KEY].revision)
        self.assertEqual(after.history(RESTRICTED, START, CART).items, ())
        self.assert_error("not_found", after.neighbors, RESTRICTED, OLDER)
        self.assert_error("invalid_request", after.activity, RESTRICTED, CHECKOUT, after=cursor)
        self.assert_matches_reduced(after)
        self.assertEqual(after.history(FULL, START, CART), history)
