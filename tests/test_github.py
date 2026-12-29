"""Offline tests with a scripted transport and a fictional repository."""

import json
import unittest
from datetime import datetime, timezone
from urllib.parse import parse_qs, urlsplit

from nexus.connector import Batch, Change
from nexus.contracts import validate_revisions
from nexus.engineering_fixture import validate_engineering_record
from nexus.github import (
    MAX_BODY_BYTES,
    GitHubError,
    Limits,
    Response,
    import_repository,
    urllib_transport,
)

SCOPE = ("nexus-demo", "github-public")
REPO = "/repos/lumen/checkout"
SHA_A, SHA_B, BASE = "a" * 40, "b" * 40, "c" * 40
KEY_1 = (*SCOPE, "77#1")


def repo(**changes):
    return {"id": 77, "name": "checkout", "full_name": "lumen/checkout", "private": False,
            "visibility": "public", "description": None, "default_branch": "main",
            "updated_at": "2026-12-01T10:00:00Z", **changes}


def pull(number=1, **changes):
    return {"number": number, "title": "Fix rounding", "state": "closed",
            "merged_at": "2026-12-02T10:00:00Z", "created_at": "2026-12-01T10:00:00Z",
            "updated_at": "2026-12-02T10:00:00Z", "user": {"login": "mira"},
            "body": "BODY-TEXT", "head": {"sha": SHA_B},
            "base": {"sha": BASE, "repo": {"id": 77}}, **changes}


def commit(sha):
    return {"sha": sha, "author": {"login": "mira"},
            "commit": {"message": "MESSAGE-TEXT",
                       "committer": {"email": "EMAIL-TEXT", "date": "2026-12-01T11:00:00+01:00"}}}


def changed(name, status="modified", **extra):
    return {"filename": name, "status": status, "patch": "PATCH-TEXT", **extra}


class Script:
    """Serve pages per path. A Response or exception replaces one page."""

    def __init__(self, **changes):
        self.routes = {
            REPO: repo(),
            REPO + "/pulls": [[pull()]],
            REPO + "/pulls/1/commits": [[commit(SHA_A)], [commit(SHA_B)]],
            REPO + "/pulls/1/files": [
                [changed("src/a.py")],
                [changed("src/B.py", "renamed", previous_filename="src/b.py")]],
        }
        self.calls = []

    def __call__(self, url, headers):
        self.calls.append((url, headers))
        parts = urlsplit(url)
        value = self.routes[parts.path]
        more = False
        if isinstance(value, list):
            page = int(parse_qs(parts.query)["page"][0])
            more = page < len(value)
            value = value[page - 1]
        if isinstance(value, Exception):
            raise value
        if isinstance(value, Response):
            return value
        link = {"Link": '<https://elsewhere.example/x>; rel="next"'} if more else {}
        return Response(200, link, json.dumps(value).encode())


def run(script, **options):
    options.setdefault("limits", Limits(max_pages=5))
    return import_repository(
        "lumen/checkout", scope=SCOPE, transport=script,
        clock=lambda: datetime(2026, 12, 29, tzinfo=timezone.utc), **options)


def status(code, headers=None, body=b'{"message":"SECRET-BODY"}'):
    return Response(code, headers or {}, body)


def gaps(result):
    return {(c.collection, c.reason) for c in result.coverage if not c.complete}


class GitHubAdapterTests(unittest.TestCase):
    def test_multi_page_import_is_normalized(self):
        script = Script()
        result = run(script, permissions=frozenset({"reader"}))
        self.assertTrue(result.complete)
        self.assertEqual(result.requests, 6)
        self.assertEqual([r.kind for r in result.records],
                         ["repository", "commit", "commit", "pull_request"])
        record = result.records[-1]
        self.assertEqual(record.key, KEY_1)
        self.assertEqual(record.content["state"], "merged")
        self.assertEqual(record.content["commits"], (SHA_A, SHA_B))
        self.assertEqual(dict(record.content["changes"][1]),
                         {"path": "src/B.py", "changeType": "renamed", "previousPath": "src/b.py"})
        self.assertEqual(record.uri, "https://github.com/lumen/checkout/pull/1")
        self.assertEqual(result.records[1].source_time, "2026-12-01T10:00:00Z")
        self.assertEqual(record.observed_at, "2026-12-29T00:00:00Z")
        self.assertEqual(record.permissions, {"reader"})
        stored = repr(result)
        for secret in ("PATCH-TEXT", "BODY-TEXT", "MESSAGE-TEXT", "EMAIL-TEXT"):
            self.assertNotIn(secret, stored)
        for url, headers in script.calls:
            self.assertTrue(url.startswith("https://api.github.com/repos/lumen/checkout"))
            self.assertEqual(set(headers), {"Accept", "User-Agent", "X-GitHub-Api-Version"})
        self.assertIn("state=all&sort=updated&direction=desc", script.calls[1][0])

    def test_output_fits_existing_contracts_and_replays(self):
        first, second = run(Script()), run(Script())
        self.assertEqual([(r.key, r.revision) for r in first.records],
                         [(r.key, r.revision) for r in second.records])
        validate_revisions(first.records + second.records)
        sources = {}
        for record in first.records:  # dependencies come first
            validate_engineering_record(record, sources)
            sources[record.key] = record
        changes = tuple(Change(n, r.key, "upsert", record=r)
                        for n, r in enumerate(first.records, 1))
        Batch(changes, len(changes), True).validate(SCOPE, 0, len(changes))
        self.assertEqual(first.records[0].permissions, frozenset())  # default deny

    def test_revision_follows_content_and_commit_identity_stays(self):
        first = run(Script())
        script = Script()
        script.routes[REPO + "/pulls"] = [[pull(title="Renamed")]]
        script.routes[REPO + "/pulls/1/commits"] = [[{**commit(SHA_A), "author": None}],
                                                    [commit(SHA_B)]]
        second = run(script)
        self.assertNotEqual(first.records[-1].revision, second.records[-1].revision)
        self.assertEqual(first.records[1].revision, second.records[1].revision)
        validate_revisions(first.records + second.records)

    def test_commit_shared_by_two_pulls_is_emitted_once(self):
        script = Script()
        script.routes[REPO + "/pulls"] = [[pull(1), pull(2)]]
        for suffix in ("commits", "files"):
            script.routes[f"{REPO}/pulls/2/{suffix}"] = script.routes[f"{REPO}/pulls/1/{suffix}"]
        result = run(script)
        self.assertEqual(sum(r.kind == "commit" for r in result.records), 2)
        self.assertEqual(sum(r.kind == "pull_request" for r in result.records), 2)

    def test_pull_request_pagination_and_window(self):
        script = Script()
        script.routes[REPO + "/pulls"] = [[pull(1)], [pull(2)], [pull(3)]]
        for suffix in ("commits", "files"):
            script.routes[f"{REPO}/pulls/2/{suffix}"] = script.routes[f"{REPO}/pulls/1/{suffix}"]
        result = run(script, limits=Limits(max_pull_requests=2, per_page=1, max_pages=2))
        self.assertIsNone(result.failure)
        self.assertEqual(gaps(result), {("pull_requests", "item_limit")})
        self.assertFalse(result.complete)
        self.assertEqual(result.coverage[-1].count, 2)

    def test_page_limit_is_disclosed_on_the_record(self):
        script = Script()
        script.routes[REPO + "/pulls/1/commits"] = [[commit(SHA_B)], [commit(SHA_A)]]
        result = run(script, limits=Limits(max_pages=1))
        self.assertEqual(gaps(result), {("commits", "page_limit"), ("changed_paths", "page_limit")})
        self.assertEqual(dict(result.records[-1].metadata),
                         {"commitsComplete": False, "changedPathsComplete": False})

    def test_provider_caps_are_never_reported_complete(self):
        script = Script()
        script.routes[REPO + "/pulls/1/commits"] = [
            [commit(f"{n:040x}") for n in range(i, i + 50)] for i in range(0, 250, 50)]
        script.routes[REPO + "/pulls/1/files"] = [
            [changed(f"f{n}") for n in range(i, i + 100)] for i in range(0, 3000, 100)]
        result = run(script, limits=Limits(max_pages=30, max_requests=50))
        self.assertEqual(gaps(result),
                         {("commits", "provider_cap"), ("changed_paths", "provider_cap")})

    def test_moved_head_and_repeated_rows_are_inconsistent(self):
        script = Script()
        script.routes[REPO + "/pulls/1/commits"] = [[commit(SHA_A)]]
        script.routes[REPO + "/pulls/1/files"] = [[changed("a")], [changed("a")]]
        self.assertEqual(gaps(run(script)),
                         {("commits", "inconsistent"), ("changed_paths", "inconsistent")})

    def test_unsupported_selection_makes_no_request(self):
        for selection in ("lumen", "a/b/c", "lumen/..", "https://github.com/a/b", "a/b?x=1", None):
            script = Script()
            with self.subTest(selection=selection), self.assertRaises(GitHubError) as caught:
                import_repository(selection, scope=SCOPE, transport=script)
            self.assertEqual(caught.exception.code, "unsupported_scope")
            self.assertEqual(script.calls, [])

    def test_unsupported_or_inaccessible_repository(self):
        for value, code in (
            (repo(private=True), "unsupported_scope"),
            (repo(visibility="internal"), "unsupported_scope"),
            (repo(full_name="other/checkout"), "unsupported_scope"),
            (status(301, {"Location": "https://elsewhere.example"}), "unsupported_scope"),
            (status(404), "inaccessible"),
            (status(403), "inaccessible"),
            (status(451), "inaccessible"),
            (status(500), "unavailable"),
            (OSError("SECRET-BODY"), "unavailable"),
            (Response(200, {}, b"<html>"), "invalid_response"),
            (Response(200, {}, b" " * (MAX_BODY_BYTES + 1)), "invalid_response"),
            ({}, "invalid_response"),
        ):
            script = Script()
            script.routes[REPO] = value
            with self.subTest(code=code), self.assertRaises(GitHubError) as caught:
                run(script)
            self.assertEqual(str(caught.exception), code)
            self.assertEqual(len(script.calls), 1)
        with self.assertRaises(GitHubError):
            run(Script(), expected_repository_id="78")

    def test_access_lost_during_import_returns_nothing(self):
        for suffix in ("/pulls", "/pulls/1/commits", "/pulls/1/files"):
            script = Script()
            script.routes[REPO + suffix] = status(404)
            with self.subTest(suffix=suffix), self.assertRaises(GitHubError):
                run(script)

    def test_later_failure_keeps_only_finished_pull_requests(self):
        for value, code in (
            (status(502), "unavailable"),
            (OSError(), "unavailable"),
            ([{"filename": "x"}], "invalid_response"),
            (status(422), "invalid_response"),
        ):
            script = Script()
            script.routes[REPO + "/pulls"] = [[pull(1), pull(2)]]
            script.routes[REPO + "/pulls/2/commits"] = [[commit("d" * 40), commit(SHA_B)]]
            script.routes[REPO + "/pulls/2/files"] = value
            with self.subTest(code=code):
                result = run(script)
                self.assertEqual(result.failure, code)
                self.assertFalse(result.complete)
                self.assertEqual([r.key[2] for r in result.records if r.kind == "pull_request"],
                                 ["77#1"])
                self.assertNotIn("77@" + "d" * 40, [r.key[2] for r in result.records])
                self.assertEqual(gaps(result), {("pull_requests", code)})

    def test_rate_limits_stop_without_retry(self):
        headers = {"X-RateLimit-Remaining": "0", "X-RateLimit-Reset": "1798502400"}
        for value, reset, retry in (
            (status(403, headers), "2026-12-29T00:00:00Z", None),
            (status(429, {"Retry-After": "60"}), None, 60),
            (status(403, body=b'{"message":"secondary rate limit"}'), None, None),
        ):
            script = Script()
            script.routes[REPO + "/pulls"] = value
            result = run(script)
            self.assertEqual((result.failure, result.reset_at, result.retry_after),
                             ("rate_limited", reset, retry))
            self.assertEqual(len(script.calls), 2)
        script = Script()
        script.routes[REPO] = Response(200, headers, json.dumps(repo()).encode())
        result = run(script)
        self.assertEqual((result.failure, len(script.calls)), ("rate_limited", 1))

    def test_request_budget(self):
        script = Script()
        result = run(script, limits=Limits(max_pages=5, max_requests=4))
        self.assertEqual((result.failure, result.requests, len(script.calls)),
                         ("request_limit", 4, 4))
        self.assertEqual([r.kind for r in result.records], ["repository"])

    def test_limits_and_default_transport_are_bounded(self):
        for bad in ({"per_page": 101}, {"max_pull_requests": 0}, {"max_pages": True}):
            with self.assertRaises(ValueError):
                Limits(**bad)
        with self.assertRaises(ValueError):
            urllib_transport("https://example.com/", {})


if __name__ == "__main__":
    unittest.main()
