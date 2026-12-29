"""Serve pinned fictional repositories for the browser walkthrough.

`python3 -m tests.explorer_demo` prints its address. Each press of Refresh plays the next
step: a new PR, a withdrawn PR, a rate limit, then lost access to one repository.
"""

import tempfile
from http.server import ThreadingHTTPServer
from pathlib import Path

from nexus.github import Limits, import_repository
from nexus.import_github import LOCAL_READER, repository_scope, run_import
from nexus.serve import LocalApi, handler
from nexus.source_store import SourceStore
from tests.test_github import SHA_A, SHA_B, Script, changed, commit, pull, repo, status

def issue(number, title, state="open", **changes):
    return {"number": number, "title": title, "state": state, "state_reason": None, "user": {"login": "mira"},
            "created_at": "2026-12-01T10:00:00Z", "updated_at": "2026-12-02T10:00:00Z", "closed_at": None, **changes}


HOSTILE = "<img src=x onerror=document.title='pwned'>"


def github(step=0):
    """Two repositories reuse PR numbers and src/rounding.py. Step 1 adds a PR and step 2 withdraws one."""
    script = Script()
    script.routes = {}
    for name, number in (("checkout", 77), ("ledger", 88)):
        route = f"/repos/lumen/{name}"
        base = {"sha": "c" * 40, "repo": {"id": number}}
        prs = [pull(2, title="Round tax per line", base=base, state="open", merged_at=None,
                    updated_at="2026-12-05T10:00:00Z", body="Closes #10. Context in #11."),
               pull(1, title="Fix cart rounding", base=base, head={"sha": SHA_A}, body="Fixes #11")]
        script.routes.update({
            route: repo(id=number, name=name, full_name=f"lumen/{name}", description=f"Fictional {name} service"),
            route + "/issues": [[issue(10, "Tax differs by a cent"), issue(11, "Cart total is wrong")]],
            route + "/pulls/2/commits": [[commit(SHA_B)]],
            route + "/pulls/2/files": [[changed("src/rounding.py"), changed("README.md"),
                                        *(changed(f"src/part_{i:02}.py", "added") for i in range(24))]],
            route + "/pulls/1/commits": [[commit(SHA_A)]],
            route + "/pulls/1/files": [[changed("src/rounding.py")]],
        })
        if name == "checkout" and step >= 1:
            prs.insert(0, pull(3, title=HOSTILE, base=base, head={"sha": "d" * 40},
                               updated_at="2026-12-28T10:00:00Z"))
            script.routes[route + "/pulls/3/commits"] = [[commit("d" * 40)]]
            script.routes[route + "/pulls/3/files"] = [[changed("src/rounding.py")]]
        if name == "checkout" and step >= 2:
            prs.pop()
            script.routes[route + "/pulls/1"] = status(404)
        if name == "checkout" and step == 3:
            script.routes[route + "/pulls"] = [status(429, {"Retry-After": "0"})]
        if name == "checkout" and step >= 4:
            script.routes[route] = status(404)
        script.routes.setdefault(route + "/pulls", [prs])
    return script


class Demo:
    def __init__(self, directory: str, reader=LOCAL_READER):
        self.store = SourceStore(Path(directory) / "demo.sqlite3")
        self.step = 0
        for name in ("lumen/checkout", "lumen/ledger"):
            run_import(self.store, name, repository_scope(name), Limits(), fetch=self.fetch,
                       permissions=frozenset({LOCAL_READER.principal}))
        self.api = LocalApi(self.store, reader, self.fetch)

    def fetch(self, *args, **kwargs):
        return import_repository(*args, **kwargs, transport=github(self.step))

    def server(self, port=0) -> ThreadingHTTPServer:
        refresh = self.api.refresh

        def advance():
            self.step += 1
            return refresh()

        self.api.refresh = advance
        return ThreadingHTTPServer(("127.0.0.1", port), handler(self.api))


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as directory:
        running = Demo(directory).server()
        print(f"http://127.0.0.1:{running.server_address[1]}/", flush=True)
        try:
            running.serve_forever()
        except KeyboardInterrupt:
            pass
