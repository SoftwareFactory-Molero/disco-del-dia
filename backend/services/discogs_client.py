"""Discogs API client for album metadata."""

import os
import base64
import asyncio
import json
from typing import Optional
from dataclasses import dataclass

import httpx


@dataclass
class DiscogsRelease:
    master_id: str
    title: str
    year: int
    genres: list[str]
    labels: list[str]
    tracklist: list[dict]
    description: str  # from master release
    cover_url: str


class DiscogsClient:
    """Discogs API client with authentication."""

    def __init__(self):
        self.consumer_key = os.getenv("DISCOGS_CONSUMER_KEY", "")
        self.consumer_secret = os.getenv("DISCOGS_CONSUMER_SECRET", "")
        self.token = os.getenv("DISCOGS_TOKEN", "")
        self.token_secret = os.getenv("DISCOGS_TOKEN_SECRET", "")
        self.base_url = "https://api.discogs.com"
        self._client = httpx.AsyncClient(timeout=30.0)
        self._request_count = 0
        self._request_time = asyncio.get_event_loop().time() if asyncio.get_event_loop().is_running() else 0

    def _auth_header(self) -> dict:
        """Generate Discogs auth header."""
        if self.consumer_key:
            credentials = f"{self.consumer_key}:{self.consumer_secret}"
            return {"Authorization": f"Basic {base64.b64encode(credentials.encode()).decode()}"}
        return {}

    async def _rate_limit(self):
        """Enforce rate limit: 1 req/second for Discogs."""
        self._request_count += 1
        if self._request_count >= 10:
            elapsed = asyncio.get_event_loop().time() - self._request_time
            if elapsed < 10:
                await asyncio.sleep(10 - elapsed)
            self._request_count = 0
            self._request_time = asyncio.get_event_loop().time()

    async def _get(self, url: str, params: dict | None = None) -> dict:
        """Make GET request."""
        await self._rate_limit()
        headers = {"User-Agent": "DiscoDelDia/1.0"}
        if self.consumer_key:
            headers.update(self._auth_header())
        resp = await self._client.get(url, headers=headers, params=params)
        if resp.status_code not in (200, 204):
            raise Exception(f"Discogs API error {resp.status_code}: {resp.text}")
        return resp.json()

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

        tracklist = []
        for track in data.get("tracklist", []):
            tracklist.append({
                "title": track.get("title", ""),
                "duration": track.get("duration", ""),
                "type_": track.get("type_"),
            })

        return DiscogsRelease(
            master_id=str(data.get("id", "")),
            title=data.get("title", ""),
            year=data.get("year", 0),
            genres=data.get("genres", []),
            labels=[l.get("name", "") for l in data.get("labels", [])],
            tracklist=tracklist,
            description=data.get("notes", ""),
            cover_url=data.get("cover_image", ""),
        )

    async def get_release_info(self, release_id: str) -> Optional[dict]:
        """Get specific release info."""
        data = await self._get(f"{self.base_url}/releases/{release_id}")
        return data

    async def close(self):
        """Close HTTP client."""
        await self._client.aclose()
