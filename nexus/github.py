"""Bounded, anonymous, read-only import of one public GitHub repository.

See docs/github-adapter.md for the output and the boundary with storage.
"""

import http.client
import json
import re
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime, timezone
from hashlib import sha256
from typing import Any

from .contracts import Scope, SourceKey, SourceRecord, _parts, _permissions, _text

API = "https://api.github.com"
API_VERSION = "2026-03-10"
MAX_BODY_BYTES = 10_000_000
TIMEOUT_SECONDS = 15
# Documented provider maxima. Reaching one means the list may be cut short.
FILES_CAP = 3000
COMMITS_CAP = 250

_SELECTION = re.compile(r"([A-Za-z0-9](?:[A-Za-z0-9\-]{0,38}))/([A-Za-z0-9_.\-]{1,100})")
_FILE_STATUS = {"added", "removed", "modified", "renamed", "copied", "changed", "unchanged"}


@dataclass(frozen=True)
class Response:
    status: int
    headers: Mapping[str, str]
    body: bytes


# A transport performs one GET and returns any HTTP status. It raises OSError
# when no response arrives. It must not follow redirects or add credentials.
Transport = Callable[[str, Mapping[str, str]], Response]


class GitHubError(Exception):
    """A fixed code. Provider messages and response bodies are never attached."""

    def __init__(self, code: str, *, reset_at: str | None = None,
                 retry_after: int | None = None, http_status: int | None = None):
        super().__init__(code)
        self.code = code
        self.reset_at = reset_at
        self.retry_after = retry_after
        self.http_status = http_status


@dataclass(frozen=True)
class Limits:
    max_pull_requests: int = 5
    per_page: int = 100
    max_pages: int = 1  # commit pages and file pages, each, per pull request
    max_requests: int = 20

    def __post_init__(self) -> None:
        for name, ceiling in (("max_pull_requests", 100), ("per_page", 100),
                              ("max_pages", 30), ("max_requests", 1000)):
            value = getattr(self, name)
            if type(value) is not int or not 1 <= value <= ceiling:
                raise ValueError(f"{name} must be between 1 and {ceiling}")


@dataclass(frozen=True)
class SourceCoverage:
    """Whether one collection was read to its end during this import."""

    collection: str  # "pull_requests", "commits" or "changed_paths"
    parent: SourceKey
    complete: bool
    count: int
    observed_at: str
    reason: str | None = None


@dataclass(frozen=True)
class ImportResult:
    scope: Scope
    repository: SourceKey
    records: tuple[SourceRecord, ...]  # dependencies precede their uses
    coverage: tuple[SourceCoverage, ...]
    limits: Limits
    requests: int
    started_at: str
    finished_at: str
    failure: str | None = None  # why the import stopped early
    reset_at: str | None = None
    retry_after: int | None = None
    reused_pull_requests: int = 0
    unavailable_pull_requests: tuple[SourceKey, ...] = ()

    @property
    def complete(self) -> bool:
        return self.failure is None and all(c.complete for c in self.coverage)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args: object, **kwargs: object) -> None:
        return None


def urllib_transport(url: str, headers: Mapping[str, str]) -> Response:
    if not url.startswith(API + "/"):
        raise ValueError("refusing a request outside the GitHub API")
    opener = urllib.request.build_opener(_NoRedirect)
    request = urllib.request.Request(url, headers=dict(headers), method="GET")
    try:
        try:
            reply = opener.open(request, timeout=TIMEOUT_SECONDS)
        except urllib.error.HTTPError as error:
            reply = error
        with reply:
            return Response(reply.status, dict(reply.headers), reply.read(MAX_BODY_BYTES + 1))
    except http.client.HTTPException:
        raise OSError("incomplete HTTP response") from None


def _timestamp(value: datetime) -> str:
    if value.tzinfo is None:
        raise ValueError("timestamp without a zone")
    return value.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _time(value: object) -> str:
    return _timestamp(datetime.fromisoformat(_string(value)))


def _string(value: object) -> str:
    _text(value)
    return value  # type: ignore[return-value]


def _positive(value: object) -> int:
    if type(value) is not int or value < 1:
        raise ValueError("expected a positive integer")
    return value


def _sha(value: object) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", value):
        raise ValueError("expected a full commit ID")
    return value


def _login(user: object) -> str | None:
    return None if user is None else _string(user["login"])  # type: ignore[index]


def _digest(content: object) -> str:
    text = json.dumps(content, sort_keys=True, separators=(",", ":"))
    return "sha256:" + sha256(text.encode("ascii")).hexdigest()


class _Session:
    def __init__(self, transport: Transport, limits: Limits, clock: Callable[[], datetime]):
        self.transport = transport
        self.limits = limits
        self.clock = clock
        self.requests = 0
        self.exhausted: str | None = None  # reset time once the quota is spent

    def now(self) -> str:
        return _timestamp(self.clock())

    def get(self, path: str) -> tuple[Any, bool]:
        """Return decoded JSON and whether GitHub advertises another page."""
        if self.exhausted is not None:
            raise GitHubError("rate_limited", reset_at=self.exhausted or None)
        if self.requests >= self.limits.max_requests:
            raise GitHubError("request_limit")
        self.requests += 1
        try:
            reply = self.transport(API + path, {
                "Accept": "application/vnd.github+json",
                "User-Agent": "nexus-github-adapter",
                "X-GitHub-Api-Version": API_VERSION,
            })
        except OSError:
            raise GitHubError("unavailable") from None
        headers = {k.lower(): v for k, v in reply.headers.items()}
        reset = None
        try:
            reset = _timestamp(datetime.fromtimestamp(int(headers["x-ratelimit-reset"]), timezone.utc))
        except (KeyError, ValueError, OverflowError, OSError):
            pass
        spent = headers.get("x-ratelimit-remaining") == "0"
        if spent:
            self.exhausted = reset or ""
        status = reply.status
        if status != 200:
            retry = headers.get("retry-after", "")
            if status == 429 or (status == 403 and (
                    spent or retry or b"rate limit" in reply.body.lower())):
                raise GitHubError("rate_limited", reset_at=reset if spent else None,
                                  retry_after=int(retry) if retry.isdecimal() else None)
            if status in (301, 302, 307, 308):
                raise GitHubError("unsupported_scope")
            if status in (401, 403, 404, 410, 451):
                # 410 also signals a retired API version. Neither yields data.
                raise GitHubError("inaccessible", http_status=status)
            raise GitHubError("unavailable" if status >= 500 else "invalid_response")
        if len(reply.body) > MAX_BODY_BYTES:
            raise GitHubError("invalid_response")
        try:
            data = json.loads(reply.body)
        except (ValueError, RecursionError):
            raise GitHubError("invalid_response") from None
        return data, 'rel="next"' in headers.get("link", "")

    def pages(self, path: str, max_items: int, max_pages: int):
        """Read a list. Page URLs are built here, never taken from a response."""
        separator = "&" if "?" in path else "?"
        per_page = self.limits.per_page
        items: list[Any] = []
        for page in range(1, max_pages + 1):
            data, more = self.get(f"{path}{separator}per_page={per_page}&page={page}")
            if not isinstance(data, list) or len(data) > per_page or (more and not data):
                raise GitHubError("invalid_response")
            items.extend(data)
            if len(items) > max_items:
                return items[:max_items], "item_limit"
            if not more:
                return items, None
            if len(items) == max_items:
                return items, "item_limit"
        return items, "page_limit"


def import_repository(
    selection: str,
    *,
    scope: Scope,
    permissions: frozenset[str] = frozenset(),
    expected_repository_id: str | None = None,
    limits: Limits = Limits(),
    transport: Transport = urllib_transport,
    reusable_records: Mapping[SourceKey, SourceRecord] | None = None,
    known_records: Mapping[SourceKey, SourceRecord] | None = None,
    clock: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
) -> ImportResult:
    """Read recent pull requests of the public repository `owner/name`.

    Raises GitHubError when the repository cannot be verified or access is
    lost, returning no records. A later transient failure or request limit
    returns the finished records with `failure` set.
    """
    _parts(scope, 2)
    _text(*scope)
    _permissions(permissions)
    match = _SELECTION.fullmatch(selection) if isinstance(selection, str) else None
    if match is None or match[2] in (".", ".."):
        raise GitHubError("unsupported_scope")
    session = _Session(transport, limits, clock)
    started = session.now()

    raw, _ = session.get(f"/repos/{selection}")
    observed = session.now()
    try:
        if raw["private"] is not False or raw.get("visibility", "public") != "public":
            raise GitHubError("unsupported_scope")
        repository_id = str(_positive(raw["id"]))
        full_name = _string(raw["full_name"])
        if full_name.lower() != selection.lower() or (
                expected_repository_id not in (None, repository_id)):
            raise GitHubError("unsupported_scope")
        web = f"https://github.com/{full_name}"
        content = {
            "repositoryId": repository_id,
            "name": _string(raw["name"]),
            "fullName": full_name,
            "description": raw["description"],
            "defaultBranch": _string(raw["default_branch"]),
        }
        repository = SourceRecord(
            (*scope, repository_id), "repository", web, _digest(content),
            _time(raw["updated_at"]), observed, content, {}, permissions)
    except (KeyError, TypeError, ValueError):
        raise GitHubError("invalid_response") from None

    records: dict[SourceKey, SourceRecord] = {repository.key: repository}
    coverage: list[SourceCoverage] = []
    failure: GitHubError | None = None
    pulls: list[Any] = []
    seen: set[int] = set()
    reused = 0
    unavailable: list[SourceKey] = []
    path = f"/repos/{full_name}/pulls"

    def cover(collection: str, parent: SourceKey, count: int, reason: str | None) -> None:
        coverage.append(SourceCoverage(collection, parent, reason is None, count,
                                       session.now(), reason))

    try:
        wanted = limits.max_pull_requests
        listed, reason = session.pages(
            path + "?state=all&sort=updated&direction=desc", wanted,
            -(-wanted // limits.per_page))
        for item in listed:
            number = _positive(item["number"])
            if number in seen:  # the list moved between pages
                reason = reason or "inconsistent"
                continue
            seen.add(number)
            pulls.append(item)

        finished = 0
        for item in pulls:
            key = (*scope, f"{repository_id}#{item['number']}")
            summary = _pull_summary(item, repository_id)
            cached = _reuse_pull(key, summary, permissions, reusable_records)
            if cached is not None:
                record, commits = cached
                for commit in commits:
                    records.setdefault(commit.key, commit)
                records[record.key] = record
                for collection, field in (("commits", "commits"), ("changed_paths", "changes")):
                    coverage.append(SourceCoverage(collection, key, True,
                                                   len(record.content[field]), record.observed_at))
                finished += 1
                reused += 1
                continue
            record, commits, gaps = _pull_request(
                session, summary, key, repository_id, web, path, permissions)
            # Publish a pull request only after both of its lists were read.
            for commit in commits:
                records.setdefault(commit.key, commit)
            records[record.key] = record
            for collection, count, gap in gaps:
                cover(collection, key, count, gap)
            finished += 1
        if reason is None and known_records:
            for prior in known_records.values():
                if prior.kind != "pull_request" or prior.key in records:
                    continue
                number = _positive(prior.content["number"])
                if prior.key != (*scope, f"{repository_id}#{number}"):
                    continue
                try:
                    session.get(f"{path}/{number}")
                except GitHubError as error:
                    if error.http_status != 404:
                        raise
                    unavailable.append(prior.key)
                else:
                    reason = "inconsistent"  # Listed pages missed a PR that still exists.
        cover("pull_requests", repository.key, finished, reason)
    except GitHubError as error:
        if error.code in ("inaccessible", "unsupported_scope"):
            raise
        failure = error
    except (KeyError, TypeError, ValueError):
        failure = GitHubError("invalid_response")
    if failure is not None:
        done = sum(r.kind == "pull_request" for r in records.values())
        cover("pull_requests", repository.key, done, failure.code)

    return ImportResult(
        scope, repository.key, tuple(records.values()), tuple(coverage), limits,
        session.requests, started, session.now(),
        failure.code if failure else None,
        failure.reset_at if failure else None,
        failure.retry_after if failure else None, reused,
        tuple(unavailable) if failure is None else ())


def _pull_summary(item: Any, repository_id: str) -> dict[str, Any]:
    if str(item["base"]["repo"]["id"]) != repository_id:
        raise ValueError("pull request belongs to another repository")
    state = item["state"]
    if state not in ("open", "closed"):
        raise ValueError("unknown pull request state")
    merged_at = None if item["merged_at"] is None else _time(item["merged_at"])
    return {
        "repositoryId": repository_id,
        "number": _positive(item["number"]),
        "title": _string(item["title"]),
        "author": _login(item["user"]),
        "state": "merged" if merged_at else state,
        "createdAt": _time(item["created_at"]),
        "updatedAt": _time(item["updated_at"]),
        "mergedAt": merged_at,
        "headRevision": _sha(item["head"]["sha"]),
        "baseRevision": _sha(item["base"]["sha"]),
    }


def _reuse_pull(
    key: SourceKey, summary: Mapping[str, Any], permissions: frozenset[str],
    saved: Mapping[SourceKey, SourceRecord] | None,
) -> tuple[SourceRecord, list[SourceRecord]] | None:
    if saved is None:
        return None
    record = saved.get(key)
    if (record is None or record.kind != "pull_request" or record.permissions != permissions
            or record.metadata.get("commitsComplete") is not True
            or record.metadata.get("changedPathsComplete") is not True
            or not isinstance(record.content, Mapping)
            or any(record.content.get(field) != value for field, value in summary.items())):
        return None
    shas = record.content.get("commits")
    if not isinstance(shas, tuple) or not isinstance(record.content.get("changes"), tuple):
        return None
    commits = []
    for sha in shas:
        commit = saved.get((*key[:2], f"{summary['repositoryId']}@{sha}"))
        if commit is None or commit.kind != "commit" or commit.permissions != permissions:
            return None
        commits.append(commit)
    return record, commits


def _pull_request(
    session: _Session, summary: dict[str, Any], key: SourceKey, repository_id: str, web: str,
    path: str, permissions: frozenset[str],
) -> tuple[SourceRecord, list[SourceRecord], list[tuple[str, int, str | None]]]:
    number = summary["number"]
    head = summary["headRevision"]
    uri = f"{web}/pull/{number}"
    limits = session.limits

    raw_commits, commit_gap = session.pages(
        f"{path}/{number}/commits", COMMITS_CAP, limits.max_pages)
    if len(raw_commits) >= COMMITS_CAP:
        commit_gap = "provider_cap"
    observed = session.now()
    commits: dict[str, SourceRecord] = {}
    for raw in raw_commits:
        sha = _sha(raw["sha"])
        if sha in commits:
            commit_gap = commit_gap or "inconsistent"
            continue
        committed = _time(raw["commit"]["committer"]["date"])
        # Only facts fixed by the commit ID. The account link can change.
        content = {"repositoryId": repository_id, "sha": sha, "committedAt": committed}
        commits[sha] = SourceRecord(
            (*key[:2], f"{repository_id}@{sha}"), "commit", f"{web}/commit/{sha}", sha,
            committed, observed, content, {"author": _login(raw["author"])}, permissions)
    if commit_gap is None and head not in commits:
        commit_gap = "inconsistent"  # the branch moved after the PR was listed

    raw_files, file_gap = session.pages(
        f"{path}/{number}/files", FILES_CAP, limits.max_pages)
    if len(raw_files) >= FILES_CAP:
        file_gap = "provider_cap"
    changes: dict[str, dict[str, str]] = {}
    for raw in raw_files:
        name = _string(raw["filename"])
        if raw["status"] not in _FILE_STATUS:
            raise ValueError("unknown file status")
        if name in changes:
            file_gap = file_gap or "inconsistent"
        # An allow list: patches, blob links and line counts are discarded.
        change = {"path": name, "changeType": raw["status"]}
        if "previous_filename" in raw:
            change["previousPath"] = _string(raw["previous_filename"])
        changes[name] = change

    content = {
        **summary,
        "commits": list(commits),
        "changes": list(changes.values()),
        "commitsUri": uri + "/commits",
        "filesUri": uri + "/files",
    }
    record = SourceRecord(
        key, "pull_request", uri, _digest(content), summary["updatedAt"], session.now(), content,
        {"commitsComplete": commit_gap is None, "changedPathsComplete": file_gap is None},
        permissions)
    gaps = [("commits", len(commits), commit_gap), ("changed_paths", len(changes), file_gap)]
    return record, list(commits.values()), gaps
