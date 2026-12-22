"""Spotify integration — per-user data."""

import asyncio
import json
import logging
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from sqlalchemy.dialects.sqlite import insert
from database import get_db
from models.base import UserToken, Artist, Disco
from services.spotify_client import SpotifyClient
from api.routes.auth import require_auth, get_current_user

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/spotify", tags=["spotify"])


@router.get("/status")
def status(current_user: UserToken = Depends(require_auth)):
    return {
        "authenticated": True,
        "spotify_id": current_user.spotify_id,  # type: ignore[return-value]
        "message": "Spotify API ready",
    }


@router.post("/import")
async def import_artists(current_user: UserToken = Depends(require_auth), db: AsyncSession = Depends(get_db)):
    """Import top + followed artists for the authenticated user."""
    logger.info(f"[IMPORT] Starting import for user {current_user.spotify_id}")  # type: ignore[attr-defined]
    client = SpotifyClient()
    
    try:
        # Refresh the user access token if needed
        refresh_token = current_user.refresh_token  # type: ignore[assignment]
        if refresh_token:
            logger.info("[IMPORT] Refreshing user token...")
            refreshed = await client.refresh_user_token(refresh_token)
            if refreshed:
                new_access_token, new_refresh_token = refreshed
                current_user.access_token = new_access_token  # type: ignore[assignment]
                if new_refresh_token:
                    current_user.refresh_token = new_refresh_token  # type: ignore[assignment]
                await db.commit()
                logger.info("[IMPORT] Token refreshed successfully")
            else:
                logger.warning("[IMPORT] Token refresh returned None")

        access_token = current_user.access_token  # type: ignore[assignment]
        logger.info(f"[IMPORT] Access token valid: {bool(access_token)}")

        top_artists = await client.get_user_top_artists(limit=50, user_token=access_token)
        followed = await client.get_user_followed_artists(limit=1000, user_token=access_token)
        logger.info(f"[IMPORT] Got {len(top_artists)} top and {len(followed)} followed artists")

        uid = current_user.spotify_id  # type: ignore[attr-defined]
        known = set((await db.execute(
            select(Artist.spotify_id).where(Artist.user_spotify_id == uid)
        )).scalars().all())

        # Upsert: re-importar actualiza nombre/géneros/foto, nunca duplica
        unique = {a["id"]: a for a in [*top_artists, *followed]}
        for aid, artist in unique.items():
            images = artist.get("images") or []
            data = {
                "nombre": artist["name"],
                "generos": json.dumps(artist.get("genres", [])),
                "cover_url": images[0].get("url", "") if images else "",
            }
            await db.execute(
                insert(Artist)
                .values(spotify_id=aid, user_spotify_id=uid, **data)
                .on_conflict_do_update(index_elements=["user_spotify_id", "spotify_id"], set_=data)
            )
        await db.commit()
        imported = len(set(unique) - known)

        count_result = await db.execute(
            select(func.count(Artist.id)).where(Artist.user_spotify_id == current_user.spotify_id)  # type: ignore[attr-defined]
        )
        total = count_result.scalar_one()
        logger.info(f"[IMPORT] Done. Imported={imported}, Total={total}")

        return {
            "status": "success",
            "imported": imported,
            "total_artists": total,
            "message": f"Importados {imported} artistas nuevos. Total: {total}."
        }
    except Exception as e:
        import traceback
        logger.error(f"[IMPORT] FAILED: {e}\n{traceback.format_exc()}")
        raise HTTPException(500, f"Import failed: {str(e)}")
    finally:
        await client.close()
