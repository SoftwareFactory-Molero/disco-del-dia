"""Auth routes — Spotify OAuth2."""

import os
import secrets
from urllib.parse import urlencode
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import RedirectResponse
import httpx
from sqlalchemy.ext.asyncio import AsyncSession
from database import get_db
from models.base import UserToken

router = APIRouter(tags=["spotify-auth"])

SPOTIFY_AUTH_URL = "https://accounts.spotify.com/authorize"
SPOTIFY_TOKEN_URL = "https://accounts.spotify.com/api/token"
SPOTIFY_API_BASE = "https://api.spotify.com/v1"

CLIENT_ID = os.getenv("SPOTIFY_CLIENT_ID", "YOUR_SPOTIFY_CLIENT_ID")
CLIENT_SECRET = os.getenv("SPOTIFY_CLIENT_SECRET", "YOUR_SPOTIFY_CLIENT_SECRET")
REDIRECT_URI = os.getenv("SPOTIFY_REDIRECT_URI", "http://localhost:80/callback")
STATE_SECRET = os.getenv("OAUTH_STATE_SECRET", secrets.token_hex(32))

SCOPE = "user-read-private user-top-read user-follow-read"


@router.get("/login")
def login():
    """Generate OAuth2 login URL and redirect."""
    state = secrets.token_hex(16)
    params = {
        "response_type": "code",
        "client_id": CLIENT_ID,
        "scope": SCOPE,
        "redirect_uri": REDIRECT_URI,
        "state": state,
        "show_dialog": "true",
    }
    auth_url = f"{SPOTIFY_AUTH_URL}?{urlencode(params)}"
    return RedirectResponse(url=auth_url)


@router.get("/callback")
async def callback(code: str, state: str, db: AsyncSession = Depends(get_db)):
    """Handle OAuth2 callback — exchange code for tokens."""
    if not code:
        raise HTTPException(400, "No authorization code received")

    # Exchange code for tokens
    async with httpx.AsyncClient() as client:
        resp = await client.post(SPOTIFY_TOKEN_URL, data={
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": REDIRECT_URI,
            "client_id": CLIENT_ID,
            "client_secret": CLIENT_SECRET,
        })

        if resp.status_code != 200:
            raise HTTPException(400, f"Failed to get token: {resp.text}")

        token_data = resp.json()
        access_token = token_data["access_token"]
        refresh_token = token_data.get("refresh_token")
        expires_in = token_data.get("expires_in", 3600)

    # Get user info
    async with client:
        user_resp = await client.get(
            f"{SPOTIFY_API_BASE}/me",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        if user_resp.status_code != 200:
            raise HTTPException(400, "Failed to get user info")

        user_info = user_resp.json()
        spotify_id = user_info["id"]

    # Store or update token
    from sqlalchemy import select
    stmt = select(UserToken).where(UserToken.spotify_id == spotify_id)
    result = await db.execute(stmt)
    existing = result.scalar_one_or_none()

    if existing:
        existing.access_token = access_token
        if refresh_token:
            existing.refresh_token = refresh_token
    else:
        existing = UserToken(
            spotify_id=spotify_id,
            access_token=access_token,
            refresh_token=refresh_token,
        )
        db.add(existing)

    await db.commit()

    # Redirect to frontend dashboard
    frontend_url = os.getenv("FRONTEND_URL", "http://localhost:80")
    return RedirectResponse(url=f"{frontend_url}/?logged_in=true")
