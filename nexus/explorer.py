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
    detail: str | None = None  # what the source says about this one change
    status: str = "observed"  # for a reference, how it compares with the issue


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
    entity: dict | None = None  # visible facts about the selection this page describes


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
                    parent if query == "neighbors" else None,
                    graph.describe(parent) if parent is not None else None)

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
        order = {"contains": 0, "includes": 1, "references": 2, "changed": 3}
        for edge in graph.edges:
            outgoing = edge.subject == entity_id
            if outgoing or edge.object == entity_id:
                adjacent = edge.object if outgoing else edge.subject
                key = (order[edge.predicate], not outgoing, adjacent)
                rows.append((key, {"id": adjacent, "predicate": edge.predicate,
                                   "direction": "outgoing" if outgoing else "incoming",
                                   "reason": edge.reason, "citations": edge.citations,
                                   "detail": edge.detail, "status": edge.status, "entity": graph.describe(adjacent)}))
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


    def search(self, reader: Reader, text: str, *, limit=20, after=None) -> Page:
        """Find visible repositories, PRs, issues, paths and commits by name. Matching is literal."""
        graph = self._view(reader)
        if not isinstance(text, str) or not text.strip() or len(text) > 200:
            raise QueryError("invalid_request")
        needle = text.strip().casefold()
        latest: dict[EntityId, Connection] = {}
        for edge in graph.edges:
            if edge.predicate == "changed":
                known = latest.get(edge.object)
                if known is None or graph.recency(edge.subject) > graph.recency(known.subject):
                    latest[edge.object] = edge
        order = {"repository": 0, "pull_request": 1, "issue": 2, "path": 3, "commit": 4}
        rows = []
        for entity_id, source in graph.sources.items():
            kind, entity = entity_id[2], graph.describe(entity_id)
            if kind in ("pull_request", "issue"):
                haystack = f"#{entity['number']} {entity['name']}"
                citations = (_cite(source, "/title"),)
            elif kind == "commit":
                haystack, citations = "", (_cite(source, "/sha"),)
                if len(needle) >= 4 and entity["name"].startswith(needle):
                    haystack = needle
            elif kind == "path":
                haystack, citations = entity["name"], latest[entity_id].citations
            else:
                haystack = entity["name"]
                citations = (_cite(source, "/fullName" if "fullName" in _content(source) else "/name"),)
            if needle in haystack.casefold():
                rows.append({"id": entity_id, "entity": entity, "reason": "name matches", "citations": citations,
                             # A path is followed through a PR that supports it.
                             "via": latest[entity_id].subject if kind == "path" else None})
        rows.sort(key=lambda r: r["id"])
        rows.sort(key=lambda r: graph.recency(r["id"]), reverse=True)
        rows.sort(key=lambda r: order[r["id"][2]])
        return self._page(graph, "search", (needle,), None, [((r["id"],), r) for r in rows], limit, after)


def _content(source: SourceRecord) -> Mapping[str, Any]:
    assert isinstance(source.content, Mapping)
    return source.content


def _cite(source: SourceRecord, pointer: str, uri: str | None = None) -> Citation:
    evidence = Evidence((source.key, source.revision, pointer), uri or source.uri, source.key, "1", "offline")
    evidence.resolve(source)
    return Citation(evidence.original_uri, source.revision, pointer)


def _change_detail(change: Mapping[str, Any]) -> str | None:
    previous = change.get("previousPath")
    return f"{change.get('changeType')} from {previous}" if previous else change.get("changeType")


def _compare(relation: str, pull: Mapping[str, Any], issue: Mapping[str, Any]) -> tuple[str, str]:
    """Set the PR's statement beside the issue's own state. Neither is treated as the cause."""
    if relation == "mentions":
        return "mentioned", "A mention does not show that the work is done."
    if pull["state"] == "open":
        return "pending", "The pull request has not merged yet."
    if pull["state"] != "merged":
        return "conflicting", "The pull request was closed without merging."
    if issue["state"] == "open":
        return "conflicting", "The pull request merged, but the issue is open."
    if issue.get("stateReason") not in (None, "completed"):
        return "conflicting", f"The issue was closed as {issue['stateReason'].replace('_', ' ')}."
    if issue.get("closedAt") and pull.get("mergedAt") and issue["closedAt"] < pull["mergedAt"]:
        return "conflicting", "The issue was closed before the pull request merged."
    return "consistent", "The pull request merged and the issue is closed."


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
            elif source.kind in ("pull_request", "issue"):
                parts += (data["number"],)
            self.sources[(*source.key[:2], source.kind, parts)] = source
        for entity in [e for e in self.sources if e[2] == "issue"]:
            if (*entity[:2], "repository", entity[3][:1]) not in self.sources:
                del self.sources[entity]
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
            for index, reference in enumerate(data.get("references", ())):
                issue = (*scope, "issue", (repo, reference["number"]))
                if issue in self.sources:
                    status, detail = _compare(reference["relation"], data, _content(self.sources[issue]))
                    closes = reference["relation"] == "closes"
                    self.edges.append(Connection(
                        pr, "references", issue,
                        "description says it closes this issue" if closes else "description mentions this issue",
                        (_cite(source, f"/references/{index}"), _cite(self.sources[issue], "/state")),
                        detail, status))
            for index, occurrence in enumerate(data["changes"]):
                path = (*scope, "path", (repo, occurrence["path"]))
                self.sources.setdefault(path, source)
                self.edges.append(Connection(pr, "changed", path, "pull request changed path",
                                             (_cite(source, f"/changes/{index}", data["filesUri"]),),
                                             _change_detail(occurrence)))

    def recency(self, entity: EntityId) -> tuple:
        """Order PRs and issues by update time. Other kinds carry no update time of their own."""
        if entity[2] not in ("pull_request", "issue"):
            return ("",)
        return (_content(self.sources[entity])["updatedAt"], entity)

    def describe(self, entity: EntityId) -> dict:
        """Display facts from the entity's own visible record. A path has only its name."""
        kind, source = entity[2], self.sources[entity]
        if kind == "path":
            return {"kind": kind, "name": entity[3][1], "uri": None}
        data = _content(source)
        if kind == "repository":
            return {"kind": kind, "name": data.get("fullName", data["name"]), "uri": source.uri,
                    "description": data.get("description")}
        if kind == "commit":
            return {"kind": kind, "name": data["sha"], "uri": source.uri, "updated_at": source.source_time}
        return {"kind": kind, "name": data["title"], "uri": source.uri, "number": data["number"],
                "state": data["state"], "author": data["author"], "updated_at": data["updatedAt"]}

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
