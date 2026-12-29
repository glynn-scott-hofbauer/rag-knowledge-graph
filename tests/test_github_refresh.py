"""Exercise resumable refreshes through GitHub transport and SQLite."""

import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit

from nexus.github import Limits, import_repository
from nexus.import_github import run_import
from nexus.source_store import SourceStore
from tests.test_github import REPO, SCOPE, SHA_B, Script, changed, commit, pull, status


class RefreshTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "test.sqlite3"
        self.now = datetime(2026, 12, 29, tzinfo=timezone.utc)

    def refresh(self, script, max_requests=8):
        def fetch(*args, **kwargs):
            return import_repository(*args, **kwargs, transport=script, clock=lambda: self.now)

        return run_import(SourceStore(self.path), "lumen/checkout", SCOPE,
                          Limits(max_pull_requests=2, max_requests=max_requests),
                          fetch=fetch, refresh=True, clock=lambda: self.now)

    def responses(self):
        script = Script()
        script.routes[REPO + "/pulls"] = [[pull(1), pull(2, title="Second PR")]]
        for number in (1, 2):
            script.routes[f"{REPO}/pulls/{number}/commits"] = [[commit(SHA_B)]]
            script.routes[f"{REPO}/pulls/{number}/files"] = [[changed(f"src/{number}.py")]]
        return script

    def test_rate_limit_saves_finished_pr_and_restart_resumes(self):
        script = self.responses()
        # A failed page is represented by a Response in the page list.
        script.routes[REPO + "/pulls/2/commits"] = [status(429, {"Retry-After": "30"})]
        first = self.refresh(script)
        self.assertEqual(first["status"], "paused")
        self.assertEqual(first["counts"]["pull_request"], 1)
        self.assertFalse(first["last_committed_import"]["coverage_complete"])

        script = self.responses()
        self.now += timedelta(seconds=29)
        self.assertEqual(self.refresh(script)["status"], "paused")
        self.assertEqual(script.calls, [])

        self.now += timedelta(seconds=1)
        resumed = self.refresh(script)
        report = resumed["last_committed_import"]
        self.assertEqual((resumed["status"], resumed["upserts"], report["reused_pull_requests"]),
                         ("committed", 1, 1))
        self.assertEqual(resumed["counts"]["pull_request"], 2)
        self.assertEqual(len(script.calls), 4)
        self.assertEqual(report["coverage"][0]["observed_at"], "2026-12-29T00:00:00Z")

    def test_request_budget_resumes_and_identical_refresh_is_idempotent(self):
        first = self.refresh(self.responses(), max_requests=4)
        self.assertEqual(first["status"], "paused")
        self.assertEqual(first["last_committed_import"]["failure"], "request_limit")
        second = self.refresh(self.responses(), max_requests=4)
        self.assertEqual(second["status"], "committed")
        same = self.responses()
        third = self.refresh(same, max_requests=2)
        self.assertEqual(third["upserts"], 0)
        self.assertEqual(third["progress"], second["progress"])
        self.assertEqual(len(same.calls), 2)

    def test_changed_pr_refetches_details_and_retains_other_revision(self):
        self.refresh(self.responses())
        script = self.responses()
        script.routes[REPO + "/pulls"] = [[pull(1, title="Updated title"), pull(2, title="Second PR")]]
        script.routes[REPO + "/pulls/1/files"] = [[changed("src/new.py")]]
        result = self.refresh(script)
        self.assertEqual(result["upserts"], 1)
        self.assertEqual(result["last_committed_import"]["reused_pull_requests"], 1)
        paths = [urlsplit(url).path for url, _ in script.calls]
        self.assertIn(REPO + "/pulls/1/files", paths)
        self.assertNotIn(REPO + "/pulls/2/files", paths)

    def test_unavailable_repository_pauses_and_retains_committed_records(self):
        self.refresh(self.responses())
        original = SourceStore(self.path).snapshot(SCOPE)
        script = self.responses()
        script.routes[REPO] = OSError()
        result = self.refresh(script)
        self.assertEqual(result["status"], "paused")
        self.assertEqual(result["retry_at"], "2026-12-29T00:00:05+00:00")
        self.assertEqual(SourceStore(self.path).snapshot(SCOPE).records, original.records)
