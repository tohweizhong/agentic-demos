"""Lightweight Google Cloud REST client for Lumber Mill."""

from __future__ import annotations

import os
import subprocess
import threading
from dataclasses import dataclass, field
from typing import Any

import google.auth
from google.auth.transport.requests import Request as GoogleAuthRequest
import requests

CLOUD_PLATFORM_SCOPE = "https://www.googleapis.com/auth/cloud-platform"


class GcpApiError(RuntimeError):
    """Raised when a Google Cloud REST API call returns an HTTP error."""

    def __init__(self, status_code: int, url: str, message: str) -> None:
        self.status_code = status_code
        self.url = url
        self.message = message
        super().__init__(f"HTTP {status_code} on {url}: {message}")


@dataclass
class GcpTokenProvider:
    """Provides OAuth2 bearer tokens using ADC or gcloud CLI fallback."""

    _credentials: Any | None = None
    _gcloud_fallback: bool | None = None
    _lock: threading.Lock = field(default_factory=threading.Lock)

    def get_token(self) -> str:
        """Return a valid OAuth2 access token."""
        with self._lock:
            if os.environ.get("LUMBER_MILL_USE_GCLOUD_AUTH") == "1":
                return self._token_from_gcloud()

            if self._credentials is None:
                try:
                    creds, _ = google.auth.default(scopes=[CLOUD_PLATFORM_SCOPE])
                    self._credentials = creds
                except Exception:
                    self._gcloud_fallback = True

            if self._gcloud_fallback:
                return self._token_from_gcloud()

            try:
                if not self._credentials.valid:
                    self._credentials.refresh(GoogleAuthRequest())
                if self._credentials.token:
                    return str(self._credentials.token)
            except Exception:
                self._gcloud_fallback = True
                return self._token_from_gcloud()

            raise RuntimeError("Failed to obtain Google Cloud access token.")

    @staticmethod
    def _token_from_gcloud() -> str:
        proc = subprocess.run(
            ["gcloud", "auth", "print-access-token"],
            text=True,
            capture_output=True,
            check=False,
            timeout=10,
        )
        if proc.returncode != 0 or not proc.stdout.strip():
            raise RuntimeError(
                f"gcloud auth print-access-token failed: {proc.stderr.strip()}"
            )
        return proc.stdout.strip()


class GcpRestClient:
    """Thin wrapper over requests for authenticated Google Cloud REST calls."""

    def __init__(
        self,
        token_provider: GcpTokenProvider | None = None,
        session: requests.Session | None = None,
        timeout: float = 20.0,
    ) -> None:
        self._token_provider = token_provider or GcpTokenProvider()
        self._session = session or requests.Session()
        self._timeout = timeout

    def request_json(
        self,
        method: str,
        url: str,
        *,
        params: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None,
        allow_404: bool = False,
        quota_project: str | None = None,
    ) -> dict[str, Any]:
        """Execute an HTTP request and parse its JSON response."""
        token = self._token_provider.get_token()
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        }
        if quota_project:
            headers["X-Goog-User-Project"] = quota_project
        resp = self._session.request(
            method=method,
            url=url,
            headers=headers,
            params=params,
            json=json_body,
            timeout=self._timeout,
        )
        if quota_project and resp.status_code == 403:
            # Retry without X-Goog-User-Project when caller lacks serviceusage.services.use.
            headers.pop("X-Goog-User-Project", None)
            resp = self._session.request(
                method=method,
                url=url,
                headers=headers,
                params=params,
                json=json_body,
                timeout=self._timeout,
            )
        if allow_404 and resp.status_code == 404:
            return {}
        if not resp.ok:
            msg = resp.text[:500]
            try:
                err_obj = resp.json().get("error", {})
                if isinstance(err_obj, dict) and err_obj.get("message"):
                    msg = str(err_obj["message"])
            except Exception:
                pass
            raise GcpApiError(resp.status_code, url, msg)
        if not resp.text.strip():
            return {}
        return resp.json()

    def get_json(
        self,
        url: str,
        *,
        params: dict[str, Any] | None = None,
        allow_404: bool = False,
        quota_project: str | None = None,
    ) -> dict[str, Any]:
        """Execute an HTTP GET request and return parsed JSON."""
        return self.request_json(
            "GET", url, params=params, allow_404=allow_404, quota_project=quota_project
        )

    def post_json(
        self,
        url: str,
        *,
        json_body: dict[str, Any] | None = None,
        params: dict[str, Any] | None = None,
        quota_project: str | None = None,
    ) -> dict[str, Any]:
        """Execute an HTTP POST request and return parsed JSON."""
        return self.request_json(
            "POST",
            url,
            params=params,
            json_body=json_body or {},
            quota_project=quota_project,
        )
