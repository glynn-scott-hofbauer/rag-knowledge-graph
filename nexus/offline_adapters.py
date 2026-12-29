"""Map local files and fictional vendor payloads onto version 1 source records."""

import hashlib
import json
import re
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from .connector import Batch, Change, Coverage, FixtureHeader
from .contracts import Scope, SourceKey, SourceRecord, validate_revisions
from .engineering_fixture import validate_engineering_record
from .json_fixture import JsonFixtureConnector

_DOMAINS = frozenset({"engineering", "policy", "finance"})
_CHANGE_TYPES = {
    "added": "added",
    "removed": "removed",
    "modified": "modified",
    "renamed": "renamed",
    "changed": "modified",
}


def _unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON field {key}")
        result[key] = value
    return result


def _nonfinite(value: str) -> None:
    raise ValueError("non-finite JSON number")


def _load_json(path: Path) -> dict[str, Any]:
    raw = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_unique,
                     parse_constant=_nonfinite)
    if not isinstance(raw, dict):
        raise ValueError(f"expected JSON object in {path.name}")
    return raw


def _fields(value: object, required: set[str], optional: set[str] | None = None) -> dict[str, Any]:
    if not isinstance(value, dict) or not required <= value.keys():
        raise ValueError("missing required fixture fields")
    if value.keys() - required - (optional or set()):
        raise ValueError("unexpected fixture fields")
    return value


def _require(value: object, required: set[str]) -> dict[str, Any]:
    if not isinstance(value, dict) or not required <= value.keys():
        raise ValueError("missing required source fields")
    return value


def _text(value: object, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"expected nonempty {label}")
    return value


def _utc(value: object) -> str:
    text = _text(value, "timestamp")
    if text.endswith("+0000"):
        text = text[:-5] + "Z"
    if "." in text and text.endswith("Z"):
        text = text.split(".", 1)[0] + "Z"
    return text


def _allow(value: object) -> frozenset[str]:
    if not isinstance(value, list) or any(not isinstance(item, str) for item in value):
        raise ValueError("permissions must be principal IDs")
    allow = frozenset(value)
    if len(allow) != len(value):
        raise ValueError("permissions must be distinct principal IDs")
    return allow


def _scope(value: object) -> Scope:
    if not isinstance(value, list) or len(value) != 2 or any(not isinstance(part, str) for part in value):
        raise ValueError("expected tenant and connector instance")
    return value[0], value[1]


def _under(root: Path, relative: str) -> Path:
    if Path(relative).is_absolute() or ".." in Path(relative).parts:
        raise ValueError("invalid relative path")
    path = (root / relative).resolve()
    if not path.is_relative_to(root.resolve()):
        raise ValueError("path escapes fixture root")
    return path


def _plain(value: object) -> str:
    text = re.sub(r"<[^>]+>", " ", _text(value, "body"))
    return _text(re.sub(r"\s+", " ", text).strip(), "body")


def connector_from_records(
    scope: Scope,
    as_of: str,
    coverage: tuple[Coverage, ...],
    records: tuple[SourceRecord, ...],
) -> JsonFixtureConnector:
    if any(record.key[:2] != scope for record in records):
        raise ValueError("record scope mismatch")
    if len({record.key for record in records}) != len(records):
        raise ValueError("duplicate source keys")
    validate_revisions(records)
    changes = tuple(
        Change(index, record.key, "upsert", record=record) for index, record in enumerate(records, 1)
    )
    limit = max(1, len(changes))
    Batch(changes, len(changes), True).validate(scope, 0, limit)
    return JsonFixtureConnector(FixtureHeader(1, scope, as_of, coverage), changes)


def validate_document_record(record: SourceRecord, sources: Mapping[SourceKey, SourceRecord]) -> None:
    del sources
    content = record.content
    if record.kind != "document" or not isinstance(content, Mapping):
        raise ValueError("document record must have object content")
    if content.get("path") != record.key[2] or content.get("domain") not in _DOMAINS:
        raise ValueError("document identity or domain does not match source")
    if any(not isinstance(content.get(field), str) or not content[field].strip() for field in ("title", "body")):
        raise ValueError("document title and body are required")


def validate_work_item_record(record: SourceRecord, sources: Mapping[SourceKey, SourceRecord]) -> None:
    del sources
    content = record.content
    if record.kind != "work_item" or not isinstance(content, Mapping):
        raise ValueError("work item record must have object content")
    required = ("workItemId", "title", "status", "type", "project")
    if content.get("workItemId") != record.key[2]:
        raise ValueError("work item identity does not match source")
    if any(not isinstance(content.get(field), str) or not content[field].strip() for field in required):
        raise ValueError("work item fields are required")


def validate_offline_record(record: SourceRecord, sources: Mapping[SourceKey, SourceRecord]) -> None:
    if record.kind in {"repository", "commit", "pull_request"}:
        validate_engineering_record(record, sources)
    elif record.kind == "document":
        validate_document_record(record, sources)
    elif record.kind == "work_item":
        validate_work_item_record(record, sources)
    else:
        raise ValueError("unknown offline adapter kind")


def load_local_documents(root: Path) -> JsonFixtureConnector:
    manifest = _fields(_load_json(root / "manifest.json"),
                       {"schemaVersion", "scope", "asOf", "documents"})
    if manifest["schemaVersion"] != 1:
        raise ValueError("unsupported document manifest version")
    scope = _scope(manifest["scope"])
    if not isinstance(manifest["documents"], list):
        raise ValueError("expected documents array")
    records = []
    coverage = []
    for row in manifest["documents"]:
        item = _fields(row, {"path", "title", "domain", "sourceTime", "observedAt", "permissions"})
        relative = _text(item["path"], "path").replace("\\", "/")
        domain = _text(item["domain"], "domain")
        if domain not in _DOMAINS:
            raise ValueError("unknown document domain")
        body = _under(root, relative).read_text(encoding="utf-8")
        allow = _allow(item["permissions"])
        observed = _utc(item["observedAt"])
        records.append(SourceRecord(
            (*scope, relative), "document", f"fixture:local-documents/{relative}",
            hashlib.sha256(body.encode("utf-8")).hexdigest(), _utc(item["sourceTime"]),
            observed, {"path": relative, "title": _text(item["title"], "title"),
                       "domain": domain, "body": _text(body, "body")},
            {"adapter": "local-documents"}, allow,
        ))
        coverage.append(Coverage("documents", True, observed,
                                 (*scope, "document", (relative,)), allow))
    return connector_from_records(scope, _utc(manifest["asOf"]), tuple(coverage), tuple(records))


def _github_commit(scope: Scope, repo: str, observed: str, allow: frozenset[str], raw: object) -> SourceRecord:
    payload = _require(raw, {"sha", "html_url", "commit"})
    sha = _text(payload["sha"], "sha")
    commit = _require(payload["commit"], {"author"})
    author = _require(commit["author"], {"name", "date"})
    paths = []
    for entry in payload.get("files") or ():
        file_row = _require(entry, {"filename"})
        paths.append(_text(file_row["filename"], "path"))
    return SourceRecord(
        (*scope, f"{repo}@{sha}"), "commit", _text(payload["html_url"], "uri"), sha,
        _utc(author["date"]), observed,
        {"repositoryId": repo, "sha": sha, "author": _text(author["name"], "author"),
         "committedAt": _utc(author["date"]), "paths": paths},
        {"adapter": "github-pr-offline"}, allow,
    )


def load_github_pr_example(root: Path) -> JsonFixtureConnector:
    manifest = _fields(_load_json(root / "manifest.json"),
                       {"schemaVersion", "scope", "asOf", "observedAt", "permissions", "example"})
    if manifest["schemaVersion"] != 1:
        raise ValueError("unsupported GitHub PR manifest version")
    scope = _scope(manifest["scope"])
    allow = _allow(manifest["permissions"])
    observed = _utc(manifest["observedAt"])
    payload = _require(_load_json(_under(root, _text(manifest["example"], "example"))),
                       {"repository", "pull_request", "commits", "files"})
    repo_raw = _require(payload["repository"],
                        {"full_name", "name", "html_url", "updated_at", "default_branch"})
    repo = _text(repo_raw["full_name"], "repository")
    repository = SourceRecord(
        (*scope, repo), "repository", _text(repo_raw["html_url"], "uri"),
        _utc(repo_raw["updated_at"]), _utc(repo_raw["updated_at"]), observed,
        {"repositoryId": repo, "name": _text(repo_raw["name"], "name"),
         "description": _text(repo_raw.get("description") or repo_raw["name"], "description"),
         "defaultBranch": _text(repo_raw["default_branch"], "branch")},
        {"adapter": "github-pr-offline"}, allow,
    )
    if not isinstance(payload["commits"], list) or not isinstance(payload["files"], list):
        raise ValueError("expected GitHub commit and file arrays")
    commits = tuple(_github_commit(scope, repo, observed, allow, row) for row in payload["commits"])
    pr_raw = _require(payload["pull_request"],
                      {"number", "html_url", "title", "state", "user", "updated_at", "created_at",
                       "head", "base"})
    number = pr_raw["number"]
    if type(number) is not int or number < 1:
        raise ValueError("invalid pull request number")
    head = _require(pr_raw["head"], {"sha"})
    base = _require(pr_raw["base"], {"sha"})
    author = _require(pr_raw["user"], {"login"})
    state = "merged" if pr_raw.get("merged") is True else _text(pr_raw["state"], "state")
    if state not in {"open", "closed", "merged"}:
        raise ValueError("invalid pull request state")
    changes = []
    for entry in payload["files"]:
        file_row = _require(entry, {"filename", "status"})
        change_type = _CHANGE_TYPES.get(file_row["status"])
        if change_type is None:
            raise ValueError("unknown GitHub file status")
        changes.append({"path": _text(file_row["filename"], "path"), "changeType": change_type})
    uri = _text(pr_raw["html_url"], "uri")
    pull_request = SourceRecord(
        (*scope, f"{repo}#{number}"), "pull_request", uri, f"{number}@{head['sha']}",
        _utc(pr_raw["updated_at"]), observed,
        {"repositoryId": repo, "number": number, "title": _text(pr_raw["title"], "title"),
         "author": _text(author["login"], "author"), "state": state,
         "updatedAt": _utc(pr_raw["updated_at"]), "createdAt": _utc(pr_raw["created_at"]),
         "headRevision": _text(head["sha"], "sha"), "baseRevision": _text(base["sha"], "sha"),
         "commits": [commit.content["sha"] for commit in commits], "changes": changes,
         "filesUri": uri + "/files", "commitsUri": uri + "/commits"},
        {"adapter": "github-pr-offline"}, allow,
    )
    records = (repository, *commits, pull_request)
    parent = (*scope, "repository", (repo,))
    coverage = (Coverage("activity", True, observed, parent, allow),)
    return connector_from_records(scope, _utc(manifest["asOf"]), coverage, records)


def load_jira_examples(root: Path) -> JsonFixtureConnector:
    manifest = _fields(_load_json(root / "manifest.json"),
                       {"schemaVersion", "scope", "asOf", "observedAt", "issues"})
    if manifest["schemaVersion"] != 1:
        raise ValueError("unsupported Jira manifest version")
    scope = _scope(manifest["scope"])
    if not isinstance(manifest["issues"], list):
        raise ValueError("expected issues array")
    observed = _utc(manifest["observedAt"])
    records = []
    coverage = []
    for row in manifest["issues"]:
        item = _fields(row, {"file", "permissions"})
        allow = _allow(item["permissions"])
        issue = _require(_load_json(_under(root, _text(item["file"], "file"))), {"key", "fields"})
        fields = _require(issue["fields"], {"summary", "status", "issuetype", "project", "updated"})
        key = _text(issue["key"], "key")
        status = _require(fields["status"], {"name"})
        issue_type = _require(fields["issuetype"], {"name"})
        project = _require(fields["project"], {"key"})
        content: dict[str, Any] = {
            "workItemId": key, "title": _text(fields["summary"], "title"),
            "status": _text(status["name"], "status"), "type": _text(issue_type["name"], "type"),
            "project": _text(project["key"], "project"),
        }
        description = fields.get("description")
        if description is not None:
            content["body"] = _plain(description)
        records.append(SourceRecord(
            (*scope, key), "work_item", f"https://jira.example/browse/{key}",
            _utc(fields["updated"]), _utc(fields["updated"]), observed, content,
            {"adapter": "jira-offline"}, allow,
        ))
        coverage.append(Coverage("work_items", True, observed,
                                 (*scope, "work_item", (key,)), allow))
    return connector_from_records(scope, _utc(manifest["asOf"]), tuple(coverage), tuple(records))


def load_confluence_examples(root: Path) -> JsonFixtureConnector:
    manifest = _fields(_load_json(root / "manifest.json"),
                       {"schemaVersion", "scope", "asOf", "observedAt", "pages"})
    if manifest["schemaVersion"] != 1:
        raise ValueError("unsupported Confluence manifest version")
    scope = _scope(manifest["scope"])
    if not isinstance(manifest["pages"], list):
        raise ValueError("expected pages array")
    observed = _utc(manifest["observedAt"])
    records = []
    coverage = []
    for row in manifest["pages"]:
        item = _fields(row, {"file", "domain", "permissions"})
        domain = _text(item["domain"], "domain")
        if domain not in _DOMAINS:
            raise ValueError("unknown document domain")
        allow = _allow(item["permissions"])
        page = _require(_load_json(_under(root, _text(item["file"], "file"))),
                        {"id", "title", "space", "version", "body", "_links"})
        space = _require(page["space"], {"key"})
        version = _require(page["version"], {"number", "when"})
        links = _require(page["_links"], {"base", "webui"})
        storage = _require(_require(page["body"], {"storage"})["storage"], {"value"})
        page_id = page["id"]
        if type(page_id) is int:
            page_id = str(page_id)
        page_id = _text(page_id, "id")
        path = f"{_text(space['key'], 'space')}/{page_id}"
        number = version["number"]
        if type(number) is not int or number < 1:
            raise ValueError("invalid Confluence version")
        records.append(SourceRecord(
            (*scope, path), "document",
            _text(links["base"], "base").rstrip("/") + _text(links["webui"], "webui"),
            str(number), _utc(version["when"]), observed,
            {"path": path, "title": _text(page["title"], "title"), "domain": domain,
             "body": _plain(storage["value"])},
            {"adapter": "confluence-offline"}, allow,
        ))
        coverage.append(Coverage("documents", True, observed,
                                 (*scope, "document", (path,)), allow))
    return connector_from_records(scope, _utc(manifest["asOf"]), tuple(coverage), tuple(records))
