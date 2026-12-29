"""Replay a version 1 JSON fixture through the offline connector boundary."""

import json
from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace
from pathlib import Path
from types import MappingProxyType
from typing import Any

from .connector import Batch, Change, Coverage, FixtureHeader
from .contracts import Scope, SourceKey, SourceRecord, validate_revisions


def _object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON field {key}")
        result[key] = value
    return result


def _nonfinite(value: str) -> None:
    raise ValueError("non-finite JSON number")


def _array(value: object) -> list[Any]:
    if not isinstance(value, list):
        raise ValueError("expected JSON array")
    return value


def _allow(value: object) -> frozenset[str]:
    values = _array(value)
    if any(not isinstance(item, str) for item in values) or len(set(values)) != len(values):
        raise ValueError("permissions must be distinct principal IDs")
    return frozenset(values)


def _fields(value: object, required: set[str], optional: set[str] | None = None):
    if not isinstance(value, dict) or not required <= value.keys():
        raise ValueError("missing required fixture fields")
    if value.keys() - required - (optional or set()):
        raise ValueError("unexpected fixture fields")
    return value


def _coverage(raw: object) -> Coverage:
    row = _fields(raw, {"collection", "complete", "observedAt"}, {"parentId", "permissions"})
    parent = row.get("parentId")
    if parent is not None:
        tenant, instance, kind, local = _array(parent)
        parent = (tenant, instance, kind, tuple(_array(local)))
    return Coverage(row["collection"], row["complete"], row["observedAt"], parent,
                    _allow(row.get("permissions", [])))


def _change(raw: object) -> Change:
    row = _fields(raw, {"sequence", "key", "op"}, {"record", "allow"})
    key = tuple(_array(row["key"]))
    op = row["op"]
    payloads = row.keys() - {"sequence", "key", "op"}
    if op == "upsert" and payloads == {"record"}:
        data = _fields(row["record"],
                       {"kind", "uri", "revision", "sourceTime", "observedAt", "content", "metadata"},
                       {"permissions"})
        record = SourceRecord(key, data["kind"], data["uri"], data["revision"],
                              data["sourceTime"], data["observedAt"], data["content"],
                              data["metadata"], _allow(data.get("permissions", [])))
        return Change(row["sequence"], key, op, record=record)
    if op == "permissions" and payloads == {"allow"}:
        return Change(row["sequence"], key, op, allow=_allow(row["allow"]))
    if op == "delete" and not payloads:
        return Change(row["sequence"], key, op)
    raise ValueError("invalid operation or payload")


@dataclass(frozen=True)
class JsonFixtureConnector:
    header: FixtureHeader
    changes: tuple[Change, ...]

    @classmethod
    def load(cls, path: Path) -> "JsonFixtureConnector":
        try:
            raw = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_object,
                             parse_constant=_nonfinite)
            doc = _fields(raw, {"schemaVersion", "scope", "asOf", "coverage", "changes"})
            header = FixtureHeader(doc["schemaVersion"], tuple(_array(doc["scope"])),
                                   doc["asOf"], tuple(map(_coverage, _array(doc["coverage"]))))
            changes = []
            for index, row in enumerate(_array(doc["changes"]), 1):
                try:
                    changes.append(_change(row))
                except (TypeError, ValueError) as exc:
                    raise ValueError(f"change {index}: {exc}") from exc
            stream = tuple(changes)
            Batch(stream, len(stream), True).validate(header.scope, 0, max(1, len(stream)))
            validate_revisions(change.record for change in stream if change.record is not None)
            return cls(header, stream)
        except (OSError, TypeError, ValueError) as exc:
            raise ValueError(f"invalid fixture {path.name}: {exc}") from exc

    def read(self, scope: Scope, after: int, limit: int) -> Batch:
        if scope != self.header.scope:
            raise ValueError("unconfigured fixture scope")
        if type(after) is not int or not 0 <= after <= len(self.changes):
            raise ValueError("invalid checkpoint")
        if type(limit) is not int or limit < 1:
            raise ValueError("invalid limit")
        page = self.changes[after:after + limit]
        next_checkpoint = after + len(page)
        return Batch(page, next_checkpoint, next_checkpoint == len(self.changes))

    def replay(
        self, *, page_size: int = 20,
        validate_record: Callable[[SourceRecord, Mapping[SourceKey, SourceRecord]], None] | None = None,
    ) -> Mapping[SourceKey, SourceRecord]:
        """Build a snapshot privately, exposing it only after the terminal page."""
        records: dict[SourceKey, SourceRecord] = {}
        after = 0
        while True:
            page = self.read(self.header.scope, after, page_size)
            page.validate(self.header.scope, after, page_size)
            for change in page.changes:
                if change.record is not None:
                    if validate_record is not None:
                        validate_record(change.record, MappingProxyType(records))
                    records[change.key] = change.record
                elif change.op == "permissions":
                    if change.key not in records or change.allow is None:
                        raise ValueError("permissions change requires an existing record")
                    records[change.key] = replace(records[change.key], permissions=change.allow)
                else:
                    records.pop(change.key, None)
            if page.done:
                if validate_record is not None:
                    for record in records.values():
                        validate_record(record, MappingProxyType(records))
                return MappingProxyType(records)
            after = page.next
