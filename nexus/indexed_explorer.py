"""Answer the explorer queries from locally imported GitHub records."""

from collections.abc import Iterable, Mapping
from types import MappingProxyType

from .contracts import EntityId, Reader, Scope, SourceKey, SourceRecord
from .engineering_fixture import validate_engineering_record
from .explorer import Explorer, QueryError, _VisibleGraph
from .source_store import SourceStore

_DETAILS = {"commits": "commitsComplete", "changed_paths": "changedPathsComplete"}


class IndexedExplorer(Explorer):
    """Read configured scopes of one tenant.

    Every call reloads the store, so a refresh, withdrawal or revocation applies to
    the next query. Each scope is read in its own transaction. Connections never
    cross scopes.
    """

    def __init__(self, store: SourceStore, scopes: Iterable[Scope], readers: frozenset[Reader]):
        self.store = store
        self.scopes = tuple(sorted(set(scopes)))
        tenants = {scope[0] for scope in self.scopes} | {reader.tenant for reader in readers}
        if len(tenants) != 1:
            raise ValueError("expected scopes and readers of exactly one tenant")
        self.scope = (tenants.pop(), "*")  # binds continuations; not a stored scope
        self.readers = readers

    def _view(self, reader: Reader) -> "_IndexedGraph":
        self._authorize(reader)
        records: list[SourceRecord] = []
        reports: dict[Scope, Mapping] = {}
        for scope in self.scopes:
            snapshot = self.store.snapshot(scope)
            if not snapshot.progress.done:
                continue  # nothing published for this scope
            sources = MappingProxyType({r.key: r for r in snapshot.records})
            try:
                for record in snapshot.records:
                    validate_engineering_record(record, sources)
            except ValueError:
                raise QueryError("unavailable") from None
            records.extend(snapshot.records)
            reports[scope] = snapshot.report if isinstance(snapshot.report, dict) else {}
        return _IndexedGraph(records, reader, reports)

    def freshness(self, reader: Reader) -> dict[EntityId, dict]:
        """Refresh state per visible repository, from its last import report."""
        graph = self._view(reader)
        return {entity: graph.freshness(entity) for entity in graph.sources if entity[2] == "repository"}

    def updates(self, reader: Reader) -> dict[EntityId, str]:
        """Update time per visible PR and issue, for telling what a refresh changed."""
        graph = self._view(reader)
        return {entity: graph.recency(entity)[0] for entity in graph.sources
                if entity[2] in ("pull_request", "issue")}

    def _coverage(self, graph: "_IndexedGraph", query: str, parent: EntityId | None) -> tuple[bool, str | None]:
        if parent is None:
            repositories = [e for e in graph.sources if e[2] == "repository"]
            complete = bool(repositories) and all(graph.listing_complete(r) for r in repositories)
            if query == "search":  # paths and commits come from the PR detail lists
                complete = complete and all(graph.detail_complete(source, c) for c in _DETAILS
                                            for entity, source in graph.sources.items()
                                            if entity[2] == "pull_request")
            return complete, graph.as_of
        if query == "neighbors" and parent[2] == "pull_request":
            source = graph.sources[parent]
            return (all(graph.detail_complete(source, c) for c in _DETAILS)
                    and graph.references_complete(source, resolved=True)), graph.observed(source, "commits")
        repository = (*parent[:2], "repository", (parent[3][0],))
        complete = graph.listing_complete(repository)
        if parent[2] == "issue":
            complete = complete and all(
                graph.references_complete(source) for entity, source in graph.sources.items()
                if entity[2] == "pull_request" and entity[:2] == parent[:2] and entity[3][0] == parent[3][0])
        elif query == "history" or parent[2] in ("path", "commit"):
            # Any listed PR with a truncated detail list could hold another match.
            collection = "commits" if query == "neighbors" and parent[2] == "commit" else "changed_paths"
            complete = complete and all(
                graph.detail_complete(source, collection) for entity, source in graph.sources.items()
                if entity[2] == "pull_request" and entity[:2] == parent[:2] and entity[3][0] == parent[3][0])
        return complete, graph.observed(graph.sources[repository], "pull_requests")


class _IndexedGraph(_VisibleGraph):
    def __init__(self, records: Iterable[SourceRecord], reader: Reader, reports: Mapping[Scope, Mapping]):
        super().__init__(records, reader)
        self._reports = reports
        self._rows: dict[tuple[str, SourceKey], Mapping] = {
            (row["collection"], tuple(row["parent"])): row
            for report in reports.values() for row in report.get("coverage", ())}
        # Only visible repositories contribute, so a hidden import cannot move the clock.
        self.as_of = max((self.observed(source, "pull_requests") for entity, source in self.sources.items()
                          if entity[2] == "repository"), default=None)

    def listing_complete(self, repository: EntityId) -> bool:
        source = self.sources.get(repository)
        row = self._rows.get(("pull_requests", source.key)) if source else None
        return row is not None and row["complete"] is True

    def freshness(self, repository: EntityId) -> dict:
        source = self.sources[repository]
        report = self._reports[repository[:2]]
        row = self._rows.get(("pull_requests", source.key))
        return {"refreshed_at": self.observed(source, "pull_requests"),
                "stale": report.get("failure") is not None,
                "complete": self.listing_complete(repository),
                "reason": report.get("failure") or (row["reason"] if row else None),
                "retry_at": report.get("retry_at")}

    def detail_complete(self, source: SourceRecord, collection: str) -> bool:
        if source.metadata.get(_DETAILS[collection]) is not True:
            return False
        row = self._rows.get((collection, source.key))
        # A PR outside the latest window keeps the completeness of its own import.
        return row is None or row["complete"] is True

    def references_complete(self, source: SourceRecord, *, resolved: bool = False) -> bool:
        """Whether a PR's references were all read and, if asked, looked up as issues."""
        if source.content.get("referencesComplete") is not True:
            return False
        if not resolved or not source.content["references"]:
            return True
        row = self._rows.get(("issues", source.key))
        return row is not None and row["complete"] is True

    def observed(self, source: SourceRecord, collection: str) -> str:
        """Last successful observation. An interrupted listing does not count as one."""
        row = self._rows.get((collection, source.key))
        failed = self._reports[source.key[:2]].get("failure") is not None
        if row is None or (failed and row["complete"] is not True):
            return source.observed_at
        return row["observed_at"]
