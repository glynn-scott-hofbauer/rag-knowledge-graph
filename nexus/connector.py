"""In-process boundary for a single versioned fixture. No file I/O."""

from dataclasses import dataclass
from typing import Literal, Protocol

from .contracts import (
    EntityId,
    Scope,
    SourceKey,
    SourceRecord,
    _entity_id,
    _parts,
    _permissions,
    _source_key,
    _text,
    _timestamp,
)


@dataclass(frozen=True)
class Coverage:
    collection: str
    complete: bool
    observed_at: str
    parent_id: EntityId | None = None
    permissions: frozenset[str] = frozenset()

    def __post_init__(self) -> None:
        _text(self.collection)
        _timestamp(self.observed_at)
        _permissions(self.permissions)
        if type(self.complete) is not bool:
            raise ValueError("expected boolean completeness")
        if self.parent_id is not None:
            _entity_id(self.parent_id)


@dataclass(frozen=True)
class FixtureHeader:
    schema_version: int
    scope: Scope
    as_of: str
    coverage: tuple[Coverage, ...]

    def __post_init__(self) -> None:
        if type(self.schema_version) is not int or self.schema_version != 1:
            raise ValueError("unsupported fixture version")
        _parts(self.scope, 2)
        _text(*self.scope)
        _timestamp(self.as_of)
        if not isinstance(self.coverage, tuple):
            raise TypeError("expected coverage tuple")
        for entry in self.coverage:
            if not isinstance(entry, Coverage):
                raise TypeError("invalid coverage entry")
            if entry.parent_id is not None and entry.parent_id[:2] != self.scope:
                raise ValueError("cross-scope coverage")


@dataclass(frozen=True)
class Change:
    sequence: int
    key: SourceKey
    op: Literal["upsert", "permissions", "delete"]
    record: SourceRecord | None = None
    allow: frozenset[str] | None = None

    def __post_init__(self) -> None:
        if type(self.sequence) is not int or self.sequence < 1:
            raise ValueError("expected positive sequence number")
        _source_key(self.key)
        if self.op == "upsert":
            if not isinstance(self.record, SourceRecord) or self.record.key != self.key:
                raise ValueError("expected record with matching key")
            if self.allow is not None:
                raise ValueError("upsert uses the record policy")
        elif self.op == "permissions":
            if self.record is not None or self.allow is None:
                raise ValueError("expected only an allow set")
            _permissions(self.allow)
        elif self.op == "delete":
            if self.record is not None or self.allow is not None:
                raise ValueError("delete has no payload")
        else:
            raise ValueError("unknown operation")


@dataclass(frozen=True)
class Batch:
    changes: tuple[Change, ...]
    next: int
    done: bool

    def validate(self, scope: Scope, after: int, limit: int) -> None:
        """Check a page against the request before applying any changes."""
        _parts(scope, 2)
        _text(*scope)
        if type(after) is not int or after < 0 or type(limit) is not int or limit < 1:
            raise ValueError("invalid checkpoint or limit")
        if type(self.done) is not bool or type(self.next) is not int:
            raise ValueError("invalid page metadata")
        if not isinstance(self.changes, tuple) or len(self.changes) > limit:
            raise ValueError("invalid changes or page size")
        if not self.changes and not self.done:
            raise ValueError("empty nonterminal page")
        for expected, change in enumerate(self.changes, after + 1):
            if (
                not isinstance(change, Change)
                or change.key[:2] != scope
                or change.sequence != expected
            ):
                raise ValueError("expected contiguous changes in scope")
        if self.next != after + len(self.changes):
            raise ValueError("incorrect next checkpoint")


class FixtureConnector(Protocol):
    header: FixtureHeader

    def read(self, scope: Scope, after: int, limit: int) -> Batch:
        """Return changes strictly after the checkpoint, starting with 0."""
        ...
