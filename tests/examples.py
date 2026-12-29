from nexus.contracts import Reader, SourceRecord

SCOPE = ("nexus-demo", "github-fixture")
REPO = "lumen-retail/checkout"
PR = (*SCOPE, "pull_request", (REPO, 184))
PATH = (*SCOPE, "path", (REPO, "src/cart.ts"))
NOW = "2026-12-28T16:00:00Z"
FULL = Reader("nexus-demo", "reader-full")
RESTRICTED = Reader("nexus-demo", "reader-restricted")


def pull_request():
    return SourceRecord(
        key=(*SCOPE, REPO + "#184"),
        kind="pull_request",
        uri="https://git.example/lumen-retail/checkout/pull/184",
        revision="rev-checkout-184-3",
        source_time="2026-12-28T15:52:00Z",
        observed_at=NOW,
        content={
            "title": "Fix cart rounding",
            "changes": [{"path": "src/cart.ts", "type": "modified"}],
            "commits": ["b7ac091a8c3e1d4f6b9a0c2e5d7f8a1b3c4d5e6f"],
        },
        metadata={},
        permissions=frozenset({FULL.principal, RESTRICTED.principal}),
    )
