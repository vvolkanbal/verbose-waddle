"""Yeniden denemeli, kibar HTTP istemcisi."""

from __future__ import annotations

import time

import requests

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
)


class Fetcher:
    def __init__(self, pause_sec: float = 0.25, retries: int = 3, timeout: int = 60):
        self.pause_sec = pause_sec
        self.retries = retries
        self.timeout = timeout
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": USER_AGENT})
        self._last = 0.0

    def get(self, url: str, params: dict | None = None) -> requests.Response:
        last_exc: Exception | None = None
        for attempt in range(self.retries):
            wait = self.pause_sec - (time.monotonic() - self._last)
            if wait > 0:
                time.sleep(wait)
            try:
                resp = self.session.get(url, params=params, timeout=self.timeout)
                self._last = time.monotonic()
                if resp.status_code == 200:
                    return resp
                last_exc = RuntimeError(f"HTTP {resp.status_code}: {url}")
            except requests.RequestException as exc:  # ağ hatası
                self._last = time.monotonic()
                last_exc = exc
            time.sleep(2 ** attempt)
        raise RuntimeError(f"İstek başarısız ({self.retries} deneme): {url}") from last_exc

    def get_json(self, url: str, params: dict | None = None) -> dict:
        return self.get(url, params).json()
