"""Wikipedia API client for album context."""

import asyncio
import os
from typing import Optional
import httpx


class WikipediaClient:
    """Wikipedia API client (no auth required)."""

    def __init__(self):
        self.base_url = "https://en.wikipedia.org/w/api.php"
        self._client = httpx.AsyncClient(timeout=30.0)
        self._request_count = 0
        self._request_time = asyncio.get_event_loop().time() if asyncio.get_event_loop().is_running() else 0

    async def _rate_limit(self):
        """Wikipedia allows ~1 req/second."""
        self._request_count += 1
        if self._request_count >= 10:
            elapsed = asyncio.get_event_loop().time() - self._request_time
            if elapsed < 10:
                await asyncio.sleep(10 - elapsed)
            self._request_count = 0
            self._request_time = asyncio.get_event_loop().time()

    async def _get(self, params: dict) -> dict:
        """Make GET request."""
        await self._rate_limit()
        params["format"] = "json"
        params["action"] = "query"
        resp = await self._client.get(self.base_url, params=params)
        if resp.status_code != 200:
            raise Exception(f"Wikipedia API error {resp.status_code}")
        return resp.json()

    async def get_album_context(self, album_title: str, artist_name: str, year: int) -> Optional[str]:
        """Get context paragraph about an album."""
        query_title = f"{album_title} (album)"
        try:
            data = await self._get({
                "titles": query_title,
                "prop": "extracts",
                "exintro": True,
                "explaintext": True,
            })
            pages = data.get("query", {}).get("pages", {})
            page = next(iter(pages.values()))
            if page.get("missing"):
                # Try without "(album)" suffix
                data = await self._get({
                    "titles": album_title,
                    "prop": "extracts",
                    "exintro": True,
                    "explaintext": True,
                })
                pages = data.get("query", {}).get("pages", {})
                page = next(iter(pages.values()))
            return page.get("extract", "")[:500]  # Limit to 500 chars
        except Exception:
            return None

    async def get_artist_context(self, artist_name: str) -> Optional[str]:
        """Get context paragraph about an artist."""
        try:
            data = await self._get({
                "titles": artist_name,
                "prop": "extracts",
                "exintro": True,
                "explaintext": True,
            })
            pages = data.get("query", {}).get("pages", {})
            page = next(iter(pages.values()))
            return page.get("extract", "")[:300]
        except Exception:
            return None

    async def close(self):
        await self._client.aclose()
