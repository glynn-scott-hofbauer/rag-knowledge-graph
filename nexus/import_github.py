"""Run or inspect a bounded, anonymous public GitHub import."""

import argparse
import json
import sqlite3
from collections import Counter
from collections.abc import Callable
from dataclasses import asdict
from pathlib import Path

from .connector import Batch, Change
from .contracts import Scope, SourceRecord
from .github import GitHubError, ImportResult, Limits, import_repository
from .source_store import SourceSnapshot, SourceStore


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


def run_import(
    store: SourceStore, repo: str, scope: Scope, limits: Limits,
    *, fetch: Callable[..., ImportResult] = import_repository,
) -> dict:
    before = store.snapshot(scope)
    originals = {record.key: record for record in before.records}
    repo_id = next((r.key[-1] for r in before.records if r.kind == "repository"), None)
    try:
        result = fetch(repo, scope=scope, expected_repository_id=repo_id, limits=limits)
    except GitHubError as error:
        return {"status": "failed", "failure": error.code, "coverage_complete": False,
                "limits": asdict(limits), "reset_at": error.reset_at, "retry_after": error.retry_after,
                "retained_checkpoint": before.progress.checkpoint}

    attempt = {
        "scope": result.scope, "repository": result.repository, "limits": asdict(result.limits),
        "started_at": result.started_at, "finished_at": result.finished_at, "requests": result.requests,
        "coverage": [asdict(row) for row in result.coverage], "coverage_complete": result.complete,
        "failure": result.failure, "reset_at": result.reset_at, "retry_after": result.retry_after,
    }
    if result.failure:
        return {"status": "failed", **attempt, "retained_checkpoint": before.progress.checkpoint}

    changes = []
    retained = []
    for record in result.records:
        stored = originals.get(record.key)
        if _replaces(stored, record):
            changes.append(Change(before.progress.checkpoint + len(changes) + 1,
                                  record.key, "upsert", record=record))
        elif stored and stored.revision != record.revision:
            retained.append(record.key)
    next_checkpoint = before.progress.checkpoint + len(changes)
    report = {**attempt, "retained_previous_revisions": retained,
              "records_outside_observed_window": len(originals.keys() - {r.key for r in result.records})}
    store.apply(scope, before.progress.checkpoint, max(1, len(changes)),
                Batch(tuple(changes), next_checkpoint, True), report=report)
    return {"status": "committed", "upserts": len(changes), **_rows(store.snapshot(scope))}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("import", "inspect"))
    parser.add_argument("repository", help="public GitHub repository in owner/name form")
    parser.add_argument("--db", type=Path, required=True, help="SQLite file in an existing local directory")
    defaults = Limits()
    parser.add_argument("--max-pull-requests", type=int, default=defaults.max_pull_requests)
    parser.add_argument("--per-page", type=int, default=defaults.per_page)
    parser.add_argument("--max-pages", type=int, default=defaults.max_pages)
    parser.add_argument("--max-requests", type=int, default=defaults.max_requests)
    args = parser.parse_args(argv)
    repo = args.repository.lower()
    scope = ("nexus-local", f"github-public:{repo}")
    try:
        limits = Limits(args.max_pull_requests, args.per_page, args.max_pages, args.max_requests)
        if args.action == "inspect" and not args.db.is_file():
            result = {"status": "unavailable", "scope": scope}
        else:
            store = SourceStore(args.db)
            if args.action == "import":
                result = run_import(store, repo, scope, limits)
            else:
                result = {"status": "historical", "scope": scope, **_rows(store.snapshot(scope))}
    except (ValueError, sqlite3.Error) as error:
        result = {"status": "failed", "failure": str(error), "coverage_complete": False}
    print(json.dumps(result, indent=2, ensure_ascii=True))
    return 1 if result["status"] in {"failed", "unavailable"} else 0


if __name__ == "__main__":
    raise SystemExit(main())
