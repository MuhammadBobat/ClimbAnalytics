"""Local-server security (job 9, DECISIONS.md D-100). The app listens on 127.0.0.1 only (app/start.sh, server.py); this
middleware also refuses a request that names another host or comes from another website, so a page open in the same
browser cannot drive the app (for example upload or delete) and a DNS-rebinding name that points at 127.0.0.1 is refused.

Rules, checked on every HTTP request (API, uploads, deletes and the front-end files alike):
1. Host: its name must be 127.0.0.1 or localhost (any port). Otherwise 403 `forbidden_host`.
2. Origin, when the request carries one: it must be this server's own origin, "http://" + the Host header. "null" and
   every other origin are refused with 403 `forbidden_origin`.
3. Sec-Fetch-Site, when the browser sends it: "cross-site" or "same-site" (another port on localhost counts as same-site)
   is refused with 403 `forbidden_origin`, except a top-level page visit (GET or HEAD with Sec-Fetch-Mode "navigate"),
   so a link to the app from another page still opens it.
A request with no Origin and no Sec-Fetch-Site (typing the address, curl, scripts, the tests) passes rules 2 and 3.
No cross-origin (CORS) headers are ever added, so no other website may read an answer. No accounts, no login.
"""
from __future__ import annotations

import json

ALLOWED_HOSTS = frozenset({"127.0.0.1", "localhost"})
HOST_MESSAGE = "This app answers only at 127.0.0.1 or localhost on this computer. Open it at http://127.0.0.1 and the port it runs on."
ORIGIN_MESSAGE = "Requests from another website are refused. Open the app at http://127.0.0.1 and the port it runs on, and use it there."


def host_name(host: str | None) -> str | None:
    """'127.0.0.1:8766' -> '127.0.0.1'; '[::1]:80' -> '::1'; lower case. None for an empty header."""
    if not host:
        return None
    host = host.strip().lower()
    if host.startswith("["):
        return host[1:host.find("]")] if "]" in host else None
    return host.rsplit(":", 1)[0] if ":" in host else host


def refusal(method: str, headers: dict[str, str], allowed=ALLOWED_HOSTS) -> tuple[str, str] | None:
    """(code, message) when the request must be refused, else None. `headers` has lower-case names."""
    host = headers.get("host")
    if host_name(host) not in allowed:
        return "forbidden_host", HOST_MESSAGE
    origin = headers.get("origin")
    if origin is not None and origin.strip().lower() != "http://" + host.strip().lower():
        return "forbidden_origin", ORIGIN_MESSAGE
    site = (headers.get("sec-fetch-site") or "").lower()
    if site in ("cross-site", "same-site"):
        navigate = method in ("GET", "HEAD") and (headers.get("sec-fetch-mode") or "").lower() == "navigate"
        if not navigate:
            return "forbidden_origin", ORIGIN_MESSAGE
    return None


class LocalOnly:
    """Plain ASGI middleware (it never reads the body, so uploads stream through unchanged)."""

    def __init__(self, app, allowed_hosts=ALLOWED_HOSTS):
        self.app, self.allowed = app, frozenset(allowed_hosts)

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        headers: dict[str, str] = {}
        hosts = 0
        for k, v in scope.get("headers", []):
            name = k.decode("latin-1").lower()
            hosts += name == "host"
            headers[name] = v.decode("latin-1")
        why = ("forbidden_host", HOST_MESSAGE) if hosts > 1 else refusal(scope.get("method", "GET"), headers, self.allowed)
        if why is None:
            return await self.app(scope, receive, send)
        body = json.dumps({"error": {"code": why[0], "message": why[1]}}).encode()
        await send({"type": "http.response.start", "status": 403,
                    "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode()),
                                (b"cache-control", b"no-store")]})
        await send({"type": "http.response.body", "body": body})
