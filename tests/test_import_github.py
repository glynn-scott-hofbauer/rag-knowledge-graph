"""Coverage is reported independently of durable progress."""

import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from nexus.contracts import SourceRecord
from nexus.github import GitHubError, ImportResult, Limits, SourceCoverage
from nexus.import_github import run_import
from nexus.source_store import SourceStore

SCOPE = ("nexus-local", "github-public:example/demo")
TIME = "2026-12-29T00:00:00Z"
REPO = SourceRecord((*SCOPE, "42"), "repository", "https://github.com/example/demo", "one",
                    TIME, TIME, {"repositoryId": "42"}, {})
PR = SourceRecord((*SCOPE, "42#9"), "pull_request", REPO.uri + "/pull/9", "one",
                  TIME, TIME, {"number": 9}, {"commitsComplete": True, "changedPathsComplete": True})
LIMITS = Limits(max_pull_requests=1)


class ImportTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "test.sqlite3"
        self.store = SourceStore(self.path)
        self.result = ImportResult(
            SCOPE, REPO.key, (REPO, PR),
            (SourceCoverage("pull_requests", REPO.key, False, 1, TIME, "item_limit"),),
            LIMITS, 4, TIME, TIME,
        )

    def run_result(self, result=None):
        return run_import(self.store, "example/demo", SCOPE, LIMITS,
                          fetch=lambda *a, **kw: result or self.result)

    def test_bounded_import_persists_coverage_and_skips_unchanged_records(self):
        first = self.run_result()
        self.assertEqual(first["upserts"], 2)
        self.assertTrue(first["progress"]["done"])
        self.assertFalse(first["last_committed_import"]["coverage_complete"])

        later = "2026-12-29T00:01:00Z"
        def fetch(*args, **kwargs):
            self.assertEqual(kwargs["expected_repository_id"], "42")
            return replace(self.result, finished_at=later,
                           records=tuple(replace(r, observed_at=later) for r in self.result.records))

        second = run_import(SourceStore(self.path), "example/demo", SCOPE, LIMITS, fetch=fetch)
        self.assertEqual(second["upserts"], 0)
        self.assertEqual(second["progress"]["checkpoint"], 2)
        self.assertEqual(second["last_committed_import"]["finished_at"], later)
        self.assertEqual(second["counts"], {"repository": 1, "pull_request": 1})

    def test_failed_attempt_keeps_snapshot_and_reports_failure(self):
        self.run_result()
        prior = self.store.snapshot(SCOPE)
        failed = self.run_result(replace(self.result, records=(REPO,), failure="rate_limited"))
        self.assertEqual(failed["status"], "failed")
        self.assertFalse(failed["coverage_complete"])
        self.assertNotIn("records", failed)
        self.assertEqual(self.store.snapshot(SCOPE), prior)

        def denied(*args, **kwargs):
            raise GitHubError("inaccessible")

        failed = run_import(self.store, "example/demo", SCOPE, LIMITS, fetch=denied)
        self.assertEqual(failed["failure"], "inaccessible")
        self.assertEqual(failed["status"], "unavailable")
        self.assertEqual(self.store.snapshot(SCOPE).records, ())

    def test_partial_pr_cannot_replace_fuller_revision_and_omission_is_not_deletion(self):
        self.run_result()
        partial = replace(PR, revision="two", metadata={"commitsComplete": False})
        report = self.run_result(replace(self.result, records=(REPO, partial)))["last_committed_import"]
        self.assertEqual(report["retained_previous_revisions"], [list(PR.key)])
        self.assertEqual(self.store.snapshot(SCOPE).records[1], PR)
        result = self.run_result(replace(self.result, records=(REPO,)))
        self.assertEqual(result["last_committed_import"]["records_outside_observed_window"], 1)
        self.assertEqual(result["progress"]["checkpoint"], 2)
