"""Check the local HTTP boundary over imported fictional records."""

import http.client
import json
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.parse import urlencode

from nexus.connector import Batch, Change
from nexus.contracts import Reader
from nexus.import_github import TENANT, repository_scope
from tests.explorer_demo import Demo

CHECKOUT = [*repository_scope("lumen/checkout"), "repository", ["77"]]
PR = [*CHECKOUT[:2], "pull_request", ["77", 2]]
PATH = "src/rounding.py"


class ServeTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.demo = Demo(directory.name)
        self.start(self.demo)

    def start(self, demo):
        server = demo.server()
        self.port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": .01})
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)

    def call(self, path, method="GET", body=None, **headers):
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        self.addCleanup(connection.close)
        connection.request(method, path, body, {k.replace("_", "-"): v for k, v in headers.items()})
        response = connection.getresponse()
        return response.status, response.read(), response.headers

    def get(self, name, **params):
        params = {k: json.dumps(v) if isinstance(v, list) else v for k, v in params.items()}
        status, body, _ = self.call(f"/api/{name}?{urlencode(params)}")
        return status, json.loads(body)

    def refresh(self):
        status, body, _ = self.call("/api/refresh", "POST", "{}", Content_Type="application/json",
                                    Origin=f"http://127.0.0.1:{self.port}")
        self.assertEqual(status, 200)
        return json.loads(body)

    def test_walk_and_continuations(self):
        _, overview = self.get("overview")
        self.assertEqual([r["name"] for r in overview["items"]], ["lumen/checkout", "lumen/ledger"])
        self.assertTrue(overview["items"][0]["complete"])
        self.assertFalse(overview["items"][0]["stale"])
        status, activity = self.get("activity", id=CHECKOUT)
        self.assertEqual((status, [r["id"] for r in activity["items"]][0]), (200, PR))
        self.assertEqual(activity["entity"]["name"], "lumen/checkout")

        seen, after = [], {}
        while True:
            _, page = self.get("neighbors", id=PR, limit="10", **after)
            seen += [json.dumps(r["id"]) for r in page["items"]]
            if page["next"] is None:
                break
            after = {"after": page["next"]}
        self.assertEqual((len(seen), len(set(seen)), page["total"]), (30, 30, 30))
        _, history = self.get("history", id=PR, path=PATH, limit="1")
        self.assertEqual([(r["number"], r["id"][1]) for r in history["items"]], [(1, CHECKOUT[1])])
        for name, args in (("search", {"text": "round"}), ("activity", {"id": CHECKOUT})):
            first = self.get(name, **args, limit="1")[1]
            second = self.get(name, **args, limit="1", after=first["next"])[1]
            self.assertNotEqual(first["items"][0]["id"], second["items"][0]["id"])

    def test_search_matches_visible_names_literally(self):
        _, found = self.get("search", text="ROUNDING")
        self.assertEqual([r["entity"]["kind"] for r in found["items"]], ["pull_request"] * 2 + ["path"] * 2)
        path = next(r for r in found["items"] if r["id"][1] == CHECKOUT[1] and r["entity"]["kind"] == "path")
        self.assertEqual(path["via"], PR)
        self.assertEqual(self.get("search", text="#2")[1]["total"], 2)
        self.assertEqual(self.get("search", text="bbbb")[1]["items"][0]["entity"]["kind"], "commit")
        self.assertEqual(self.get("search", text=".*")[1]["total"], 0)

    def test_malformed_requests_have_generic_errors(self):
        for name, params in [("overview", {"limit": "0"}), ("overview", {"limit": "x"}), ("activity", {}),
                             ("activity", {"id": "nope"}), ("activity", {"id": "[" * 5000}), ("neighbors", {"id": "{}"}),
                             ("neighbors", {"id": ["a"]}), ("search", {"text": " "}), ("overview", {"reader": "x"}),
                             ("records", {}), ("overview", {"after": ["x"]}), ("overview", {"after": ["a", "b", ["c"]]})]:
            with self.subTest(name=name, params=params):
                self.assertEqual(self.get(name, **params), (400, {"error": "invalid_request"}))
        absent = [*CHECKOUT[:2], "pull_request", ["77", 999]]
        self.assertEqual(self.get("neighbors", id=absent), (404, {"error": "not_found"}))

    def test_other_sites_cannot_read_or_refresh(self):
        local = f"http://127.0.0.1:{self.port}"
        for headers in ({"Host": "evil.example"}, {"Origin": "https://evil.example"}, {"Origin": "null"},
                        {"Sec_Fetch_Site": "cross-site"}):
            with self.subTest(headers=headers):
                self.assertEqual(self.call("/api/overview", **headers)[0], 403)
        self.assertEqual(self.call("/", Host="evil.example")[0], 403)
        for headers in ({}, {"Origin": local, "Content_Type": "text/plain"},
                        {"Origin": "https://evil.example", "Content_Type": "application/json"}):
            self.assertEqual(self.call("/api/refresh", "POST", "{}", **headers)[0], 403)
        self.assertEqual(self.demo.step, 0)
        status, body, headers = self.call("/")
        self.assertEqual(status, 200)
        self.assertNotIn(b"lumen", body)
        self.assertIn("default-src 'none'", headers["Content-Security-Policy"])
        self.assertIsNone(headers["Access-Control-Allow-Origin"])
        self.assertEqual(self.call("/../import_github.py")[0], 404)

    def test_refresh_adds_withdraws_stales_and_removes(self):
        added = self.refresh()
        self.assertEqual([c[3] for c in added["changed"]], [["77", 3]])
        self.assertEqual({r["status"] for r in added["repositories"]}, {"committed"})
        self.assertEqual(self.refresh()["changed"], [])  # withdraws PR 1
        self.assertEqual(self.get("history", id=PR, path=PATH)[1]["total"], 1)
        stale = {r["id"][3][0]: r for r in self.refresh()["repositories"]}
        self.assertEqual((stale["77"]["stale"], stale["77"]["reason"], stale["88"]["stale"]),
                         (True, "rate_limited", False))
        self.assertEqual(self.get("activity", id=CHECKOUT)[1]["total"], 2)
        lost = self.refresh()
        self.assertEqual([r["id"][3] for r in lost["repositories"]], [["88"]])
        self.assertNotIn("checkout", json.dumps(lost))
        self.assertEqual(self.get("activity", id=CHECKOUT)[0], 404)

    def test_hidden_records_match_physical_removal_over_http(self):
        with tempfile.TemporaryDirectory() as directory:
            reduced = Demo(directory)
            hidden = (*CHECKOUT[:2], "77#2"), (*CHECKOUT[:2], "77@" + "b" * 40)
            for demo, op, extra in ((self.demo, "permissions", {"allow": frozenset()}), (reduced, "delete", {})):
                scope = tuple(CHECKOUT[:2])
                snapshot = demo.store.snapshot(scope)
                after = snapshot.progress.checkpoint
                changes = tuple(Change(after + i, key, op, **extra) for i, key in enumerate(hidden, 1))
                demo.store.apply(scope, after, 2, Batch(changes, after + 2, True), report=snapshot.report)
            older = [*CHECKOUT[:2], "pull_request", ["77", 1]]
            calls = [("overview", {}), ("overview", {"limit": "1"}), ("activity", {"id": CHECKOUT}),
                     ("neighbors", {"id": older}), ("neighbors", {"id": PR}), ("history", {"id": older, "path": PATH}),
                     ("search", {"text": "round"}), ("search", {"text": "part_"}), ("search", {"text": "#2"})]
            # Import clocks may differ by a second between the two databases.
            clocks = {"as_of", "refreshed_at", "next"}
            def scrub(value):
                if isinstance(value, dict):
                    return {k: bool(v) if k in clocks else scrub(v) for k, v in value.items()}
                return [scrub(v) for v in value] if isinstance(value, list) else value
            actual = [scrub(self.get(name, **args)) for name, args in calls]
            self.start(reduced)
            self.assertEqual(actual, [scrub(self.get(name, **args)) for name, args in calls])

    def test_reader_without_grants_gets_an_empty_overview(self):
        self.demo.api.reader = Reader(TENANT, "someone-else")
        self.assertEqual(self.get("overview")[1]["items"], [])
        self.assertEqual(self.get("activity", id=CHECKOUT)[0], 404)
        self.assertEqual(self.get("search", text="rounding")[1]["total"], 0)

    def test_database_without_imports(self):
        from nexus.serve import LocalApi
        from nexus.source_store import SourceStore
        with tempfile.TemporaryDirectory() as directory:
            page = LocalApi(SourceStore(Path(directory) / "empty.sqlite3"), self.demo.api.reader).query("overview", {})
        self.assertEqual((page["items"], page["as_of"]), ([], None))


if __name__ == "__main__":
    unittest.main()
