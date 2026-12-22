"""Discogs API client — OAuth 1.0a via requests-oauthlib."""

import asyncio
import json
import os
import time
from typing import Optional
from dataclasses import dataclass

import requests
from requests_oauthlib import OAuth1


@dataclass
class DiscogsRelease:
    master_id: str
    title: str
    year: int
    genres: list[str]
    labels: list[str]
    description: str


class DiscogsClient:
    """Discogs API client con OAuth 1.0a (síncrono, envuelto en asyncio)."""

    def __init__(self):
        self.consumer_key = os.getenv("DISCOGS_CONSUMER_KEY", "")
        self.consumer_secret = os.getenv("DISCOGS_CONSUMER_SECRET", "")
        self.base_url = "https://api.discogs.com"
        self.oauth = OAuth1(
            self.consumer_key,
            self.consumer_secret,
        )
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": "DiscoDelDia/1.0"})
        self._request_count = 0
        self._request_time = time.time()

    async def _rate_limit(self):
        self._request_count += 1
        if self._request_count >= 10:
            elapsed = time.time() - self._request_time
            if elapsed < 10:
                await asyncio.sleep(10 - elapsed)
            self._request_count = 0
            self._request_time = time.time()

    def _sync_get(self, url: str, params: dict | None = None) -> dict:
        """Synchronous GET with OAuth 1.0a."""
        resp = self.session.get(url, params=params, auth=self.oauth, timeout=30)
        if resp.status_code not in (200, 204):
            raise Exception(f"Discogs API error {resp.status_code}: {resp.text[:300]}")
        return resp.json()

    async def _get(self, url: str, params: dict | None = None) -> dict:
        """Async wrapper for sync GET."""
        await self._rate_limit()
        return await asyncio.to_thread(self._sync_get, url, params)

    async def search_master(self, artist: str, title: str) -> Optional[dict]:
        """Search for a master release."""
        data = await self._get(
            f"{self.base_url}/database/search",
            {"type": "master", "q": f"{artist} {title}", "per_page": 1},
        )
        if data.get("results"):
            return data["results"][0]
        return None

    async def get_master(self, master_id: str) -> Optional[DiscogsRelease]:
        """Get master release details."""
        data = await self._get(f"{self.base_url}/masters/{master_id}")
        if not data:
            return None

        return DiscogsRelease(
            master_id=str(data.get("id", "")),
            title=data.get("title", ""),
            year=data.get("year", 0),
            genres=data.get("genres", []),
            labels=[l.get("name", "") for l in data.get("labels", [])],
            description=data.get("description", "") or data.get("notes", ""),
        )

    async def close(self):
        self.session.close()
