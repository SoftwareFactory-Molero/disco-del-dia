"""User profile endpoint."""

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from database import get_db
from models.base import UserToken, Artist, CalendarWeekly, HistorialEscucha
from api.routes.auth import get_current_user

router = APIRouter(tags=["profile"])


@router.get("/profile")
async def get_profile(
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: UserToken = Depends(get_current_user),
):
    """Get authenticated user profile with stats."""
    if not current_user:
        return JSONResponse(status_code=401, content={"detail": "Not authenticated"})

    spotify_id = current_user.spotify_id  # type: ignore[return-value]

    # Count user data
    result = await db.execute(
        select(func.count(Artist.id)).where(Artist.user_spotify_id == spotify_id)
    )
    artist_count = result.scalar() or 0

    result = await db.execute(
        select(func.count(CalendarWeekly.id)).where(CalendarWeekly.user_spotify_id == spotify_id)
    )
    calendar_count = result.scalar() or 0

    result = await db.execute(
        select(func.count(HistorialEscucha.id)).where(
            HistorialEscucha.user_spotify_id == spotify_id,
            HistorialEscucha.escuchado == 1
        )
    )
    listened_count = result.scalar() or 0

    return {
        "spotify_id": spotify_id,
        "display_name": current_user.display_name,  # type: ignore[union-attr]
        "email": current_user.email,  # type: ignore[union-attr]
        "stats": {
            "artists": artist_count,
            "calendar_entries": calendar_count,
            "listened": listened_count,
        },
    }
