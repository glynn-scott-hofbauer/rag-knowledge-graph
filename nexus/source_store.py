"""Durable source batches for a trusted local import runner."""

import hashlib
import json
import sqlite3
from collections.abc import Iterator, Mapping
from contextlib import closing, contextmanager
from dataclasses import dataclass
from pathlib import Path

from .connector import Batch, Change
from .contracts import JSON, Scope, SourceKey, SourceRecord, _parts, _text


@dataclass(frozen=True)
class ImportProgress:
    checkpoint: int = 0
    done: bool = False


@dataclass(frozen=True)
class SourceSnapshot:
    progress: ImportProgress
    records: tuple[SourceRecord, ...]
    report: JSON = None
    withdrawn: frozenset[SourceKey] = frozenset()


_SCHEMA = """
CREATE TABLE IF NOT EXISTS progress (
    tenant TEXT, connector TEXT, checkpoint INTEGER NOT NULL, done INTEGER NOT NULL,
    PRIMARY KEY (tenant, connector)
);
CREATE TABLE IF NOT EXISTS import_reports (
    tenant TEXT, connector TEXT, payload TEXT NOT NULL,
    PRIMARY KEY (tenant, connector)
);
CREATE TABLE IF NOT EXISTS withdrawn_records (
    tenant TEXT, connector TEXT, external_id TEXT,
    PRIMARY KEY (tenant, connector, external_id)
);
CREATE TABLE IF NOT EXISTS records (
    tenant TEXT, connector TEXT, external_id TEXT, payload TEXT NOT NULL,
    PRIMARY KEY (tenant, connector, external_id)
);
CREATE TABLE IF NOT EXISTS revisions (
    tenant TEXT, connector TEXT, external_id TEXT, revision TEXT, fingerprint BLOB NOT NULL,
    PRIMARY KEY (tenant, connector, external_id, revision)
);
CREATE TABLE IF NOT EXISTS changes (
    tenant TEXT, connector TEXT, sequence INTEGER, fingerprint BLOB NOT NULL,
    PRIMARY KEY (tenant, connector, sequence)
);
"""


def _plain_json(value: JSON, *, normalize_zero: bool = False) -> JSON:
    if isinstance(value, Mapping):
        return {key: _plain_json(item, normalize_zero=normalize_zero) for key, item in value.items()}
    if isinstance(value, tuple):
        return [_plain_json(item, normalize_zero=normalize_zero) for item in value]
    if normalize_zero and type(value) is float and value == 0:
        return 0.0
    return value


def _encode(value: JSON) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _fingerprint(value: JSON) -> bytes:
    return hashlib.sha256(_encode(value).encode("ascii")).digest()


def _payload(record: SourceRecord) -> dict[str, JSON]:
    return {
        "kind": record.kind,
        "uri": record.uri,
        "revision": record.revision,
        "source_time": record.source_time,
        "observed_at": record.observed_at,
        "content": _plain_json(record.content),
        "metadata": _plain_json(record.metadata),
        "permissions": sorted(record.permissions),
    }


def _progress(db: sqlite3.Connection, scope: Scope) -> ImportProgress:
    row = db.execute(
        "SELECT checkpoint, done FROM progress WHERE tenant = ? AND connector = ?", scope
    ).fetchone()
    return ImportProgress(row[0], bool(row[1])) if row else ImportProgress()


class SourceStore:
    """A file-backed store with one ordered change stream per scope."""

    def __init__(self, path: str | Path) -> None:
        self._path = Path(path).absolute()
        with closing(sqlite3.connect(self._path)) as db:
            db.executescript(_SCHEMA)

    @contextmanager
    def _transaction(self, *, write: bool = False) -> Iterator[sqlite3.Connection]:
        with closing(sqlite3.connect(self._path)) as db, db:
            if write:
                db.execute("PRAGMA synchronous = FULL")
            db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            yield db

    def progress(self, scope: Scope) -> ImportProgress:
        """Return the durable position from which the runner can resume."""
        _parts(scope, 2)
        _text(*scope)
        with self._transaction() as db:
            return _progress(db, scope)

    def scopes(self, tenant: str) -> tuple[Scope, ...]:
        """List the scopes a trusted runner has imported for one tenant."""
        _text(tenant)
        with self._transaction() as db:
            rows = db.execute("SELECT tenant, connector FROM progress WHERE tenant = ? ORDER BY connector", (tenant,))
            return tuple((row[0], row[1]) for row in rows)

    def snapshot(self, scope: Scope) -> SourceSnapshot:
        """Return current records and progress together for the trusted runner."""
        _parts(scope, 2)
        _text(*scope)
        with self._transaction() as db:
            progress = _progress(db, scope)
            rows = db.execute(
                """SELECT external_id, payload FROM records
                   WHERE tenant = ? AND connector = ? ORDER BY external_id""",
                scope,
            )
            records = []
            for external_id, payload in rows:
                fields = json.loads(payload)
                fields["permissions"] = frozenset(fields["permissions"])
                records.append(SourceRecord(key=(*scope, external_id), **fields))
            report = db.execute(
                "SELECT payload FROM import_reports WHERE tenant = ? AND connector = ?", scope
            ).fetchone()
            withdrawn = db.execute(
                "SELECT external_id FROM withdrawn_records WHERE tenant = ? AND connector = ?", scope
            )
            return SourceSnapshot(progress, tuple(records), json.loads(report[0]) if report else None,
                                  frozenset((*scope, row[0]) for row in withdrawn))

    def apply(
        self, scope: Scope, after: int, limit: int, batch: Batch, *, report: JSON = None,
    ) -> ImportProgress:
        """Validate and commit a page or confirm the replay of a committed prefix."""
        batch.validate(scope, after, limit)
        with self._transaction(write=True) as db:
            current = _progress(db, scope)
            if report is not None and (after != current.checkpoint or not batch.done):
                raise ValueError("import report requires a terminal batch at the current checkpoint")
            if after > current.checkpoint:
                raise ValueError("batch starts after the committed checkpoint")

            for change in batch.changes:
                payload = _payload(change.record) if change.record is not None else None
                # Include the entire event, including its policy and observation metadata.
                fingerprint = _fingerprint([
                    change.key, change.op, payload,
                    sorted(change.allow) if change.allow is not None else None,
                ])
                position = (*scope, change.sequence)
                if change.sequence <= current.checkpoint:
                    committed = db.execute(
                        """SELECT fingerprint FROM changes
                           WHERE tenant = ? AND connector = ? AND sequence = ?""",
                        position,
                    ).fetchone()
                    if committed != (fingerprint,):
                        raise ValueError("conflicting replay at committed sequence")
                    continue
                self._apply_change(db, change, payload)
                db.execute("INSERT INTO changes VALUES (?, ?, ?, ?)", (*position, fingerprint))

            if batch.next < current.checkpoint or (
                batch.next == current.checkpoint and batch.changes
            ):
                return current

            db.execute(
                """INSERT INTO progress VALUES (?, ?, ?, ?)
                   ON CONFLICT (tenant, connector) DO UPDATE SET
                       checkpoint = excluded.checkpoint, done = excluded.done""",
                (*scope, batch.next, batch.done),
            )
            if report is not None:
                db.execute(
                    """INSERT INTO import_reports VALUES (?, ?, ?)
                       ON CONFLICT (tenant, connector) DO UPDATE SET payload = excluded.payload""",
                    (*scope, _encode(report)),
                )
            elif batch.next != current.checkpoint or batch.done != current.done:
                db.execute("DELETE FROM import_reports WHERE tenant = ? AND connector = ?", scope)
            return ImportProgress(batch.next, batch.done)

    @staticmethod
    def _apply_change(
        db: sqlite3.Connection, change: Change, payload: dict[str, JSON] | None
    ) -> None:
        if change.op == "upsert":
            record = change.record
            assert record is not None and payload is not None
            version = (*change.key, record.revision)
            fingerprint = _fingerprint(_plain_json(record.content, normalize_zero=True))
            committed = db.execute(
                """SELECT fingerprint FROM revisions
                   WHERE tenant = ? AND connector = ? AND external_id = ? AND revision = ?""",
                version,
            ).fetchone()
            if committed is None:
                db.execute("INSERT INTO revisions VALUES (?, ?, ?, ?, ?)", (*version, fingerprint))
            elif committed != (fingerprint,):
                raise ValueError("conflicting content for one revision")
            db.execute(
                """INSERT INTO records VALUES (?, ?, ?, ?)
                   ON CONFLICT (tenant, connector, external_id) DO UPDATE SET
                       payload = excluded.payload""",
                (*change.key, _encode(payload)),
            )
            db.execute(
                "DELETE FROM withdrawn_records WHERE tenant = ? AND connector = ? AND external_id = ?",
                change.key,
            )
        elif change.op == "permissions":
            assert change.allow is not None
            row = db.execute(
                "SELECT payload FROM records WHERE tenant = ? AND connector = ? AND external_id = ?",
                change.key,
            ).fetchone()
            if row is None:
                raise ValueError("permissions change requires an existing record")
            fields = json.loads(row[0])
            fields["permissions"] = sorted(change.allow)
            db.execute(
                """UPDATE records SET payload = ?
                   WHERE tenant = ? AND connector = ? AND external_id = ?""",
                (_encode(fields), *change.key),
            )
        else:
            db.execute(
                "DELETE FROM records WHERE tenant = ? AND connector = ? AND external_id = ?",
                change.key,
            )
            db.execute("INSERT OR IGNORE INTO withdrawn_records VALUES (?, ?, ?)", change.key)
