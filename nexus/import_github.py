"""Run or inspect a bounded, anonymous public GitHub import."""

import argparse
import json
import sqlite3
from collections import Counter
from collections.abc import Callable, Mapping
from dataclasses import asdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .connector import Batch, Change
from .contracts import JSON, Reader, Scope, SourceKey, SourceRecord
from .github import GitHubError, ImportResult, Limits, import_repository
from .source_store import SourceSnapshot, SourceStore

TENANT = "nexus-local"
# The person running the local commands. Imports grant this reader explicitly.
LOCAL_READER = Reader(TENANT, "local-owner")

_RETRYABLE = {"unavailable", "rate_limited", "request_limit"}


def repository_scope(repository: str) -> Scope:
    return TENANT, f"github-public:{repository.lower()}"


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _retry_at(code: str, reset: str | None, retry_after: int | None, now: datetime) -> str:
    delay = retry_after if retry_after is not None else {"unavailable": 5, "rate_limited": 60}.get(code, 0)
    max_delay = (datetime.max.replace(tzinfo=timezone.utc) - now).days * 86400
    earliest = now + timedelta(seconds=min(max_delay, max(0, delay)))
    if reset is not None:
        earliest = max(earliest, datetime.fromisoformat(reset))
    return earliest.isoformat()


def _rows(snapshot: SourceSnapshot) -> dict:
    return {
        "progress": asdict(snapshot.progress),
        "last_committed_import": snapshot.report,
        "counts": dict(Counter(r.kind for r in snapshot.records)),
        "records": [
            {"key": r.key, "kind": r.kind, "url": r.uri, "revision": r.revision,
             "source_time": r.source_time, "observed_at": r.observed_at}
            for r in snapshot.records
        ],
    }


def _replaces(stored: SourceRecord | None, incoming: SourceRecord) -> bool:
    if stored is None:
        return True
    if incoming.source_time < stored.source_time:
        return False
    if incoming.kind == "pull_request":
        fields = ("commitsComplete", "changedPathsComplete")
        if any(stored.metadata.get(field) is True and incoming.metadata.get(field) is not True
               for field in fields):
            return False
    return (stored.revision, stored.uri, stored.source_time, stored.metadata, stored.permissions) != (
        incoming.revision, incoming.uri, incoming.source_time, incoming.metadata, incoming.permissions
    )


def _commit_keys(record: SourceRecord | None) -> set[SourceKey]:
    if record is None or record.kind != "pull_request" or not isinstance(record.content, Mapping):
        return set()
    repository = record.content.get("repositoryId")
    shas = record.content.get("commits")
    if not isinstance(repository, str) or not isinstance(shas, tuple):
        return set()
    return {(*record.key[:2], f"{repository}@{sha}") for sha in shas if isinstance(sha, str)}


def _issue_keys(record: SourceRecord) -> set[SourceKey]:
    if record.kind != "pull_request" or not isinstance(record.content, Mapping):
        return set()
    return {(*record.key[:2], f"{record.content['repositoryId']}/issues/{reference['number']}")
            for reference in record.content.get("references", ())}


def _commit_batch(
    store: SourceStore, scope: Scope, after: int, changes: list[Change], report: JSON,
) -> None:
    end = after + len(changes)
    store.apply(scope, after, max(1, len(changes)), Batch(tuple(changes), end, True), report=report)


def run_import(
    store: SourceStore, repo: str, scope: Scope, limits: Limits,
    *, fetch: Callable[..., ImportResult] = import_repository, refresh: bool = False,
    clock: Callable[[], datetime] = _utc_now, permissions: frozenset[str] = frozenset(),
) -> dict:
    """Import one scope. `permissions` becomes the allow set of every current record in it."""
    before = store.snapshot(scope)
    originals = {record.key: record for record in before.records}
    repo_id = next((r.key[-1] for r in before.records if r.kind == "repository"), None)
    prior_report = before.report if isinstance(before.report, dict) else {}
    scope_unavailable = prior_report.get("scope_status") == "unavailable"
    if repo_id is None and isinstance(prior_report.get("repository_id"), str):
        repo_id = prior_report["repository_id"]
    if prior_report:
        retry_at = prior_report.get("retry_at")
        if isinstance(retry_at, str) and clock() < datetime.fromisoformat(retry_at):
            return {"status": "paused", "failure": before.report["failure"],
                    "coverage_complete": False, "retry_at": retry_at,
                    "scope_status": "unavailable" if scope_unavailable else "stale",
                    "retained_checkpoint": before.progress.checkpoint}

    options = {"reusable_records": originals} if refresh else {}
    try:
        result = fetch(repo, scope=scope, expected_repository_id=repo_id, limits=limits,
                       known_records=originals, permissions=permissions, **options)
    except GitHubError as error:
        failure = {"status": "failed", "failure": error.code, "coverage_complete": False,
                   "limits": asdict(limits), "reset_at": error.reset_at, "retry_after": error.retry_after,
                   "retained_checkpoint": before.progress.checkpoint}
        after = before.progress.checkpoint
        if error.code in {"inaccessible", "unsupported_scope"} and (repo_id or originals):
            failure.update(status="unavailable", scope_status="unavailable", repository_id=repo_id,
                           withdrawn=len(originals))
            removals = [Change(after + index, key, "delete")
                        for index, key in enumerate(sorted(originals), 1)]
            _commit_batch(store, scope, after, removals, failure)
            return {**failure, **_rows(store.snapshot(scope))}
        failure["scope_status"] = "unavailable" if scope_unavailable else "stale"
        if refresh and error.code in _RETRYABLE:
            retry_at = _retry_at(error.code, error.reset_at, error.retry_after, clock())
            failure.update(status="paused", retry_at=retry_at, repository_id=repo_id)
            _commit_batch(store, scope, after, [], failure)
        return failure

    attempt = {
        "scope": result.scope, "repository": result.repository, "limits": asdict(result.limits),
        "started_at": result.started_at, "finished_at": result.finished_at, "requests": result.requests,
        "coverage": [asdict(row) for row in result.coverage], "coverage_complete": result.complete,
        "failure": result.failure, "reset_at": result.reset_at, "retry_after": result.retry_after,
        "reused_pull_requests": result.reused_pull_requests,
    }
    if result.failure and not (refresh and result.failure in _RETRYABLE):
        return {"status": "failed", **attempt, "retained_checkpoint": before.progress.checkpoint,
                "scope_status": "unavailable" if scope_unavailable else "stale"}
    if result.failure:
        attempt["retry_at"] = _retry_at(result.failure, result.reset_at, result.retry_after, clock())

    changes = []
    retained = []
    projected = dict(originals)
    after = before.progress.checkpoint
    if result.failure and (scope_unavailable or any(r.key in before.withdrawn for r in result.records)):
        report = {**attempt, "scope_status": "unavailable" if scope_unavailable else "stale",
                  "repository_id": repo_id}
        _commit_batch(store, scope, after, changes, report)
        return {"status": "paused", "upserts": 0, **_rows(store.snapshot(scope))}
    for record in result.records:
        stored = originals.get(record.key)
        if _replaces(stored, record):
            changes.append(Change(after + len(changes) + 1, record.key, "upsert", record=record))
            projected[record.key] = record
        elif stored and stored.revision != record.revision:
            retained.append(record.key)
    withdrawn = {*result.unavailable_pull_requests, *result.unavailable_issues} if result.failure is None else set()
    for key in withdrawn:
        projected.pop(key, None)
    if result.failure is None:
        remaining_commits = set().union(*(_commit_keys(record) for record in projected.values()))
        withdrawn.update(key for key, record in projected.items()
                          if record.kind == "commit" and key not in remaining_commits)
        # An issue is kept only while a stored pull request refers to it.
        remaining_issues = set().union(*(_issue_keys(record) for record in projected.values()))
        withdrawn.update(key for key, record in projected.items()
                          if record.kind == "issue" and key not in remaining_issues)
    # Grants apply to the whole scope, including records this window did not re-read
    # and revisions that a truncated read could not replace.
    for key, record in sorted(projected.items()):
        if key not in withdrawn and record.permissions != permissions:
            changes.append(Change(after + len(changes) + 1, key, "permissions", allow=permissions))
    for key in sorted(withdrawn):
        changes.append(Change(after + len(changes) + 1, key, "delete"))

    report = {**attempt, "retained_previous_revisions": retained,
              "withdrawn": len(withdrawn), "scope_status": "stale" if result.failure else "observed",
              "records_outside_observed_window": len(projected.keys() - withdrawn - {r.key for r in result.records})}
    _commit_batch(store, scope, after, changes, report)
    status = "paused" if result.failure else "committed"
    return {"status": status, "upserts": sum(c.op == "upsert" for c in changes), **_rows(store.snapshot(scope))}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("import", "refresh", "inspect"))
    parser.add_argument("repository", help="public GitHub repository in owner/name form")
    parser.add_argument("--db", type=Path, required=True, help="SQLite file in an existing local directory")
    defaults = Limits()
    parser.add_argument("--max-pull-requests", type=int, default=defaults.max_pull_requests)
    parser.add_argument("--per-page", type=int, default=defaults.per_page)
    parser.add_argument("--max-pages", type=int, default=defaults.max_pages)
    parser.add_argument("--max-requests", type=int, default=defaults.max_requests)
    args = parser.parse_args(argv)
    repo = args.repository.lower()
    scope = repository_scope(repo)
    try:
        limits = Limits(args.max_pull_requests, args.per_page, args.max_pages, args.max_requests)
        if args.action == "inspect" and not args.db.is_file():
            result = {"status": "unavailable", "scope": scope}
        else:
            store = SourceStore(args.db)
            if args.action in {"import", "refresh"}:
                result = run_import(store, repo, scope, limits, refresh=args.action == "refresh",
                                    permissions=frozenset({LOCAL_READER.principal}))
            else:
                snapshot = store.snapshot(scope)
                report = snapshot.report if isinstance(snapshot.report, dict) else {}
                scope_status = report.get("scope_status")
                status = scope_status if scope_status in {"stale", "unavailable"} else "historical"
                result = {"status": status, "scope": scope, **_rows(snapshot)}
    except (ValueError, sqlite3.Error) as error:
        result = {"status": "failed", "failure": str(error), "coverage_complete": False}
    print(json.dumps(result, indent=2, ensure_ascii=True))
    return 1 if result["status"] in {"failed", "unavailable", "paused"} else 0


if __name__ == "__main__":
    raise SystemExit(main())
