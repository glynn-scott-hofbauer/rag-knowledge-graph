"""Check the engineering records used in the Phase 1 fixture."""

from collections.abc import Mapping

from .contracts import SourceKey, SourceRecord


def validate_engineering_record(
    record: SourceRecord, sources: Mapping[SourceKey, SourceRecord]
) -> None:
    content = record.content
    if not isinstance(content, Mapping):
        raise ValueError("engineering record must have object content")
    if record.kind == "repository":
        if content.get("repositoryId") != record.key[2]:
            raise ValueError("repository identity does not match source")
        return
    if record.kind == "candidate":
        if content.get("status") != "unsupported" or content.get("evidenceIds") != ():
            raise ValueError("fixture candidate must have no supporting evidence")
        return

    def require(external_id: str, kind: str) -> None:
        source = sources.get((*record.key[:2], external_id))
        if source is None or source.kind != kind:
            raise ValueError(f"unresolved {kind} reference")

    repository = content.get("repositoryId")
    if not isinstance(repository, str):
        raise ValueError("missing repository identity")
    require(repository, "repository")
    if record.kind == "commit":
        sha = content.get("sha")
        if not isinstance(sha, str) or record.key[2] != f"{repository}@{sha}":
            raise ValueError("commit identity does not match source")
    elif record.kind == "issue":
        number = content.get("number")
        if type(number) is not int or number < 1 or record.key[2] != f"{repository}/issues/{number}":
            raise ValueError("issue identity does not match source")
        if content.get("state") not in ("open", "closed"):
            raise ValueError("invalid issue state")
    elif record.kind == "pull_request":
        number = content.get("number")
        if type(number) is not int or number < 1 or record.key[2] != f"{repository}#{number}":
            raise ValueError("PR identity does not match source")
        commits = content.get("commits")
        if not isinstance(commits, tuple) or any(not isinstance(sha, str) for sha in commits):
            raise ValueError("invalid commit membership")
        for sha in commits:
            require(f"{repository}@{sha}", "commit")
        changes = content.get("changes")
        if not isinstance(changes, tuple):
            raise ValueError("invalid PR changes")
        for change in changes:
            if not isinstance(change, Mapping) or not isinstance(change.get("path"), str) or not change["path"]:
                raise ValueError("invalid changed path")
        # An unresolved number is allowed here. It gives no connection.
        references = content.get("references", ())
        if not isinstance(references, tuple) or any(
                not isinstance(r, Mapping) or type(r.get("number")) is not int
                or r.get("relation") not in ("closes", "mentions") for r in references):
            raise ValueError("invalid references")
    else:
        raise ValueError("unknown engineering fixture kind")
