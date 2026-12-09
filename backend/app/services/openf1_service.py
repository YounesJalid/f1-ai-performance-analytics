"""Client for the public OpenF1 API (https://openf1.org), free and keyless for past sessions.

Responses are cached on disk as JSON, so a validation run can be repeated
without calling the API again, and calls are spaced out to respect the
API's rate limit. HTTP 429 and 5xx responses are retried with backoff.
"""

from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

import pandas as pd
import requests

OPENF1_BASE_URL = "https://api.openf1.org/v1"
RETRY_STATUSES = {429, 500, 502, 503, 504}


class OpenF1Error(RuntimeError):
    pass


class OpenF1Client:
    def __init__(
        self,
        cache_dir: str | Path | None = None,
        pause_seconds: float = 0.5,
        max_retries: int = 4,
        timeout: float = 30,
        session: requests.Session | None = None,
        sleep=time.sleep,
    ) -> None:
        self.cache_dir = Path(cache_dir) if cache_dir else None
        self.pause_seconds = pause_seconds
        self.max_retries = max_retries
        self.timeout = timeout
        self.session = session or requests.Session()
        self._sleep = sleep
        self._last_call = 0.0

    def _cache_path(self, endpoint: str, params: dict) -> Path | None:
        if self.cache_dir is None:
            return None
        key = json.dumps({"endpoint": endpoint, "params": params}, sort_keys=True, default=str)
        digest = hashlib.sha256(key.encode()).hexdigest()[:16]
        return self.cache_dir / f"{endpoint}_{digest}.json"

    def get(self, endpoint: str, **params: object) -> list[dict]:
        """Rows returned by ``/v1/<endpoint>`` for the given query parameters."""
        params = {k: v for k, v in params.items() if v is not None}
        cache_path = self._cache_path(endpoint, params)
        if cache_path is not None and cache_path.exists():
            return json.loads(cache_path.read_text(encoding="utf-8"))

        for attempt in range(self.max_retries + 1):
            wait = self.pause_seconds - (time.monotonic() - self._last_call)
            if wait > 0:
                self._sleep(wait)
            self._last_call = time.monotonic()
            response = self.session.get(f"{OPENF1_BASE_URL}/{endpoint}", params=params, timeout=self.timeout)
            if response.status_code in RETRY_STATUSES and attempt < self.max_retries:
                self._sleep(2 ** attempt)
                continue
            if response.status_code == 404:
                rows: list[dict] = []  # OpenF1 answers 404 when no row matches
                break
            if response.status_code >= 400:
                raise OpenF1Error(f"OpenF1 /{endpoint} returned HTTP {response.status_code}")
            rows = response.json()
            break

        if cache_path is not None:
            cache_path.parent.mkdir(parents=True, exist_ok=True)
            cache_path.write_text(json.dumps(rows), encoding="utf-8")
        return rows

    def frame(self, endpoint: str, **params: object) -> pd.DataFrame:
        return pd.DataFrame(self.get(endpoint, **params))


def fetch_openf1(endpoint: str, **params: object) -> pd.DataFrame:
    """One uncached call, kept for quick interactive use."""
    return OpenF1Client(pause_seconds=0).frame(endpoint, **params)
