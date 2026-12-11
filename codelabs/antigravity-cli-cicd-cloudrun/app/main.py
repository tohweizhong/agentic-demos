"""Minimal HTTP service for Cloud Deploy canary and Monitoring verification."""

from __future__ import annotations

from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os


def build_status_payload() -> dict[str, str]:
    """Return service metadata from environment variables."""
    return {
        "service": os.environ.get("SERVICE_NAME", "antigravity-cicd-demo"),
        "version": os.environ.get("APP_VERSION", "v1.0.0"),
        "environment": os.environ.get("ENVIRONMENT", "local"),
        "status": "ok",
    }


class AppHandler(BaseHTTPRequestHandler):
    """Handle health, version, and error simulation routes."""

    def _write_json(self, status: int, payload: dict[str, str]) -> None:
        body = json.dumps(payload, sort_keys=True).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802
        if self.path in {"/", "/healthz", "/version"}:
            self._write_json(HTTPStatus.OK, build_status_payload())
            return
        if self.path == "/error":
            self._write_json(
                HTTPStatus.INTERNAL_SERVER_ERROR,
                {
                    "status": "error",
                    "version": os.environ.get("APP_VERSION", "v1.0.0"),
                    "message": "simulated 500 error for monitoring test",
                },
            )
            return
        self._write_json(HTTPStatus.NOT_FOUND, {"status": "not_found", "path": self.path})

    def log_message(self, format: str, *args: object) -> None:
        """Emit compact JSON access logs for Cloud Logging."""
        entry = {
            "severity": "INFO",
            "path": self.path,
            "version": os.environ.get("APP_VERSION", "v1.0.0"),
            "message": format % args,
        }
        print(json.dumps(entry, sort_keys=True), flush=True)


def main() -> None:
    port = int(os.environ.get("PORT", "8080"))
    server = ThreadingHTTPServer(("0.0.0.0", port), AppHandler)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
