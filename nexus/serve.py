"""Serve the 3D explorer over imported records to one local reader."""

import argparse
import json
import sqlite3
import threading
from collections.abc import Callable
from dataclasses import asdict, is_dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from .contracts import Reader
from .explorer import Cursor, Page, QueryError
from .github import ImportResult, Limits, import_repository
from .import_github import LOCAL_READER, TENANT, run_import
from .indexed_explorer import IndexedExplorer
from .source_store import SourceStore

WEB = Path(__file__).parent / "web"
ASSETS = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"),
          "/model.js": ("model.js", "text/javascript"), "/style.css": ("style.css", "text/css")}
PREFIX = "github-public:"
STATUS = {"denied": 403, "invalid_request": 400, "not_found": 404, "unavailable": 503}
HEADERS = {
    "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; "
                               "base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
    "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer", "Cache-Control": "no-store",
    "Cross-Origin-Resource-Policy": "same-origin",
}


def _tuples(value):
    return tuple(map(_tuples, value)) if isinstance(value, list) else value


def _json_default(value):
    if is_dataclass(value):
        return asdict(value)
    raise TypeError("unsupported response value")


class LocalApi:
    """The only path from HTTP to stored records. Requests never name the reader."""

    def __init__(self, store: SourceStore, reader: Reader,
                 fetch: Callable[..., ImportResult] = import_repository):
        self.store, self.reader, self.fetch = store, reader, fetch
        self._refreshing = threading.Lock()

    def _explorer(self) -> IndexedExplorer:
        scopes = [s for s in self.store.scopes(TENANT) if s[1].startswith(PREFIX)]
        return IndexedExplorer(self.store, scopes, frozenset({self.reader}))

    def query(self, name: str, params: dict[str, str]) -> dict:
        required = {"overview": (), "activity": ("id",), "neighbors": ("id",),
                    "history": ("id", "path"), "search": ("text",)}
        if name not in required or params.keys() - {*required[name], "limit", "after"} or (
                set(required[name]) - params.keys()):
            raise QueryError("invalid_request")
        explorer = self._explorer()
        try:
            args = [_tuples(json.loads(params[key])) if key == "id" else params[key] for key in required[name]]
            limit = int(params.get("limit", "20"))
            after = None
            if "after" in params:
                as_of, digest, position = _tuples(json.loads(params["after"]))
                # Rebuild the bound fields here. A continuation from the page carries no authority.
                selection = (args[0].strip().casefold(),) if name == "search" else tuple(args)
                after = Cursor(self.reader, explorer.scope, name, selection, as_of, digest, position)
        except (ValueError, TypeError, RecursionError):
            raise QueryError("invalid_request") from None
        page: Page = getattr(explorer, name)(self.reader, *args, limit=limit, after=after)
        result = {"items": page.items, "total": page.total, "as_of": page.as_of, "coverage": page.coverage,
                  "refreshed_at": page.refreshed_at, "entity": page.entity,
                  "next": page.next and [page.next.as_of, page.next.visible_digest, page.next.after]}
        if name == "overview":
            freshness = explorer.freshness(self.reader)
            result["items"] = [{**row, **freshness[row["id"]]} for row in page.items if row["id"] in freshness]
        return result

    def refresh(self) -> dict | None:
        """Re-read every imported repository with its last limits. None while one is running."""
        if not self._refreshing.acquire(blocking=False):
            return None
        try:
            before = self._explorer().updates(self.reader)
            results = {}
            for scope in self.store.scopes(TENANT):
                if not scope[1].startswith(PREFIX):
                    continue
                report = self.store.snapshot(scope).report
                saved = report.get("limits") if isinstance(report, dict) else None
                outcome = run_import(self.store, scope[1][len(PREFIX):], scope,
                                     Limits(**saved) if saved else Limits(), fetch=self.fetch, refresh=True,
                                     permissions=frozenset({self.reader.principal}))
                results[scope] = outcome
            explorer = self._explorer()
            after = explorer.updates(self.reader)
            visible = explorer.freshness(self.reader)
            return {
                "changed": sorted(entity for entity, updated in after.items() if before.get(entity) != updated),
                "repositories": [{"id": entity, "status": results[entity[:2]]["status"], **state}
                                 for entity, state in visible.items() if entity[:2] in results],
            }
        finally:
            self._refreshing.release()


def handler(api: LocalApi) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        server_version, sys_version = "Nexus", ""

        def _local_host(self) -> bool:
            # Stops a remote page that rebinds its own name to this address.
            port = self.server.server_address[1]
            return self.headers.get("Host") in {f"127.0.0.1:{port}", f"localhost:{port}"}

        def _allowed(self) -> bool:
            origin = self.headers.get("Origin")
            return (self._local_host() and origin in (None, f"http://{self.headers.get('Host')}")
                    and self.headers.get("Sec-Fetch-Site", "none") in ("none", "same-origin"))

        def _send(self, status: int, body: bytes, kind: str = "application/json") -> None:
            self.send_response(status)
            for name, value in HEADERS.items():
                self.send_header(name, value)
            self.send_header("Content-Type", kind + "; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _json(self, status: int, value: object) -> None:
            self._send(status, json.dumps(value, default=_json_default).encode())

        def _run(self, action: Callable[[], None]) -> None:
            try:
                action()
            except QueryError as error:
                self._json(STATUS[error.code], {"error": error.code})
            except (sqlite3.Error, ValueError):
                self._json(503, {"error": "unavailable"})

        def do_GET(self) -> None:
            url = urlsplit(self.path)
            asset = ASSETS.get(url.path)
            # Following a link to the page is fine. The assets hold no records.
            if asset is not None and self._local_host():
                self._send(200, (WEB / asset[0]).read_bytes(), asset[1])
            elif not self._allowed():
                self._json(403, {"error": "denied"})
            elif url.path.startswith("/api/"):
                def answer() -> None:
                    try:
                        raw = parse_qs(url.query, keep_blank_values=True, strict_parsing=bool(url.query))
                    except ValueError:
                        raise QueryError("invalid_request") from None
                    if any(len(values) != 1 for values in raw.values()):
                        raise QueryError("invalid_request")
                    self._json(200, api.query(url.path[5:], {k: v[0] for k, v in raw.items()}))
                self._run(answer)
            else:
                self._json(404, {"error": "not_found"})

        def do_POST(self) -> None:
            self.close_connection = True
            if not self._allowed() or self.headers.get("Origin") is None or (
                    self.headers.get("Content-Type") != "application/json"):
                return self._json(403, {"error": "denied"})
            if self.path != "/api/refresh":
                return self._json(404, {"error": "not_found"})

            def answer() -> None:
                result = api.refresh()
                self._json(409 if result is None else 200, result or {"error": "busy"})
            self._run(answer)

        def log_message(self, format: str, *args: object) -> None:
            """Requests can name records, so nothing is logged."""

    return Handler


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, required=True, help="SQLite file created by nexus.import_github")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args(argv)
    if not args.db.is_file():
        parser.error(f"{args.db} does not exist. Import a repository first, see docs/github-import.md")
    try:
        server = ThreadingHTTPServer(("127.0.0.1", args.port), handler(LocalApi(SourceStore(args.db), LOCAL_READER)))
    except OSError as error:
        parser.error(f"cannot listen on port {args.port}: {error.strerror}")
    print(f"Nexus explorer: http://127.0.0.1:{server.server_address[1]}/  (Ctrl+C to stop)", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
