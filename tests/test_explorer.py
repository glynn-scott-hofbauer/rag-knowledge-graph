"""Query the offline history against the hand-checked Phase 1 expectations."""

import unittest

from nexus.contracts import Reader
from nexus.explorer import Explorer, QueryError
from nexus.json_fixture import JsonFixtureConnector
from tests.test_json_fixture import FIXTURES

SCOPE = ("nexus-demo", "github-fixture")
FULL = Reader(SCOPE[0], "reader-full")
RESTRICTED = Reader(SCOPE[0], "reader-restricted")
CHECKOUT = (*SCOPE, "repository", ("lumen-retail/checkout",))
STOREFRONT = (*SCOPE, "repository", ("lumen-retail/storefront",))
LATEST = (*SCOPE, "pull_request", ("lumen-retail/checkout", 184))
OLDEST = (*SCOPE, "pull_request", ("lumen-retail/checkout", 171))


class ExplorerTests(unittest.TestCase):
    def setUp(self):
        fixture = JsonFixtureConnector.load(FIXTURES / "snapshot.json")
        self.explorer = Explorer(fixture, frozenset({FULL, RESTRICTED}))

    def test_overview(self):
        for reader, count in [(FULL, 2), (RESTRICTED, 1)]:
            page = self.explorer.overview(reader)
            self.assertEqual([(r["name"], r["pr_count"]) for r in page.items],
                             [("checkout", count), ("storefront", 2), ("ledger", 1)])
            self.assertEqual(page.total, 3)
            self.assertEqual(page.coverage, "complete")
            self.assertEqual(page.items[0]["citations"][0].revision, "rev-checkout-184-3")

    def test_activity_order_and_pagination(self):
        for reader, expected in [(FULL, [184, 171]), (RESTRICTED, [184])]:
            result = self.explorer.activity(reader, CHECKOUT)
            self.assertEqual([r["number"] for r in result.items], expected)
        first = self.explorer.activity(FULL, STOREFRONT, limit=1)
        self.assertEqual(first.items[0]["number"], 184)
        rest = self.explorer.activity(FULL, STOREFRONT, limit=1, after=first.next)
        self.assertEqual(rest.items[0]["number"], 190)
        self.assertIsNone(rest.next)
        with self.assertRaisesRegex(QueryError, "^invalid_request$"):
            self.explorer.activity(RESTRICTED, STOREFRONT, after=first.next)

    def test_neighbors_preserve_commit_membership_and_exact_paths(self):
        for reader in (FULL, RESTRICTED):
            neighbors = self.explorer.neighbors(reader, LATEST)
            self.assertEqual([r["predicate"] for r in neighbors.items],
                             ["contains", "includes", "includes", "changed", "changed"])
            self.assertEqual(neighbors.coverage, "complete")
            commit = next(r["id"] for r in neighbors.items
                          if r["id"][2] == "commit" and r["id"][3][1].startswith("b7ac091"))
            self.assertEqual([r["id"] for r in self.explorer.neighbors(reader, commit).items], [LATEST])
            cart = (*SCOPE, "path", ("lumen-retail/checkout", "src/cart.ts"))
            paths = self.explorer.neighbors(reader, cart)
            self.assertEqual([r["id"] for r in paths.items],
                             [OLDEST, LATEST] if reader == FULL else [LATEST])

    def test_history_holds_both_citations_and_excludes_other_repo(self):
        visible = self.explorer.history(FULL, LATEST, "src/cart.ts")
        self.assertEqual([r["number"] for r in visible.items], [171])
        self.assertEqual(visible.items[0]["reason"], "also changed this path")
        self.assertEqual([c.revision for c in visible.items[0]["citations"]],
                         ["rev-checkout-184-3", "rev-checkout-171-2"])
        hidden = self.explorer.history(RESTRICTED, LATEST, "src/cart.ts")
        self.assertEqual(hidden.items, ())
        self.assertEqual(hidden.coverage, "complete")
        self.assertIsNone(hidden.next)

    def test_errors_do_not_explain_unauthorized_selections(self):
        with self.assertRaisesRegex(QueryError, "^denied$"):
            self.explorer.overview(Reader(SCOPE[0], "unknown"))
        with self.assertRaisesRegex(QueryError, "^invalid_request$"):
            self.explorer.overview(FULL, limit=51)
        for selection in (OLDEST, (*SCOPE, "pull_request", ("lumen-retail/checkout", 999))):
            with self.assertRaisesRegex(QueryError, "^not_found$"):
                self.explorer.neighbors(RESTRICTED, selection)
