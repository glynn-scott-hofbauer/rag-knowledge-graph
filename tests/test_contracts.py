import unittest
from dataclasses import replace

from nexus.contracts import (
    Claim,
    Entity,
    Evidence,
    Reader,
    SourceRecord,
    validate_revisions,
)
from tests.examples import FULL, NOW, PATH, PR, REPO, RESTRICTED, SCOPE, pull_request


class RecordTests(unittest.TestCase):
    def test_policy_uses_same_contracts_and_preserves_false(self):
        policy = SourceRecord(
            ("museum", "catalog", "visitor-policy"),
            "policy",
            "fixture:visits",
            "winter",
            NOW,
            NOW,
            {"flash": False},
            {"language": "en"},
        )
        entity = Entity(
            ("museum", "catalog", "rule", ("photos",)), "Photos", ("Cameras",), {"flash": False}
        )
        item = Evidence(
            (policy.key, policy.revision, "/flash"), policy.uri, policy.key, "v1", "run1"
        )
        claim = Claim(
            entity.id, "allows_flash", (item.id,), "field", NOW, NOW, None, "observed", value=False
        )
        values = claim.resolve_evidence({item.id: item}, {policy.key: policy})
        self.assertIs(values[0], claim.value)
        with self.assertRaises(ValueError):
            replace(claim, value=0).resolve_evidence({item.id: item}, {policy.key: policy})
        self.assertFalse(policy.allows(Reader("museum", "visitor"), policy.key[:2]))

    def test_revision_is_opaque_and_immutable_but_policy_can_change(self):
        first = pull_request()
        updated = replace(first, revision="a", content={"title": "Updated"})
        revoked = replace(first, permissions=frozenset(), observed_at="2026-12-29T00:00:00Z")
        self.assertEqual(first.key, updated.key)
        self.assertNotEqual(first.revision, updated.revision)
        validate_revisions([first, updated, revoked])
        self.assertFalse(revoked.allows(FULL, SCOPE))
        with self.assertRaises(ValueError):
            validate_revisions([first, updated, replace(updated, revision=first.revision)])

    def test_snapshot_is_independent_of_mutable_input_and_json_types_matter(self):
        data = {"items": [True]}
        source = replace(pull_request(), content=data)
        data["items"][0] = 1
        self.assertIs(source.content["items"][0], True)
        with self.assertRaises(ValueError):
            validate_revisions([source, replace(source, content=data)])

    def test_tenant_and_connector_each_isolate_source_and_grants(self):
        source = pull_request()
        self.assertTrue(source.allows(FULL, SCOPE))
        for scope in (("other", SCOPE[1]), (SCOPE[0], "other")):
            foreign = replace(source, key=(*scope, source.key[2]), content={})
            self.assertNotEqual(source.key, foreign.key)
            validate_revisions([source, foreign])
            self.assertFalse(source.allows(FULL, scope))

    def test_missing_or_wrong_authority_denies(self):
        source = replace(pull_request(), permissions=frozenset({FULL.principal}))
        for reader in (None, RESTRICTED, Reader("other", FULL.principal)):
            self.assertFalse(source.allows(reader, SCOPE))

    def test_malformed_records(self):
        source = pull_request()
        with self.assertRaises(TypeError):
            replace(source, permissions="reader-full")
        for fields in (
            {"key": ("a", "b")},
            {"key": (*SCOPE, "")},
            {"revision": " "},
            {"source_time": "2026-02-30T12:00:00Z"},
            {"observed_at": "2026-12-01"},
            {"kind": None},
            {"uri": "invalid locator"},
            {"permissions": frozenset({""})},
            {"metadata": []},
            {"content": {1: "non-string key"}},
            {"content": [float("nan")]},
        ):
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                replace(source, **fields)


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.source = pull_request()
        self.item = Evidence(
            (self.source.key, self.source.revision, "/changes/0"),
            self.source.uri + "/files",
            self.source.key,
            "paths-v1",
            "run1",
        )
        self.claim = Claim(
            PR, "changed", (self.item.id,), "field", NOW, NOW, None, "observed", object_id=PATH
        )

    def test_path_occurrence_and_scoped_entities(self):
        pr = Entity(PR, "Fix cart rounding", (), {"number": 184})
        path = Entity(PATH, "src/cart.ts", (), {})
        self.assertEqual((pr.id, path.id), (self.claim.subject_id, self.claim.object_id))
        self.assertEqual(self.item.resolve(self.source)["path"], path.name)
        other = "lumen-retail/storefront"
        self.assertNotEqual(pr.id, (*SCOPE, "pull_request", (other, 184)))
        self.assertNotEqual(path.id, (*SCOPE, "path", (other, path.name)))

    def test_same_path_has_separate_evidence_and_grants_per_occurrence(self):
        earlier = replace(
            self.source,
            key=(*SCOPE, REPO + "#171"),
            uri="https://git.example/lumen-retail/checkout/pull/171",
            revision="rev-checkout-171-2",
            source_time="2026-12-22T16:00:00Z",
            content={"changes": [{"path": "src/cart.ts", "type": "modified"}]},
            permissions=frozenset({FULL.principal}),
        )
        item = Evidence(
            (earlier.key, earlier.revision, "/changes/0"),
            earlier.uri + "/files",
            earlier.key,
            "paths-v1",
            "run1",
        )
        self.assertEqual(item.resolve(earlier), self.item.resolve(self.source))
        self.assertNotEqual(item.id, self.item.id)
        self.assertTrue(earlier.allows(FULL, SCOPE))
        self.assertFalse(earlier.allows(RESTRICTED, SCOPE))
        self.assertTrue(self.source.allows(RESTRICTED, SCOPE))

    def test_commit_membership_needs_both_references(self):
        sha = self.source.content["commits"][0]
        commit = replace(
            self.source,
            key=(*SCOPE, REPO + "@" + sha),
            kind="commit",
            revision=sha,
            uri="fixture:commit",
            content={"id": sha},
        )
        member = replace(
            self.item,
            id=(self.source.key, self.source.revision, "/commits/0"),
            original_uri=self.source.uri + "/commits",
        )
        identity = Evidence((commit.key, sha, "/id"), commit.uri, commit.key, "v1", "run1")
        claim = replace(
            self.claim,
            predicate="includes",
            object_id=(*SCOPE, "commit", (REPO, sha)),
            evidence_ids=(member.id, identity.id),
        )
        evidence = {member.id: member, identity.id: identity}
        records = {self.source.key: self.source, commit.key: commit}
        self.assertEqual(claim.resolve_evidence(evidence, records), (sha, sha))
        for refs, sources in (
            ({member.id: member}, records),
            ({**evidence, member.id: self.item}, records),
            (evidence, {self.source.key: self.source}),
        ):
            with self.assertRaises(ValueError):
                claim.resolve_evidence(refs, sources)

    def test_unsupported_candidate_has_no_evidence(self):
        candidate = replace(
            self.claim,
            predicate="caused_by",
            status="unsupported",
            object_id=(*SCOPE, "pull_request", (REPO, 171)),
            evidence_ids=(),
        )
        self.assertEqual(candidate.resolve_evidence({}, {}), ())
        with self.assertRaises(ValueError):
            replace(candidate, status="observed")

    def test_invalid_claims(self):
        for fields in (
            {"object_id": None},
            {"value": 0},
            {"object_id": (*SCOPE, "pr", (True,))},
            {"valid_until": NOW},
            {"confidence": float("nan")},
            {"predicate": ""},
            {"object_id": ("foreign", *PATH[1:])},
            {"evidence_ids": (((SCOPE[0], "other", "184"), "r1", "/title"),)},
        ):
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                replace(self.claim, **fields)

    def test_wrong_policy_key_source_or_revision(self):
        other = (*SCOPE, REPO + "#171")
        with self.assertRaises(ValueError):
            replace(self.item, permission_key=other)
        for record in (replace(self.source, revision="r2"), replace(self.source, key=other)):
            with self.assertRaises(ValueError):
                self.claim.resolve_evidence({self.item.id: self.item}, {self.source.key: record})

    def test_pointer_root_and_escapes(self):
        source = replace(self.source, content={"a/b": {"~1": [None]}})
        root = replace(self.item, id=(source.key, source.revision, ""))
        self.assertIs(root.resolve(source), source.content)
        escaped = replace(root, id=(source.key, source.revision, "/a~1b/~01/0"))
        self.assertIsNone(escaped.resolve(source))

    def test_bad_or_dangling_pointers(self):
        for pointer in (
            "title",
            "/~",
            "/~2",
            "/missing",
            "/title/0",
            "/changes/-1",
            "/changes/00",
            "/changes/1",
            "/changes/-",
            "/changes/0/missing",
        ):
            with self.subTest(pointer=pointer), self.assertRaises(ValueError):
                item = replace(self.item, id=(self.source.key, self.source.revision, pointer))
                item.resolve(self.source)
