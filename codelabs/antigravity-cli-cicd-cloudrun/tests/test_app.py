"""Unit tests for the Cloud Run HTTP service."""

from __future__ import annotations

from http.server import ThreadingHTTPServer
import json
import threading
import urllib.error
import urllib.request

from app.main import AppHandler


def _start_server() -> tuple[ThreadingHTTPServer, str]:
    server = ThreadingHTTPServer(("127.0.0.1", 0), AppHandler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, f"http://127.0.0.1:{port}"


def test_health_and_version_routes(monkeypatch) -> None:
    monkeypatch.setenv("APP_VERSION", "v1.2.3")
    monkeypatch.setenv("ENVIRONMENT", "test")
    server, base_url = _start_server()
    try:
        for path in ("/", "/healthz", "/version"):
            with urllib.request.urlopen(f"{base_url}{path}", timeout=5) as resp:
                assert resp.status == 200
                data = json.loads(resp.read().decode("utf-8"))
                assert data["version"] == "v1.2.3"
                assert data["environment"] == "test"
                assert data["status"] == "ok"
    finally:
        server.shutdown()
        server.server_close()


def test_error_and_not_found_routes() -> None:
    server, base_url = _start_server()
    try:
        try:
            urllib.request.urlopen(f"{base_url}/error", timeout=5)
            raise AssertionError("expected HTTP 500 from /error")
        except urllib.error.HTTPError as err:
            assert err.code == 500
            payload = json.loads(err.read().decode("utf-8"))
            assert payload["status"] == "error"

        try:
            urllib.request.urlopen(f"{base_url}/missing", timeout=5)
            raise AssertionError("expected HTTP 404 from /missing")
        except urllib.error.HTTPError as err:
            assert err.code == 404
    finally:
        server.shutdown()
        server.server_close()
