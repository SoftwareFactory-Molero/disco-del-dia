"""Spotify API client with rate limiting and caching."""

import os
import time
import asyncio
from datetime import datetime, timedelta
from dataclasses import dataclass
from typing import Optional

import httpx


@dataclass
class Artist:
    spotify_id: str
    name: str
    genres: list[str]


@dataclass
class Album:
    spotify_id: str
    artist_id: str
    artist_name: str
    title: str
    release_date: str
    total_tracks: int
    album_type: str  # "album", "single", "compilation"
    images: list[dict]  # [{url, height, width}]


class SpotifyClient:
    """Client for Spotify Web API with token refresh and rate limiting."""

    def __init__(self):
        self.client_id = os.getenv("SPOTIFY_CLIENT_ID", "")
        self.client_secret = os.getenv("SPOTIFY_CLIENT_SECRET", "")
        self._access_token: Optional[str] = None
        self._token_expires: datetime = datetime.min
        self._client = httpx.AsyncClient(timeout=30.0)
        self._request_count = 0
        self._request_time = time.time()

    async def _refresh_token(self):
        """Get or refresh Spotify access token."""
        if self._access_token and datetime.now() < self._token_expires - timedelta(minutes=5):
            return self._access_token

        resp = await self._client.post(
            "https://accounts.spotify.com/api/token",
            auth=(self.client_id, self.client_secret),
            data={"grant_type": "client_credentials"},
        )
        if resp.status_code != 200:
            raise Exception(f"Spotify auth failed: {resp.text}")

        data = resp.json()
        self._access_token = data["access_token"]
        self._token_expires = datetime.now() + timedelta(seconds=data["expires_in"])
        return self._access_token

    async def _rate_limit(self):
        """Enforce 30 requests per minute limit."""
        self._request_count += 1
        if self._request_count >= 30:
            elapsed = time.time() - self._request_time
            if elapsed < 60:
                await asyncio.sleep(60 - elapsed)
            self._request_count = 0
            self._request_time = time.time()

    async def _get(self, url: str, params: dict | None = None) -> dict:
        """Make GET request with auth and rate limiting."""
        await self._rate_limit()
        token = await self._refresh_token()
        resp = await self._client.get(
            url,
            headers={"Authorization": f"Bearer {token}"},
            params=params,
        )
        if resp.status_code != 200:
            raise Exception(f"Spotify API error {resp.status_code}: {resp.text}")
        return resp.json()

    async def get_user_top_artists(self, limit: int = 50) -> list[Artist]:
        """Get user's top artists from Spotify."""
        data = await self._get("https://api.spotify.com/v1/me/top/artists", {"limit": limit})
        artists = []
        for item in data.get("items", []):
            genres = item.get("genres", [])[:5]
            artists.append(Artist(
                spotify_id=item["id"],
                name=item["name"],
                genres=genres,
            ))
        return artists

    async def get_user_followed_artists(self, limit: int = 50) -> list[Artist]:
        """Get artists the user follows on Spotify."""
        artists = []
        last = None
        while len(artists) < limit:
            params = {"limit": min(50, limit - len(artists))}
            if last:
                params["after"] = last
            data = await self._get("https://api.spotify.com/v1/me/following", params)
            items = data.get("artists", {}).get("items", [])
            if not items:
                break
            for item in items:
                artists.append(Artist(
                    spotify_id=item["id"],
                    name=item["name"],
                    genres=item.get("genres", [])[:5],
                ))
            last = items[-1]["id"]
            if not data.get("artists", {}).get("next"):
                break
        return artists[:limit]

    async def get_artist_albums(self, artist_id: str, limit: int = 20) -> list[Album]:
        """Get albums for a specific artist (albums only, not singles)."""
        data = await self._get(
            f"https://api.spotify.com/v1/artists/{artist_id}/albums",
            {"include_groups": "album", "limit": limit},
        )
        albums = []
        for item in data.get("items", []):
            images = item.get("images", [])
            albums.append(Album(
                spotify_id=item["id"],
                artist_id=artist_id,
                artist_name=item.get("artists", [{}])[0].get("name", ""),
                title=item["name"],
                release_date=item.get("release_date", ""),
                total_tracks=item.get("total_tracks", 0),
                album_type=item.get("album_type", ""),
                images=images,
            ))
        return albums

    async def get_album_tracks(self, album_id: str) -> list[dict]:
        """Get tracks for an album."""
        data = await self._get(f"https://api.spotify.com/v1/albums/{album_id}/tracks")
        return [
            {
                "name": t["name"],
                "duration_ms": t.get("duration_ms", 0),
                "track_number": t.get("track_number", 0),
                "explicit": t.get("explicit", False),
            }
            for t in data.get("items", [])
        ]

    async def get_album_cover(self, album_id: str) -> Optional[str]:
        """Get the largest cover image for an album."""
        data = await self._get(f"https://api.spotify.com/v1/albums/{album_id}")
        images = data.get("images", [])
        if not images:
            return None
        # Return the largest image
        return max(images, key=lambda img: img.get("width", 0) * img.get("height", 0))["url"]

    async def close(self):
        """Close the HTTP client."""
        await self._client.aclose()
