"""Issue links come only from explicit references that resolve to an issue."""

import json
import tempfile
import time
import unittest
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path

from nexus.connector import Batch, Change
from nexus.github import MAX_ISSUE_LOOKUPS, GitHubError, Limits, _digest, import_repository
from nexus.import_github import LOCAL_READER, repository_scope, run_import
from nexus.indexed_explorer import IndexedExplorer
from nexus.explorer import QueryError
from nexus.references import MAX_REFERENCES, read_references
from nexus.source_store import SourceStore, _plain_json
from tests.explorer_demo import issue
from tests.test_github import REPO, SHA_B, Script, changed, commit, pull, status

SCOPE = repository_scope("lumen/checkout")
GRANT = frozenset({LOCAL_READER.principal})
ISSUES = REPO + "/issues"
CLOSED = {"state": "closed", "state_reason": "completed", "closed_at": "2026-12-02T10:00:01Z"}


class ReadReferencesTests(unittest.TestCase):
    def test_labeled_descriptions(self):
        cases = json.loads(Path(__file__).with_name("references.json").read_text())["cases"]
        for case in cases:
            with self.subTest(case["name"]):
                references, complete = read_references(case["text"], "lumen/checkout")
                actual = {kind: [r["number"] for r in references if r["relation"] == kind]
                          for kind in ("closes", "mentions")}
                self.assertEqual((actual, complete),
                                 ({"closes": case["closes"], "mentions": case["mentions"]}, True))

    def test_limit_keeps_closures_and_reports_the_cut(self):
        text = " ".join(f"#{n}" for n in range(1, 80)) + " closes #500"
        references, complete = read_references(text, "lumen/checkout")
        self.assertEqual((len(references), references[-1]), (MAX_REFERENCES, {"number": 500, "relation": "closes"}))
        self.assertFalse(complete)

    def test_hostile_text_is_read_in_reasonable_time(self):
        started = time.perf_counter()
        for piece in ("[", "<a ", "<!--", "`", "```", "a/", "closes ", "[a](", "<a href=", "#"):
            read_references(piece * (65536 // len(piece)), "lumen/checkout")
        self.assertLess(time.perf_counter() - started, 5)


class IssueLinkTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.store = SourceStore(Path(directory.name) / "nexus.sqlite3")
        self.explorer = IndexedExplorer(self.store, [SCOPE], frozenset({LOCAL_READER}))
        self.now = datetime(2026, 12, 29, tzinfo=timezone.utc)

    def script(self, body, *issues, more=False, **changes):
        script = Script()
        script.routes[REPO + "/pulls"] = [[pull(1, body=body, **changes)]]
        script.routes[REPO + "/pulls/1/commits"] = [[commit(SHA_B)]]
        script.routes[REPO + "/pulls/1/files"] = [[changed("src/a.py")]]
        script.routes[ISSUES] = [list(issues), []] if more else [list(issues)]
        return script

    def sync(self, script, **limits):
        def fetch(*args, **kwargs):
            return import_repository(*args, **kwargs, transport=script, clock=lambda: self.now)

        return run_import(self.store, "lumen/checkout", SCOPE, Limits(**limits), fetch=fetch, refresh=True,
                          clock=lambda: self.now, permissions=GRANT)

    def entity(self, kind, number):
        return (*SCOPE, kind, ("77", number))

    def links(self):
        page = self.explorer.neighbors(LOCAL_READER, self.entity("pull_request", 1))
        return [(r["id"][3][1], "closes" if " closes " in r["reason"] else "mentions", r["status"])
                for r in page.items if r["predicate"] == "references"], page.coverage

    def test_links_cite_both_records_and_work_in_both_directions(self):
        result = self.sync(self.script("Closes #5. See #6 and #7", issue(5, "Bug", **CLOSED), issue(6, "Later"),
                                       {"number": 7, "pull_request": {}}))
        self.assertEqual(self.links(), ([(5, "closes", "consistent"), (6, "mentions", "mentioned")], "complete"))
        self.assertEqual(result["counts"]["issue"], 2)  # 7 is a pull request, so it is settled and not linked
        page = self.explorer.neighbors(LOCAL_READER, self.entity("issue", 5))
        self.assertEqual([(r["id"], r["direction"]) for r in page.items], [(self.entity("pull_request", 1), "incoming")])
        self.assertEqual([c.pointer for c in page.items[0]["citations"]], ["/references/0", "/state"])
        self.assertEqual((page.coverage, page.entity["name"]), ("complete", "Bug"))
        self.assertEqual(self.explorer.search(LOCAL_READER, "#5").items[0]["id"], self.entity("issue", 5))

    def test_contradictory_evidence_is_flagged(self):
        cases = [
            ("pending", {}, {"state": "open", "merged_at": None}),
            ("conflicting", {}, {}),
            ("conflicting", CLOSED, {"merged_at": None}),
            ("conflicting", {**CLOSED, "state_reason": "not_planned"}, {}),
            ("conflicting", {**CLOSED, "closed_at": "2026-12-02T09:59:59Z"}, {}),
            ("consistent", CLOSED, {}),
        ]
        for index, (expected, issue_state, pull_state) in enumerate(cases):
            with self.subTest(expected=expected, issue=issue_state, pull=pull_state):
                time_ = f"2026-12-1{index}T10:00:00Z"
                self.sync(self.script("Fixes #5", issue(5, "Bug", **{**issue_state, "updated_at": time_}),
                                      updated_at=time_, **pull_state))
                self.assertEqual(self.links()[0], [(5, "closes", expected)])

    def test_absent_and_unread_numbers_give_no_link(self):
        self.sync(self.script("Closes #404", issue(5, "Unrelated")))
        self.assertEqual(self.links(), ([], "complete"))
        self.assertNotIn("issue", {r.kind for r in self.store.snapshot(SCOPE).records})
        # The list is longer than one page, so each unknown number needs a direct read.
        numbers = range(100, 101 + MAX_ISSUE_LOOKUPS)
        script = self.script(" ".join(f"#{n}" for n in numbers), issue(5, "Unrelated"), more=True,
                             updated_at="2026-12-03T10:00:00Z")
        for n in numbers:
            script.routes[f"{ISSUES}/{n}"] = status((404, 410, 301)[n % 3]) if n != 101 else issue(101, "Old bug")
        self.assertEqual(self.sync(script)["status"], "committed")
        self.assertEqual(self.links(), ([(101, "mentions", "mentioned")], "incomplete"))
        self.assertEqual(sum(f"{ISSUES}/" in url for url, _ in script.calls), MAX_ISSUE_LOOKUPS)

    def test_no_references_need_no_request(self):
        script = self.script("Nothing linked")
        self.sync(script)
        self.assertFalse(any(ISSUES in url for url, _ in script.calls))
        self.assertEqual(self.links(), ([], "complete"))

    def test_spent_budget_and_failures_keep_pull_requests(self):
        script = self.script("Closes #5", issue(5, "Bug"))
        result = self.sync(script, max_requests=4)
        self.assertEqual((result["status"], result["last_committed_import"]["coverage_complete"]), ("committed", False))
        self.assertEqual(self.links(), ([], "incomplete"))
        self.sync(self.script("Closes #5", issue(5, "Bug")))
        self.assertEqual(self.links(), ([(5, "closes", "conflicting")], "complete"))
        limited = self.script("Closes #5")
        limited.routes[ISSUES] = [status(429, {"Retry-After": "1"})]
        self.assertEqual(self.sync(limited)["status"], "paused")
        self.assertEqual(self.links(), ([(5, "closes", "conflicting")], "incomplete"))

    def test_deleted_unreferenced_and_disabled_issues_are_withdrawn(self):
        for gone in (404, 410, 301):
            self.sync(self.script("Closes #5", issue(5, "Bug")))
            self.assertEqual(len(self.links()[0]), 1)
            script = self.script("Closes #5")
            script.routes[f"{ISSUES}/5"] = status(gone)
            self.assertEqual(self.sync(script)["last_committed_import"]["withdrawn"], 1)
            self.assertEqual(self.links(), ([], "complete"))
        self.sync(self.script("Closes #5", issue(5, "Bug")))
        disabled = self.script("Closes #5")
        disabled.routes[ISSUES] = [status(410)]
        self.assertEqual(self.sync(disabled)["status"], "committed")
        self.assertEqual(self.links()[0], [])
        self.sync(self.script("Closes #5", issue(5, "Bug")))
        self.sync(self.script("No longer", issue(5, "Bug"), updated_at="2026-12-04T10:00:00Z"))
        self.assertNotIn("issue", {r.kind for r in self.store.snapshot(SCOPE).records})

    def test_hidden_issue_leaves_no_trace(self):
        self.sync(self.script("Closes #5 and #6", issue(5, "Secret"), issue(6, "Shown")))
        key = (*SCOPE, "77/issues/5")
        snapshot = self.store.snapshot(SCOPE)
        after = snapshot.progress.checkpoint
        self.store.apply(SCOPE, after, 1, Batch((Change(after + 1, key, "permissions", allow=frozenset()),),
                                               after + 1, True), report=snapshot.report)
        page = self.explorer.neighbors(LOCAL_READER, self.entity("pull_request", 1))
        self.assertEqual(self.links()[0], [(6, "mentions", "mentioned")])
        self.assertNotIn("Secret", repr(page))
        self.assertEqual(self.explorer.search(LOCAL_READER, "Secret").total, 0)
        with self.assertRaises(QueryError):
            self.explorer.neighbors(LOCAL_READER, self.entity("issue", 5))

    def test_database_from_before_references_upgrades_without_rereading_details(self):
        self.sync(self.script("Closes #5", issue(5, "Bug")))
        clean = self.store.snapshot(SCOPE)
        record = next(r for r in clean.records if r.kind == "pull_request")
        old = {k: v for k, v in _plain_json(record.content).items() if not k.startswith("references")}
        after = clean.progress.checkpoint
        previous = replace(record, content=old, revision=_digest(old))
        self.store.apply(SCOPE, after, 1, Batch((Change(after + 1, record.key, "upsert", record=previous),),
                                               after + 1, True), report=clean.report)
        self.assertEqual(self.links(), ([], "incomplete"))
        script = self.script("Closes #5", issue(5, "Bug"))
        self.sync(script)
        self.assertEqual(len(script.calls), 3)  # repository, pull list and issue list
        self.assertEqual(next(r for r in self.store.snapshot(SCOPE).records if r.kind == "pull_request"), record)

    def test_lost_repository_access_still_withdraws_everything(self):
        self.sync(self.script("Closes #5", issue(5, "Bug")))
        denied = self.script("Closes #5")
        denied.routes[ISSUES] = [status(404)]
        self.assertEqual(self.sync(denied)["status"], "unavailable")
        self.assertEqual(self.store.snapshot(SCOPE).records, ())
        with self.assertRaises(GitHubError):
            import_repository("lumen/checkout", scope=SCOPE, transport=denied)


if __name__ == "__main__":
    unittest.main()
