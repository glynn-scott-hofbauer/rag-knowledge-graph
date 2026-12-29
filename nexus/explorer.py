"""Evidence-backed reads over engineering records, starting with the offline fixture."""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from hashlib import sha256
from typing import Any

from .contracts import EntityId, Evidence, Reader, SourceRecord, _entity_id
from .engineering_fixture import validate_engineering_record
from .json_fixture import JsonFixtureConnector


class QueryError(ValueError):
    """A public error code with no untrusted identifiers."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class Citation:
    uri: str
    revision: str
    pointer: str


@dataclass(frozen=True)
class Connection:
    subject: EntityId
    predicate: str
    object: EntityId
    reason: str
    citations: tuple[Citation, ...]


@dataclass(frozen=True)
class Cursor:
    reader: Reader
    scope: tuple[str, str]
    query: str
    selection: tuple
    as_of: str | None
    visible_digest: str
    after: tuple


@dataclass(frozen=True)
class Page:
    items: tuple[dict, ...]
    total: int
    next: Cursor | None
    as_of: str | None
    coverage: str
    refreshed_at: str | None
    selected: EntityId | None = None


class Explorer:
    def __init__(self, fixture: JsonFixtureConnector, readers: frozenset[Reader]):
        self.header = fixture.header
        self.records = fixture.replay(validate_record=validate_engineering_record)
        self.readers = readers
        self.scope = self.header.scope

    def _view(self, reader: Reader) -> "_VisibleGraph":
        self._authorize(reader)
        return _VisibleGraph(self.records.values(), reader, self.header.as_of)

    def _authorize(self, reader: Reader) -> None:
        if not isinstance(reader, Reader) or reader.tenant != self.scope[0] or reader not in self.readers:
            raise QueryError("denied")

    def _coverage(self, graph: "_VisibleGraph", query: str, parent: EntityId | None) -> tuple[bool, str | None]:
        """Whether the visible collection was fully read, and when it was last observed."""
        declarations = [c for c in self.header.coverage if c.collection == query and c.parent_id == parent
                        and graph.reader.principal in c.permissions]
        return (bool(declarations) and all(c.complete for c in declarations),
                max((c.observed_at for c in declarations), default=None))

    def _page(self, graph, query, selection, parent, rows, limit, after):
        if type(limit) is not int or not 1 <= limit <= 50:
            raise QueryError("invalid_request")
        order = tuple(key for key, _ in rows)
        start = 0
        digest = sha256(repr(rows).encode("utf-8")).hexdigest()
        args = (graph.reader, self.scope, query, selection, graph.as_of, digest)
        if after is not None:
            if not isinstance(after, Cursor) or after.after not in order or after != Cursor(*args, after.after):
                raise QueryError("invalid_request")
            start = order.index(after.after) + 1
        end = min(len(rows), start + limit)
        continuation = Cursor(*args, order[end - 1]) if end < len(rows) else None
        complete, refreshed = self._coverage(graph, query, parent)
        return Page(tuple(row for _, row in rows[start:end]), len(rows), continuation,
                    graph.as_of, "complete" if complete else "incomplete", refreshed,
                    parent if query == "neighbors" else None)

    def overview(self, reader: Reader, *, limit=20, after=None) -> Page:
        graph = self._view(reader)
        rows = []
        for entity_id, source in graph.sources.items():
            if entity_id[2] != "repository":
                continue
            prs = graph.activity(entity_id)
            name = "fullName" if "fullName" in _content(source) else "name"
            rows.append({"id": entity_id, "name": _content(source)[name], "pr_count": len(prs),
                         "latest_update": prs[0]["updated_at"] if prs else None,
                         "citations": prs[0]["citations"] if prs else (_cite(source, f"/{name}"),)})
        rows.sort(key=lambda r: r["id"])
        rows.sort(key=lambda r: r["latest_update"] or "", reverse=True)
        return self._page(graph, "overview", (), None,
                          [((r["latest_update"], r["id"]), r) for r in rows], limit, after)

    def activity(self, reader: Reader, repository_id: EntityId, *, limit=20, after=None) -> Page:
        graph = self._view(reader)
        graph.require(repository_id, "repository")
        return self._page(graph, "activity", (repository_id,), repository_id,
                          _activity_rows(graph.activity(repository_id)), limit, after)

    def neighbors(self, reader: Reader, entity_id: EntityId, *, limit=20, after=None) -> Page:
        graph = self._view(reader)
        graph.require(entity_id)
        rows = []
        order = {"contains": 0, "includes": 1, "changed": 2}
        for edge in graph.edges:
            outgoing = edge.subject == entity_id
            if outgoing or edge.object == entity_id:
                adjacent = edge.object if outgoing else edge.subject
                key = (order[edge.predicate], not outgoing, adjacent)
                rows.append((key, {"id": adjacent, "predicate": edge.predicate,
                                   "direction": "outgoing" if outgoing else "incoming",
                                   "reason": edge.reason, "citations": edge.citations}))
        rows.sort(key=lambda item: item[0])
        return self._page(graph, "neighbors", (entity_id,), entity_id, rows, limit, after)

    def history(self, reader: Reader, start_pr_id: EntityId, exact_path: str, *, limit=20, after=None) -> Page:
        graph = self._view(reader)
        graph.require(start_pr_id, "pull_request")
        if not isinstance(exact_path, str) or not exact_path:
            raise QueryError("invalid_request")
        path_id = (*start_pr_id[:2], "path", (start_pr_id[3][0], exact_path))
        matches = {e.subject: e for e in graph.edges if e.predicate == "changed" and e.object == path_id}
        start = matches.pop(start_pr_id, None)
        if start is None:
            raise QueryError("not_found")
        rows = [graph.pr_row(other, start.citations + edge.citations, "also changed this path")
                for other, edge in matches.items()]
        _sort_prs(rows)
        return self._page(graph, "history", (start_pr_id, exact_path), start_pr_id,
                          _activity_rows(rows), limit, after)


def _content(source: SourceRecord) -> Mapping[str, Any]:
    assert isinstance(source.content, Mapping)
    return source.content


def _cite(source: SourceRecord, pointer: str, uri: str | None = None) -> Citation:
    evidence = Evidence((source.key, source.revision, pointer), uri or source.uri, source.key, "1", "offline")
    evidence.resolve(source)
    return Citation(evidence.original_uri, source.revision, pointer)


def _sort_prs(rows: list[dict]) -> None:
    rows.sort(key=lambda row: row["id"])
    rows.sort(key=lambda row: row["updated_at"], reverse=True)


def _activity_rows(rows: list[dict]) -> list[tuple[tuple, dict]]:
    return [((r["updated_at"], r["id"]), r) for r in rows]


class _VisibleGraph:
    def __init__(self, records: Iterable[SourceRecord], reader: Reader, as_of: str | None = None):
        self.reader = reader
        self.as_of = as_of
        self.sources: dict[EntityId, SourceRecord] = {}
        self.edges: list[Connection] = []
        visible = [r for r in records if r.allows(reader, r.key[:2])]
        for source in visible:
            if source.kind == "candidate":
                continue
            data = _content(source)
            repo = data["repositoryId"]
            parts = (repo,)
            if source.kind == "commit":
                parts += (data["sha"],)
            elif source.kind == "pull_request":
                parts += (data["number"],)
            self.sources[(*source.key[:2], source.kind, parts)] = source
        for pr, source in list(self.sources.items()):
            if pr[2] != "pull_request":
                continue
            data = _content(source)
            repo = data["repositoryId"]
            scope = source.key[:2]
            repository = (*scope, "repository", (repo,))
            if repository not in self.sources:
                del self.sources[pr]
                continue
            self.edges.append(Connection(repository, "contains", pr, "opened in this repository",
                                         (_cite(source, "/repositoryId"),)))
            for index, sha in enumerate(data["commits"]):
                commit = (*scope, "commit", (repo, sha))
                if commit in self.sources:
                    self.edges.append(Connection(pr, "includes", commit, "listed in this pull request",
                                                 (_cite(source, f"/commits/{index}", data["commitsUri"]),
                                                  _cite(self.sources[commit], "/sha"))))
            for index, occurrence in enumerate(data["changes"]):
                path = (*scope, "path", (repo, occurrence["path"]))
                self.sources.setdefault(path, source)
                self.edges.append(Connection(pr, "changed", path, "pull request changed path",
                                             (_cite(source, f"/changes/{index}", data["filesUri"]),)))

    def require(self, selection: EntityId, kind: str | None = None) -> None:
        try:
            _entity_id(selection)
        except (TypeError, ValueError):
            raise QueryError("invalid_request") from None
        if selection not in self.sources or (kind is not None and selection[2] != kind):
            raise QueryError("not_found")

    def pr_row(self, pr: EntityId, citations: tuple[Citation, ...], reason: str) -> dict:
        data = _content(self.sources[pr])
        return {"id": pr, "number": data["number"], "title": data["title"], "state": data["state"],
                "author": data["author"], "updated_at": data["updatedAt"],
                "citations": citations, "reason": reason}

    def activity(self, repo: EntityId) -> list[dict]:
        rows = [self.pr_row(e.object, e.citations, e.reason)
                for e in self.edges if e.predicate == "contains" and e.subject == repo]
        _sort_prs(rows)
        return rows
