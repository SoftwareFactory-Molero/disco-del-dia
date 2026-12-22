"""Auth routes — Spotify OAuth2 + JWT session."""

import os
import secrets
from urllib.parse import urlencode
from datetime import datetime, timedelta, timezone

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
import jwt

from database import get_db
from models.base import UserToken


router = APIRouter(tags=["spotify-auth"])
security = HTTPBearer(auto_error=False)

SPOTIFY_AUTH_URL = "https://accounts.spotify.com/authorize"
SPOTIFY_TOKEN_URL = "https://accounts.spotify.com/api/token"
SPOTIFY_API_BASE = "https://api.spotify.com/v1"

CLIENT_ID = os.getenv("SPOTIFY_CLIENT_ID", "")
CLIENT_SECRET = os.getenv("SPOTIFY_CLIENT_SECRET", "")
JWT_SECRET = os.getenv("JWT_SECRET", secrets.token_hex(32))
JWT_EXPIRY_HOURS = 2160  # 90 days

# Scopes: necesitamos get user profile + top artists + followed
SCOPE = "user-top-read user-follow-read user-read-private user-read-email"


def _build_redirect_uri(request: Request) -> str:
    """Build the callback URL from the request host."""
    env_uri = os.getenv("SPOTIFY_REDIRECT_URI")
    if env_uri and env_uri.strip():
        return env_uri.strip()
    proto = request.headers.get("x-forwarded-proto", request.url.scheme)
    forwarded_host = request.headers.get("x-forwarded-host") or request.headers.get("host") or request.url.hostname
    if ":" in forwarded_host:
        forwarded_host = forwarded_host.split(":")[0]
    return f"{proto}://{forwarded_host}/api/auth/callback"


def _get_frontend_url(request: Request) -> str:
    """Build the frontend URL for redirects."""
    env_url = os.getenv("FRONTEND_URL")
    if env_url and env_url.strip():
        return env_url.strip().rstrip("/")
    proto = request.headers.get("x-forwarded-proto", request.url.scheme)
    forwarded_host = request.headers.get("x-forwarded-host") or request.headers.get("host") or request.url.hostname
    if ":" in forwarded_host:
        forwarded_host = forwarded_host.split(":")[0]
    return f"{proto}://{forwarded_host}"


def create_jwt_token(spotify_id: str) -> str:
    """Create a JWT token for the session."""
    payload = {
        "sub": spotify_id,
        "iat": datetime.now(timezone.utc),
        "exp": datetime.now(timezone.utc) + timedelta(hours=JWT_EXPIRY_HOURS),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm="HS256")


def decode_jwt_token(token: str) -> dict | None:
    """Decode and validate a JWT token."""
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=["HS256"])
        return payload
    except jwt.ExpiredSignatureError:
        return None
    except jwt.InvalidTokenError:
        return None


async def get_current_user(request: Request, db: AsyncSession = Depends(get_db)) -> UserToken | None:
    """Get current user from JWT cookie. Returns None if not authenticated."""
    cookie = request.cookies.get("session")
    if not cookie:
        return None
    payload = decode_jwt_token(cookie)
    if not payload:
        return None
    spotify_id = payload.get("sub")
    if not spotify_id:
        return None
    stmt = select(UserToken).where(UserToken.spotify_id == spotify_id)
    result = await db.execute(stmt)
    user_token = result.scalar_one_or_none()
    if not user_token:
        return None
    # Refresh token if expired
    now_naive = datetime.now()
    expiry_naive = user_token.token_expiry.replace(tzinfo=None) if user_token.token_expiry else None
    if expiry_naive and now_naive > expiry_naive - timedelta(minutes=5):
        if user_token.refresh_token:
            client = httpx.AsyncClient()
            try:
                resp = await client.post(SPOTIFY_TOKEN_URL, data={
                    "grant_type": "refresh_token",
                    "refresh_token": user_token.refresh_token,
                    "client_id": CLIENT_ID,
                    "client_secret": CLIENT_SECRET,
                })
                if resp.status_code == 200:
                    data = resp.json()
                    user_token.access_token = data["access_token"]
                    if data.get("refresh_token"):
                        user_token.refresh_token = data["refresh_token"]
                    user_token.token_expiry = datetime.now().replace(tzinfo=None) + timedelta(seconds=data["expires_in"])
                    await db.commit()
            finally:
                await client.aclose()
    return user_token


def require_auth(current_user: UserToken = Depends(get_current_user)):
    """FastAPI dependency that requires authentication."""
    if not current_user:
        raise HTTPException(401, "Not authenticated")
    return current_user


@router.get("/login")
def login(request: Request):
    """Generate OAuth2 login URL and redirect."""
    state = secrets.token_hex(16)
    redirect_uri = _build_redirect_uri(request)
    params = {
        "response_type": "code",
        "client_id": CLIENT_ID,
        "scope": SCOPE,
        "redirect_uri": redirect_uri,
        "state": state,
    }
    auth_url = f"{SPOTIFY_AUTH_URL}?{urlencode(params)}"
    return HTMLResponse(content=f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta http-equiv="refresh" content="0;url={auth_url}">
            <script>window.location.href="{auth_url}";</script>
        </head>
        <body>
            <p>Redirigiendo a Spotify...</p>
        </body>
        </html>
    """, headers={
        "Cache-Control": "no-cache, no-store, must-revalidate, max-age=0",
        "Pragma": "no-cache",
        "Expires": "0",
    })


@router.get("/callback")
async def callback(request: Request, code: str, state: str, db: AsyncSession = Depends(get_db)):
    """Handle OAuth2 callback — exchange code for tokens + get user ID + create session."""
    frontend_url = _get_frontend_url(request)

    if not code:
        error = request.query_params.get("error", "unknown")
        error_desc = request.query_params.get("error_description", "")
        return HTMLResponse(content=f"""
            <!DOCTYPE html>
            <html>
            <head><meta http-equiv="refresh" content="0;url={frontend_url}/?oauth_error={error}"></head>
            </html>
        """)

    redirect_uri = _build_redirect_uri(request)

    # Exchange code for tokens
    async with httpx.AsyncClient() as client:
        resp = await client.post(SPOTIFY_TOKEN_URL, data={
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": redirect_uri,
            "client_id": CLIENT_ID,
            "client_secret": CLIENT_SECRET,
        })

        if resp.status_code != 200:
            error_data = resp.text[:500]
            from urllib.parse import quote
            encoded_error = quote(error_data[:200], safe='')
            return HTMLResponse(content=f"""
                <!DOCTYPE html>
                <html>
                <head><meta http-equiv="refresh" content="0;url={frontend_url}/?oauth_error=token_failed&oauth_desc={encoded_error}"></head>
                </html>
            """, status_code=302)

        token_data = resp.json()
        access_token = token_data["access_token"]
        refresh_token = token_data.get("refresh_token")

    # Get actual Spotify user ID (NOT a hash of the token)
    async with httpx.AsyncClient() as client:
        user_resp = await client.get(
            f"{SPOTIFY_API_BASE}/me",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        if user_resp.status_code != 200:
            from urllib.parse import quote
            error_body = quote(user_resp.text[:200], safe='')
            print(f"[AUTH ERROR] /me failed: {user_resp.status_code} {user_resp.text[:300]}")
            return HTMLResponse(content=f"""
                <!DOCTYPE html>
                <html>
                <head><meta http-equiv="refresh" content="0;url={frontend_url}/?oauth_error=get_user_failed&oauth_desc=Status:{user_resp.status_code}+{error_body}"></head>
                </html>
            """, status_code=302)
        spotify_user = user_resp.json()
        real_spotify_id = spotify_user.get("id", "")
        display_name = spotify_user.get("display_name", "")
        email = spotify_user.get("email", "")
        if not real_spotify_id:
            return HTMLResponse(content=f"""
                <!DOCTYPE html>
                <html>
                <head><meta http-equiv="refresh" content="0;url={frontend_url}/?oauth_error=no_spotify_id"></head>
                </html>
            """, status_code=302)

    # Store or update token (with REAL Spotify ID)
    stmt = select(UserToken).where(UserToken.spotify_id == real_spotify_id)
    result = await db.execute(stmt)
    existing = result.scalar_one_or_none()

    if existing:
        existing.display_name = display_name  # type: ignore[assignment]
        existing.email = email  # type: ignore[assignment]
        existing.access_token = access_token  # type: ignore[assignment]
        if refresh_token:
            existing.refresh_token = refresh_token  # type: ignore[assignment]
        existing.token_expiry = datetime.now().replace(tzinfo=None) + timedelta(seconds=token_data["expires_in"])  # type: ignore[assignment]
    else:
        existing = UserToken(
            spotify_id=real_spotify_id,
            display_name=display_name,
            email=email,
            access_token=access_token,
            refresh_token=refresh_token,
            token_expiry=datetime.now().replace(tzinfo=None) + timedelta(seconds=token_data["expires_in"]),
        )
        db.add(existing)

    await db.commit()

    # Create JWT session and redirect
    jwt_token = create_jwt_token(real_spotify_id)
    redirect_url = f"{frontend_url}/dashboard"
    return HTMLResponse(content=f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta http-equiv="refresh" content="0;url={redirect_url}">
            <script>window.location.href="{redirect_url}";</script>
        </head>
        <body>
            <p>Conectado. Redirigiendo...</p>
        </body>
        </html>
    """, headers={
        "Cache-Control": "no-cache, no-store, must-revalidate",
        "Pragma": "no-cache",
        "Expires": "0",
        "Set-Cookie": f"session={jwt_token}; HttpOnly; Secure; SameSite=Lax; Path=/; Max-Age={JWT_EXPIRY_HOURS * 3600}",
    })


@router.get("/status")
async def auth_status(request: Request, db: AsyncSession = Depends(get_db)):
    """Check if user is authenticated."""
    cookie = request.cookies.get("session")
    if not cookie:
        return {"authenticated": False, "spotify_id": None}
    payload = decode_jwt_token(cookie)
    if not payload:
        return {"authenticated": False, "spotify_id": None}
    spotify_id = payload.get("sub")
    if not spotify_id:
        return {"authenticated": False, "spotify_id": None}
    stmt = select(UserToken).where(UserToken.spotify_id == spotify_id)
    result = await db.execute(stmt)
    user_token = result.scalar_one_or_none()
    return {
        "authenticated": bool(user_token),
        "spotify_id": spotify_id,
    }


@router.post("/logout")
def logout(request: Request):
    """Logout — clear session cookie."""
    return RedirectResponse(url="/", headers={
        "Set-Cookie": "session=; HttpOnly; Secure; SameSite=Lax; Path=/; Max-Age=0",
    })
