"""Version 1 records. IDs are scoped tuples, revisions are opaque strings."""

import math
import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime
from types import MappingProxyType
from typing import NamedTuple, TypeAlias

Scope: TypeAlias = tuple[str, str]  # tenant, connector instance
SourceKey: TypeAlias = tuple[str, str, str]  # scope + external ID
EntityId: TypeAlias = tuple[str, str, str, tuple[str | int, ...]]
EvidenceId: TypeAlias = tuple[SourceKey, str, str]  # key, revision, JSON Pointer
Scalar: TypeAlias = str | int | float | bool
JSON: TypeAlias = Scalar | None | Mapping[str, "JSON"] | list["JSON"] | tuple["JSON", ...]


class Reader(NamedTuple):
    """A trusted runner resolves a known identity to this pair, or None."""

    tenant: str
    principal: str


def _text(*values: object) -> None:
    if any(not isinstance(v, str) or not v.strip() for v in values):
        raise ValueError("expected nonempty text")


def _uri(value: str) -> None:
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9+.\-]*:\S+", value):
        raise ValueError("expected absolute URI")


def _timestamp(value: str) -> None:
    if not isinstance(value, str) or not re.fullmatch(
        r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z", value
    ):
        raise ValueError("expected UTC timestamp to the second")
    datetime.fromisoformat(value)


def _parts(key: tuple[object, ...], length: int) -> None:
    if not isinstance(key, tuple) or len(key) != length:
        raise ValueError("invalid ID shape")


def _source_key(key: SourceKey) -> None:
    _parts(key, 3)
    _text(*key)


def _entity_id(key: EntityId) -> None:
    _parts(key, 4)
    _text(*key[:3])
    local = key[3]
    if not isinstance(local, tuple) or not local:
        raise ValueError("expected nonempty local key")
    for part in local:
        if type(part) is not int:
            _text(part)


def _evidence_id(key: EvidenceId) -> None:
    _parts(key, 3)
    source, revision, pointer = key
    _source_key(source)
    _text(revision)
    if (
        not isinstance(pointer, str)
        or (pointer and not pointer.startswith("/"))
        or re.search(r"~(?![01])", pointer)
    ):
        raise ValueError("invalid JSON Pointer")


def _permissions(allow: frozenset[str]) -> None:
    if not isinstance(allow, frozenset):
        raise TypeError("expected a frozen allow set")
    _text(*allow)


def _freeze_object(value: Mapping[str, JSON]) -> Mapping[str, JSON]:
    if not isinstance(value, Mapping) or not all(isinstance(k, str) for k in value):
        raise ValueError("expected JSON object")
    return MappingProxyType({k: _freeze(v) for k, v in value.items()})


def _freeze(value: JSON) -> JSON:
    """Snapshot nested input so later edits cannot change a cited revision."""
    if isinstance(value, Mapping):
        return _freeze_object(value)
    if isinstance(value, (list, tuple)):
        return tuple(_freeze(item) for item in value)
    if value is None or type(value) in (str, bool, int):
        return value
    if type(value) is float and math.isfinite(value):
        return value
    raise ValueError("invalid JSON value")


@dataclass(frozen=True)
class SourceRecord:
    key: SourceKey
    kind: str
    uri: str
    revision: str
    source_time: str
    observed_at: str
    content: JSON
    metadata: Mapping[str, JSON]
    permissions: frozenset[str] = frozenset()

    def __post_init__(self) -> None:
        _source_key(self.key)
        _text(self.kind, self.revision)
        _uri(self.uri)
        _timestamp(self.source_time)
        _timestamp(self.observed_at)
        _permissions(self.permissions)
        object.__setattr__(self, "content", _freeze(self.content))
        object.__setattr__(self, "metadata", _freeze_object(self.metadata))

    def allows(self, reader: Reader | None, scope: Scope) -> bool:
        return (
            isinstance(reader, Reader)
            and self.key[:2] == scope
            and self.key[0] == reader.tenant
            and isinstance(reader.principal, str)
            and reader.principal in self.permissions
        )


def _same_content(a: JSON, b: JSON) -> bool:
    # Python equality alone equates true and 1, even inside objects and arrays.
    if isinstance(a, Mapping) and isinstance(b, Mapping):
        return a.keys() == b.keys() and all(_same_content(a[k], b[k]) for k in a)
    if isinstance(a, tuple) and isinstance(b, tuple):
        return len(a) == len(b) and all(_same_content(x, y) for x, y in zip(a, b))
    return type(a) is type(b) and a == b


def validate_revisions(records: Iterable[SourceRecord]) -> None:
    seen: dict[tuple[SourceKey, str], JSON] = {}
    for record in records:
        prior = seen.setdefault((record.key, record.revision), record.content)
        if prior is not record.content and not _same_content(prior, record.content):
            raise ValueError("conflicting content for one revision")


@dataclass(frozen=True)
class Entity:
    id: EntityId
    name: str
    aliases: tuple[str, ...]
    properties: Mapping[str, JSON]

    def __post_init__(self) -> None:
        _entity_id(self.id)
        _text(self.name)
        if not isinstance(self.aliases, tuple):
            raise TypeError("expected aliases tuple")
        _text(*self.aliases)
        object.__setattr__(self, "properties", _freeze_object(self.properties))


@dataclass(frozen=True)
class Evidence:
    id: EvidenceId
    original_uri: str
    permission_key: SourceKey
    extractor_version: str
    run_id: str

    def __post_init__(self) -> None:
        _evidence_id(self.id)
        _text(self.extractor_version, self.run_id)
        _uri(self.original_uri)
        if self.permission_key != self.id[0]:
            raise ValueError("evidence must use its source policy")

    def resolve(self, source: SourceRecord) -> JSON:
        """Check an internal reference against inline data. No URI is opened."""
        key, revision, pointer = self.id
        if (source.key, source.revision) != (key, revision):
            raise ValueError("evidence source or revision mismatch")
        value = source.content
        for token in pointer.split("/")[1:]:
            token = token.replace("~1", "/").replace("~0", "~")
            if isinstance(value, Mapping) and token in value:
                value = value[token]
            elif isinstance(value, tuple) and re.fullmatch(r"0|[1-9][0-9]*", token):
                index = int(token)
                if index >= len(value):
                    raise ValueError("unresolved evidence index")
                value = value[index]
            else:
                raise ValueError("unresolved evidence pointer")
        return value


@dataclass(frozen=True)
class Claim:
    subject_id: EntityId
    predicate: str
    evidence_ids: tuple[EvidenceId, ...]
    method: str
    observed_at: str
    valid_from: str
    valid_until: str | None
    status: str
    object_id: EntityId | None = None
    value: Scalar | None = None
    confidence: float | None = None

    def __post_init__(self) -> None:
        _entity_id(self.subject_id)
        _text(self.predicate, self.method, self.status)
        _timestamp(self.observed_at)
        _timestamp(self.valid_from)
        if self.valid_until is not None:
            _timestamp(self.valid_until)
            if self.valid_until <= self.valid_from:
                raise ValueError("empty validity interval")
        if self.confidence is not None and (
            type(self.confidence) not in (int, float) or not 0 <= self.confidence <= 1
        ):
            raise ValueError("invalid confidence")
        if (self.object_id is None) == (self.value is None):
            raise ValueError("expected exactly one object ID or scalar value")
        scope = self.subject_id[:2]
        if self.object_id is not None:
            _entity_id(self.object_id)
            if self.object_id[:2] != scope:
                raise ValueError("cross-scope object")
        else:
            if type(self.value) not in (str, int, float, bool):
                raise ValueError("expected scalar")
            _freeze(self.value)
        if not isinstance(self.evidence_ids, tuple):
            raise TypeError("expected evidence tuple")
        if not self.evidence_ids and self.status != "unsupported":
            raise ValueError("missing evidence for supported claim")
        for ref in self.evidence_ids:
            _evidence_id(ref)
            if ref[0][:2] != scope:
                raise ValueError("cross-scope evidence")

    def resolve_evidence(
        self, evidence: Mapping[EvidenceId, Evidence], sources: Mapping[SourceKey, SourceRecord]
    ) -> tuple[JSON, ...]:
        """Resolve every required input for domain validation, before publication."""
        values = []
        for ref in self.evidence_ids:
            item = evidence.get(ref)
            source = sources.get(ref[0])
            if item is None or item.id != ref or source is None:
                raise ValueError("missing or mismatched evidence reference")
            values.append(item.resolve(source))
        # A direct observation must cite the literal. Extracted facts can
        # combine or transform inputs and need a domain-specific check.
        if (
            self.status == "observed"
            and self.value is not None
            and not any(_same_content(self.value, v) for v in values)
        ):
            raise ValueError("observation does not match evidence")
        return tuple(values)
