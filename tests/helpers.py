"""Shared test helpers: token minting, a fixed clock and a local HTTP server."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

from python_template.ports.persistence_port import GreetingRecord as _GreetingRecord

Cli = Callable[..., tuple[int, str, str]]
ISSUER = "example-issuer"
AUDIENCE = "example-audience"
TOKEN_SECRET = "example-token-not-real"
VALID_RESPONSE: dict[str, Any] = {
    "text": "fixture reply",
    "stop_reason": "end_turn",
    "usage": {"input_tokens": 3, "output_tokens": 2},
}


def b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode().rstrip("=")


def segment(value: object) -> str:
    return b64(json.dumps(value).encode())


def mint(
    claims: dict[str, Any],
    secret: str = TOKEN_SECRET,
    header: object | None = None,
) -> str:
    """Return an HS256 token for *claims* signed with *secret*."""
    head = segment({"alg": "HS256", "typ": "JWT"} if header is None else header)
    body = segment(claims)
    signed = f"{head}.{body}".encode()
    signature = hmac.digest(secret.encode(), signed, hashlib.sha256)
    return f"{head}.{body}.{b64(signature)}"


def claims(**overrides: Any) -> dict[str, Any]:
    """Return claims valid from 1000 to 2000 with *overrides* applied."""
    base: dict[str, Any] = {"iss": ISSUER, "aud": AUDIENCE, "exp": 2000, "nbf": 1000}
    base.update(overrides)
    return {key: value for key, value in base.items() if value is not None}


def live_claims(**overrides: Any) -> dict[str, Any]:
    """Return claims valid for the next hour of real time."""
    now = int(time.time())
    return claims(**{"exp": now + 3600, "nbf": now - 60, **overrides})


@dataclass
class FixedClock:
    value: float

    def now(self) -> float:
        return self.value


@dataclass
class Received:
    method: str = ""
    path: str = ""
    headers: dict[str, str] = field(default_factory=dict)
    body: bytes = b""


Reply = tuple[int, bytes, float]


@contextmanager
def serve(reply: Callable[[Received], Reply]) -> Iterator[tuple[str, Received]]:
    """Run a local HTTP server; *reply* maps the request to (status, body, delay)."""
    received = Received()

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:  # noqa: N802 - name fixed by http.server
            received.method = self.command
            received.path = self.path
            received.headers = dict(self.headers.items())
            length = int(self.headers.get("Content-Length", "0"))
            received.body = self.rfile.read(length)
            status, body, delay = reply(received)
            time.sleep(delay)
            try:
                self.send_response(status)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            except OSError:
                pass

        def log_message(self, format: str, *args: Any) -> None:
            return None

    server = ThreadingHTTPServer(("localhost", 0), Handler)
    server.daemon_threads = True
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://localhost:{server.server_address[1]}/v1/complete", received
    finally:
        server.shutdown()
        server.server_close()


def echo(received: Received) -> Reply:
    """Reply with the request body as the completion text."""
    response = dict(VALID_RESPONSE, text=received.body.decode())
    return 200, json.dumps(response).encode(), 0.0


class MemoryPersistence:
    def __init__(self) -> None:
        self._rows: list[_GreetingRecord] = []

    def save(self, record: _GreetingRecord) -> _GreetingRecord:
        saved = _GreetingRecord(
            len(self._rows) + 1, record.locale, record.name, record.greeting
        )
        self._rows.append(saved)
        return saved

    def get(self, record_id: int) -> _GreetingRecord | None:
        return next((row for row in self._rows if row.id == record_id), None)

    def list(self) -> list[_GreetingRecord]:
        return list(self._rows)
