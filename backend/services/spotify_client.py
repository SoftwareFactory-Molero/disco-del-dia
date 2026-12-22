"""Spotify API client — sin endpoints Premium."""

import os
import time
import asyncio
from datetime import datetime, timedelta
from dataclasses import dataclass
from typing import Optional

import httpx


@dataclass
class AlbumData:
    spotify_id: str
    title: str
    release_date: str
    total_tracks: int
    images: list[dict]


class SpotifyClient:
    """Client para Spotify Web API — solo endpoints públicos (sin Premium)."""

    def __init__(self):
        self.client_id = os.getenv("SPOTIFY_CLIENT_ID", "")
        self.client_secret = os.getenv("SPOTIFY_CLIENT_SECRET", "")
        self._access_token: Optional[str] = None
        self._token_expires: datetime = datetime.min
        self._client = httpx.AsyncClient(timeout=30.0)
        self._request_count = 0
        self._request_time = time.time()

    async def _refresh_token(self) -> str:
        """Obtener token con client_credentials (no requiere Premium)."""
        if self._access_token and datetime.now() < self._token_expires - timedelta(minutes=5):
            return self._access_token

        if not self.client_id or not self.client_secret:
            return ""

        resp = await self._client.post(
            "https://accounts.spotify.com/api/token",
            auth=(self.client_id, self.client_secret),
            data={"grant_type": "client_credentials"},
        )
        if resp.status_code != 200:
            return ""

        data = resp.json()
        self._access_token = data["access_token"]
        self._token_expires = datetime.now() + timedelta(seconds=data["expires_in"])
        return self._access_token

    async def refresh_user_token(self, refresh_token: str) -> tuple[str, str] | None:
        """Refresh user access token using refresh_token."""
        resp = await self._client.post(
            "https://accounts.spotify.com/api/token",
            auth=(self.client_id, self.client_secret),
            data={
                "grant_type": "refresh_token",
                "refresh_token": refresh_token,
            },
        )
        if resp.status_code == 200:
            data = resp.json()
            return data["access_token"], data.get("refresh_token", refresh_token)
        return None

    async def _rate_limit(self):
        self._request_count += 1
        if self._request_count >= 30:
            elapsed = time.time() - self._request_time
            if elapsed < 60:
                await asyncio.sleep(60 - elapsed)
            self._request_count = 0
            self._request_time = time.time()

    async def _get(self, url: str, params: dict | None = None) -> dict:
        """GET request con token client_credentials."""
        await self._rate_limit()
        token = await self._refresh_token()
        headers = {}
        if token:
            headers["Authorization"] = f"Bearer {token}"

        resp = await self._client.get(url, headers=headers, params=params)
        if resp.status_code != 200:
            return {}
        return resp.json()

    async def _get_user(self, url: str, params: dict | None = None, user_token: str = "") -> dict:
        """GET request con token de usuario (OAuth)."""
        await self._rate_limit()
        if not user_token:
            return {}
        headers = {"Authorization": f"Bearer {user_token}"}
        resp = await self._client.get(url, headers=headers, params=params)
        if resp.status_code != 200:
            return {}
        return resp.json()

    async def get_artist_by_id(self, artist_id: str) -> dict | None:
        """Get artist by ID (funciona sin Premium)."""
        data = await self._get(f"https://api.spotify.com/v1/artists/{artist_id}")
        if not data:
            return None
        return {
            "id": data.get("id", ""),
            "name": data.get("name", ""),
            "genres": data.get("genres", []),
            "images": data.get("images", []),
        }

    async def search_artists(self, query: str, limit: int = 20) -> list[dict]:
        """Buscar artistas por nombre (search requiere Premium — fallback)."""
        return []

    async def get_artist_albums(self, artist_id: str, limit: int = 20) -> list[AlbumData]:
        """Get albums for an artist (público)."""
        data = await self._get(
            f"https://api.spotify.com/v1/artists/{artist_id}/albums",
            {"include_groups": "album", "limit": limit},
        )
        albums = []
        for item in data.get("items", []):
            images = item.get("images", [])
            albums.append(AlbumData(
                spotify_id=item["id"],
                title=item["name"],
                release_date=item.get("release_date", ""),
                total_tracks=item.get("total_tracks", 0),
                images=images,
            ))
        return albums

    async def get_album_tracks(self, album_id: str) -> list[dict]:
        """Get tracks for an album (público). Audio features are public too."""
        await self._rate_limit()
        token = await self._refresh_token()

        headers = {}
        if token:
            headers["Authorization"] = f"Bearer {token}"

        resp = await self._client.get(
            f"https://api.spotify.com/v1/albums/{album_id}/tracks",
            headers=headers,
        )
        if resp.status_code != 200:
            return []

        items = resp.json().get("items", [])
        tracks = []
        for t in items:
            track = {
                "name": t.get("name", ""),
                "duration_ms": t.get("duration_ms", 0),
            }
            # Audio features are PUBLIC (no auth needed) — only for first 5 tracks to save API calls
            if len(tracks) < 5:
                feat = await self._get_public_audio_features(t.get("id", ""))
                if feat:
                    track.update(feat)
            tracks.append(track)
        return tracks

    async def _get_public_audio_features(self, track_id: str) -> dict | None:
        """Get audio features for a track — PUBLIC endpoint (no auth needed)."""
        if not track_id:
            return None
        resp = await self._client.get(
            f"https://api.spotify.com/v1/audio-features/{track_id}",
        )
        if resp.status_code != 200:
            return None
        af = resp.json()
        return {
            "energy": af.get("energy", 0),
            "valence": af.get("valence", 0),
            "danceability": af.get("danceability", 0),
            "acousticness": af.get("acousticness", 0),
            "instrumentalness": af.get("instrumentalness", 0),
            "tempo": af.get("tempo", 0),
            "loudness": af.get("loudness", 0),
            "key": af.get("key", 0),
            "mode": af.get("mode", 0),
        }

    async def get_user_top_artists(self, limit: int = 50, user_token: str = "") -> list[dict]:
        """Get user's top artists (requires user OAuth token)."""
        data = await self._get_user(
            "https://api.spotify.com/v1/me/top/artists",
            {"limit": limit},
            user_token=user_token,
        )
        items = data.get("items", [])
        return [
            {
                "id": item["id"],
                "name": item["name"],
                "genres": item.get("genres", []),
                "images": item.get("images", []),
                "spotify_id": item["id"],
            }
            for item in items
        ]

    async def get_user_followed_artists(self, limit: int = 50, user_token: str = "") -> list[dict]:
        """Get user's followed artists with pagination (fetches ALL followed)."""
        all_artists = []
        next_cursor = None
        while True:
            params = {"type": "artist", "limit": 50}
            if next_cursor:
                params["after"] = next_cursor
            data = await self._get_user(
                "https://api.spotify.com/v1/me/following",
                params=params,
                user_token=user_token,
            )
            artists_data = data.get("artists", {})
            items = artists_data.get("items", [])
            all_artists.extend(items)

            # Pagination: check for next cursor
            next_url = artists_data.get("next", "")
            if next_url and "after=" in next_url:
                next_cursor = next_url.split("after=")[1]
            else:
                break
            if len(all_artists) >= limit:
                break

        return [
            {
                "id": item["id"],
                "name": item["name"],
                "genres": item.get("genres", []),
                "images": item.get("images", []),
                "spotify_id": item["id"],
            }
            for item in all_artists
        ]

    async def close(self):
        await self._client.aclose()
