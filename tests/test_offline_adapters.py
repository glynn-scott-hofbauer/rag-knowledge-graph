"""Portable offline adapters for documents and fictional work sources."""

import json
import shutil
import tempfile
import unittest
from collections import Counter
from dataclasses import replace
from pathlib import Path

from nexus.contracts import Claim, Entity, Evidence, Reader, SourceRecord
from nexus.explorer import Explorer
from nexus.json_fixture import JsonFixtureConnector
from nexus.offline_adapters import (
    load_confluence_examples,
    load_github_pr_example,
    load_jira_examples,
    load_local_documents,
    validate_document_record,
    validate_offline_record,
    validate_work_item_record,
)
from tests.examples import FULL, NOW, RESTRICTED, pull_request

ROOT = Path(__file__).resolve().parents[1] / "fixtures" / "phase-2" / "offline-sources"
LIVE = Path(__file__).resolve().parents[1] / "docs" / "nexus-live.html"


def _replay(loader, relative, validator, page_size=20):
    connector = loader(ROOT / relative)
    return connector, connector.replay(page_size=page_size, validate_record=validator)


class OfflineAdapterTests(unittest.TestCase):
    def test_engineering_policy_and_finance_use_the_same_record_type(self):
        documents, docs = _replay(load_local_documents, "documents", validate_document_record)
        github, engineering = _replay(load_github_pr_example, "github-pr", validate_offline_record, 1)
        jira, work_items = _replay(load_jira_examples, "jira", validate_work_item_record)
        confluence, pages = _replay(load_confluence_examples, "confluence", validate_document_record)
        combined = [*docs.values(), *engineering.values(), *work_items.values(), *pages.values()]
        self.assertTrue(all(type(record) is SourceRecord for record in combined))
        self.assertEqual(documents.header.scope[1], "local-documents")
        self.assertEqual(github.header.scope, ("nexus-demo", "github-pr-offline"))
        self.assertEqual(Counter(r.content["domain"] for r in docs.values()),
                         {"engineering": 1, "policy": 1, "finance": 1})
        self.assertEqual(Counter(r.kind for r in engineering.values()),
                         {"repository": 1, "commit": 2, "pull_request": 1})
        self.assertEqual({r.key[2] for r in work_items.values()}, {"ENG-184", "FIN-42"})
        self.assertEqual({r.content["domain"] for r in pages.values()}, {"policy", "finance"})
        self.assertIs(type(pull_request()), SourceRecord)

    def test_identities_are_stable_across_reload_and_page_size(self):
        first = load_local_documents(ROOT / "documents")
        second = load_local_documents(ROOT / "documents")
        self.assertEqual(first.replay(validate_record=validate_document_record),
                         second.replay(page_size=1, validate_record=validate_document_record))
        github = load_github_pr_example(ROOT / "github-pr")
        self.assertEqual(github.replay(validate_record=validate_offline_record),
                         github.replay(page_size=1, validate_record=validate_offline_record))

    def test_document_revision_follows_content_not_path(self):
        original = load_local_documents(ROOT / "documents").replay(validate_record=validate_document_record)
        key = (*original[next(iter(original))].key[:2], "engineering/rounding-notes.md")
        with tempfile.TemporaryDirectory() as directory:
            dest = Path(directory) / "documents"
            shutil.copytree(ROOT / "documents", dest)
            note = dest / "engineering" / "rounding-notes.md"
            note.write_text(note.read_text(encoding="utf-8") + "\nextra line\n", encoding="utf-8")
            changed = load_local_documents(dest).replay(validate_record=validate_document_record)
        self.assertEqual(original[key].key, changed[key].key)
        self.assertNotEqual(original[key].revision, changed[key].revision)
        self.assertEqual(original[key].kind, changed[key].kind)

    def test_vendor_fields_do_not_enter_normalized_content(self):
        _, engineering = _replay(load_github_pr_example, "github-pr", validate_offline_record)
        _, work_items = _replay(load_jira_examples, "jira", validate_work_item_record)
        _, pages = _replay(load_confluence_examples, "confluence", validate_document_record)
        blob = repr([record.content for record in (*engineering.values(), *work_items.values(), *pages.values())])
        for leaked in ("node_id", "customfield_10000", "patch", "mira.chen@example", "_expandable",
                       "representation", "/rest/api/"):
            self.assertNotIn(leaked, blob)
        pr = next(record for record in engineering.values() if record.kind == "pull_request")
        self.assertEqual(pr.content["number"], 184)
        self.assertEqual(pr.content["changes"][0]["path"], "src/cart.ts")
        page = next(record for record in pages.values() if record.key[2] == "POLICY/1001")
        self.assertEqual(page.content["body"], "Flash photography is not allowed in the galleries.")
        self.assertNotIn("<p>", page.content["body"])

    def test_citations_resolve_inside_the_cited_revision(self):
        _, docs = _replay(load_local_documents, "documents", validate_document_record)
        policy = next(record for record in docs.values() if record.content["domain"] == "policy")
        item = Evidence((policy.key, policy.revision, "/title"), policy.uri, policy.key,
                        "offline-adapters-v1", "test")
        entity = Entity((*policy.key[:2], "document", (policy.key[2],)), policy.content["title"], (), {})
        claim = Claim(entity.id, "titled", (item.id,), "field", NOW, NOW, None, "observed",
                      value=policy.content["title"])
        self.assertEqual(claim.resolve_evidence({item.id: item}, {policy.key: policy}),
                         (policy.content["title"],))
        _, engineering = _replay(load_github_pr_example, "github-pr", validate_offline_record)
        pr = next(record for record in engineering.values() if record.kind == "pull_request")
        change = Evidence((pr.key, pr.revision, "/changes/0/path"), pr.content["filesUri"], pr.key,
                          "offline-adapters-v1", "test")
        self.assertEqual(change.resolve(pr), "src/cart.ts")

    def test_default_deny_hides_finance_from_restricted_and_unknown_readers(self):
        documents, docs = _replay(load_local_documents, "documents", validate_document_record)
        _, work_items = _replay(load_jira_examples, "jira", validate_work_item_record)
        _, pages = _replay(load_confluence_examples, "confluence", validate_document_record)
        scope = documents.header.scope
        finance = next(record for record in docs.values() if record.content["domain"] == "finance")
        policy = next(record for record in docs.values() if record.content["domain"] == "policy")
        self.assertTrue(finance.allows(FULL, scope))
        self.assertTrue(policy.allows(RESTRICTED, scope))
        self.assertFalse(finance.allows(RESTRICTED, scope))
        self.assertFalse(finance.allows(None, scope))
        self.assertFalse(finance.allows(Reader("other", FULL.principal), scope))
        self.assertFalse(replace(finance, permissions=frozenset()).allows(FULL, scope))
        self.assertFalse(work_items[("nexus-demo", "jira-offline", "FIN-42")].allows(RESTRICTED, ("nexus-demo", "jira-offline")))
        self.assertTrue(work_items[("nexus-demo", "jira-offline", "ENG-184")].allows(RESTRICTED, ("nexus-demo", "jira-offline")))
        budget = next(record for record in pages.values() if record.content["domain"] == "finance")
        self.assertFalse(budget.allows(RESTRICTED, budget.key[:2]))

    def test_same_title_stays_distinct_across_connector_instances(self):
        _, docs = _replay(load_local_documents, "documents", validate_document_record)
        _, pages = _replay(load_confluence_examples, "confluence", validate_document_record)
        local = next(record for record in docs.values() if record.content["title"] == "Visitor photography policy")
        remote = next(record for record in pages.values() if record.content["title"] == "Visitor photography policy")
        self.assertEqual(local.key[0], remote.key[0])
        self.assertNotEqual(local.key, remote.key)
        self.assertNotEqual(local.uri, remote.uri)

    def test_explorer_and_live_view_do_not_load_these_sources(self):
        documents = load_local_documents(ROOT / "documents")
        with self.assertRaises(ValueError):
            Explorer(documents, frozenset({FULL, RESTRICTED}))
        live = LIVE.read_text(encoding="utf-8")
        explorer = Path(__file__).resolve().parents[1] / "nexus" / "explorer.py"
        source = explorer.read_text(encoding="utf-8")
        for needle in ("offline_adapters", "offline-sources", "jira-offline", "confluence-offline"):
            self.assertNotIn(needle, live)
            self.assertNotIn(needle, source)

    def test_reject_escaped_paths_and_unknown_manifest_fields(self):
        with tempfile.TemporaryDirectory() as directory:
            dest = Path(directory) / "documents"
            shutil.copytree(ROOT / "documents", dest)
            manifest = json.loads((dest / "manifest.json").read_text(encoding="utf-8"))
            manifest["documents"][0]["path"] = "../github-pr/manifest.json"
            (dest / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "invalid relative path"):
                load_local_documents(dest)
            manifest["extra"] = True
            manifest["documents"][0]["path"] = "engineering/rounding-notes.md"
            (dest / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "unexpected fixture fields"):
                load_local_documents(dest)

    def test_json_fixture_connector_remains_the_replay_boundary(self):
        github = load_github_pr_example(ROOT / "github-pr")
        self.assertIsInstance(github, JsonFixtureConnector)
        first = github.read(github.header.scope, 0, 1)
        self.assertFalse(first.done)
        self.assertEqual(first.changes[0].record.kind, "repository")
        rest = github.read(github.header.scope, first.next, 10)
        self.assertTrue(rest.done)
        self.assertEqual(rest.next, 4)
