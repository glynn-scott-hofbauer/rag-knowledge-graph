"""Bounded, anonymous, read-only import of one public GitHub repository.

See docs/github-adapter.md for the output and the boundary with storage.
"""

import http.client
import json
import re
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from hashlib import sha256
from typing import Any

from .contracts import Scope, SourceKey, SourceRecord, _parts, _permissions, _text
from .references import read_references

API = "https://api.github.com"
API_VERSION = "2026-03-10"
MAX_BODY_BYTES = 10_000_000
TIMEOUT_SECONDS = 15
# Documented provider maxima. Reaching one means the list may be cut short.
FILES_CAP = 3000
COMMITS_CAP = 250
# Direct reads for referenced numbers that the issue list does not settle.
MAX_ISSUE_LOOKUPS = 5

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

    collection: str  # "pull_requests", "commits", "changed_paths" or "issues"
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
    unavailable_issues: tuple[SourceKey, ...] = ()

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
            summary = _pull_summary(item, repository_id, full_name)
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

    def cover_issues(settled: set[int], gap: str) -> None:
        for key, numbers in _referenced({**(known_records or {}), **records}).items():
            if key not in unavailable and numbers:
                cover("issues", key, len(numbers & settled), None if numbers <= settled else gap)

    gone: list[SourceKey] = []
    if failure is None:
        try:
            issues, settled = _issues(session, repository, full_name, records, known_records or {},
                                      permissions, gone)
            records.update((issue.key, issue) for issue in issues)
            cover_issues(settled, "item_limit")
        except GitHubError as error:
            if error.code in ("inaccessible", "unsupported_scope"):
                raise
            # Pull requests are already complete. A spent request budget only leaves issues unread.
            if error.code == "request_limit":
                cover_issues(set(), error.code)
            else:
                failure = error
        except (KeyError, TypeError, ValueError):
            failure = GitHubError("invalid_response")

    return ImportResult(
        scope, repository.key, tuple(records.values()), tuple(coverage), limits,
        session.requests, started, session.now(),
        failure.code if failure else None,
        failure.reset_at if failure else None,
        failure.retry_after if failure else None, reused,
        tuple(unavailable) if failure is None else (),
        tuple(gone) if failure is None else ())


def _referenced(records: Mapping[SourceKey, SourceRecord]) -> dict[SourceKey, set[int]]:
    return {key: {reference["number"] for reference in record.content.get("references", ())}
            for key, record in records.items() if record.kind == "pull_request"}


def _issue(raw: Any, repository: SourceRecord, observed: str, permissions: frozenset[str]) -> SourceRecord:
    number, state = _positive(raw["number"]), raw["state"]
    if state not in ("open", "closed"):
        raise ValueError("unknown issue state")
    reason = raw.get("state_reason")
    repository_id = repository.key[2]
    content = {
        "repositoryId": repository_id, "number": number, "title": _string(raw["title"]),
        "author": _login(raw["user"]), "state": state,
        "stateReason": None if reason is None else _string(reason),
        "createdAt": _time(raw["created_at"]), "updatedAt": _time(raw["updated_at"]),
        "closedAt": None if raw["closed_at"] is None else _time(raw["closed_at"]),
    }
    return SourceRecord((*repository.key[:2], f"{repository_id}/issues/{number}"), "issue",
                        f"{repository.uri}/issues/{number}", _digest(content), content["updatedAt"],
                        observed, content, {}, permissions)


def _issues(
    session: _Session, repository: SourceRecord, full_name: str,
    records: Mapping[SourceKey, SourceRecord], known: Mapping[SourceKey, SourceRecord],
    permissions: frozenset[str], gone: list[SourceKey],
) -> tuple[list[SourceRecord], set[int]]:
    """Read the issues that pull requests refer to, and say which numbers are settled.

    Pull requests share the number sequence. A number that turns out to be one is settled
    and gives no issue. Missing issues that were stored before are appended to `gone`.
    """
    current = {**known, **records}
    stored = {r.content["number"]: r for r in known.values() if r.kind == "issue"}
    wanted = set().union(*_referenced(current).values())
    if not wanted and not stored:
        return [], set()
    pulls = {r.content["number"] for r in current.values() if r.kind == "pull_request"}
    path = f"/repos/{full_name}/issues"
    try:
        listed, more = session.get(f"{path}?state=all&sort=updated&direction=desc&per_page=100&page=1")
    except GitHubError as error:
        if error.http_status != 410:
            raise
        gone.extend(r.key for r in stored.values())  # the repository turned its issues off
        return [], wanted
    if not isinstance(listed, list):
        raise ValueError("expected a list")
    observed = session.now()
    settled, issues = set(pulls), []
    for raw in listed:
        number = _positive(raw["number"])
        settled.add(number)
        if number in wanted and "pull_request" not in raw:
            issues.append(_issue(raw, repository, observed, permissions))
    if more:
        settled |= stored.keys()  # not among the latest updates, so the stored copy stands
        pending = wanted - settled
    else:
        settled |= wanted - stored.keys()  # the whole list was read, so the number is not an issue
        pending = stored.keys() - settled
    closing = {ref["number"] for r in current.values() if r.kind == "pull_request"
               for ref in r.content.get("references", ()) if ref["relation"] == "closes"}
    for number in sorted(pending, key=lambda n: (n not in closing, n))[:MAX_ISSUE_LOOKUPS]:
        try:
            raw, _ = session.get(f"{path}/{number}")
        except GitHubError as error:
            if error.code == "request_limit":
                break
            # A deleted issue answers 404 or 410 and a transferred one redirects.
            if error.http_status not in (404, 410) and error.code != "unsupported_scope":
                raise
            if number in stored:
                gone.append(stored[number].key)
        else:
            if _positive(raw["number"]) != number:
                raise ValueError("unexpected issue")
            if number in wanted and "pull_request" not in raw:
                issues.append(_issue(raw, repository, session.now(), permissions))
        settled.add(number)
    return issues, settled


def _pull_summary(item: Any, repository_id: str, full_name: str) -> dict[str, Any]:
    if str(item["base"]["repo"]["id"]) != repository_id:
        raise ValueError("pull request belongs to another repository")
    state = item["state"]
    if state not in ("open", "closed"):
        raise ValueError("unknown pull request state")
    body = item.get("body")
    if body is not None and not isinstance(body, str):
        raise ValueError("invalid pull request description")
    references, complete = read_references(body, full_name)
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
        "references": references,
        "referencesComplete": complete,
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
            or any(record.content.get(field) != value for field, value in summary.items()
                   if not field.startswith("references"))):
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
    if "references" not in record.content:
        # Saved before references were read. They come from the list, so no detail is stale.
        content = {**summary, "commits": list(shas), "changes": [dict(c) for c in record.content["changes"]],
                   "commitsUri": record.content["commitsUri"], "filesUri": record.content["filesUri"]}
        record = replace(record, revision=_digest(content), content=content)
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
