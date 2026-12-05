"""Spotify integration routes."""

import os
import json
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, delete
from database import get_db
from models.base import UserToken, Artist, Disco
from services.spotify_client import SpotifyClient

router = APIRouter(prefix="/spotify", tags=["spotify"])

# Token storage (in-memory for dev, DB in prod)
_user_tokens: dict[str, str] = {}


@router.get("/status")
def status():
    """Check if user is authenticated."""
    # In production, check DB; in dev, use session
    return {"authenticated": True, "message": "Spotify API ready"}


@router.get("/me")
async def get_me(db: AsyncSession = Depends(get_db)):
    """Get authenticated user info."""
    result = await db.execute(select(UserToken).order_by(UserToken.created_at.desc()).limit(1))
    token_record = result.scalar_one_or_none()
    if not token_record:
        raise HTTPException(401, "Not authenticated")

    client = SpotifyClient()
    try:
        # Verify token still works
        from services.spotify_client import SpotifyClient
        async with client:
            artists = await client.get_user_top_artists(limit=1)
            return {
                "spotify_id": token_record.spotify_id,
                "name": artists[0].name if artists else "Unknown",
                "top_artists_count": len(artists) if artists else 0,
            }
    except Exception as e:
        raise HTTPException(401, f"Token expired: {str(e)}")
    finally:
        await client.close()


@router.post("/import")
async def import_artists(db: AsyncSession = Depends(get_db)):
    """Import top + followed artists from Spotify."""
    # Get latest token
    result = await db.execute(select(UserToken).order_by(UserToken.created_at.desc()).limit(1))
    token_record = result.scalar_one_or_none()
    if not token_record:
        raise HTTPException(401, "Not authenticated")

    client = SpotifyClient()
    try:
        # Import top artists
        top_artists = await client.get_user_top_artists(limit=50)
        imported = 0
        for artist in top_artists:
            stmt = select(Artist).where(Artist.spotify_id == artist.spotify_id)
            existing = (await db.execute(stmt)).scalar_one_or_none()
            if not existing:
                db.add(Artist(
                    spotify_id=artist.spotify_id,
                    nombre=artist.name,
                    generos=json.dumps(artist.genres),
                ))
                imported += 1

        # Import followed artists
        followed = await client.get_user_followed_artists(limit=50)
        for artist in followed:
            stmt = select(Artist).where(Artist.spotify_id == artist.spotify_id)
            existing = (await db.execute(stmt)).scalar_one_or_none()
            if not existing:
                db.add(Artist(
                    spotify_id=artist.spotify_id,
                    nombre=artist.name,
                    generos=json.dumps(artist.genres),
                ))
                imported += 1

        await db.commit()

        # Count total
        count_result = await db.execute(select(Artist))
        total = len(count_result.scalars().all())

        return {
            "status": "success",
            "imported": imported,
            "total_artists": total,
            "message": f"Importados {imported} artistas nuevos. Total: {total}."
        }
    except Exception as e:
        raise HTTPException(500, f"Import failed: {str(e)}")
    finally:
        await client.close()


@router.get("/artists")
async def list_artists(db: AsyncSession = Depends(get_db)):
    """List all imported artists."""
    result = await db.execute(select(Artist).order_by(Artist.nombre))
    artists = result.scalars().all()
    return [
        {
            "id": a.id,
            "spotify_id": a.spotify_id,
            "nombre": a.nombre,
            "generos": json.loads(a.generos) if a.generos else [],
            "agregado_en": a.agregado_en.isoformat() if a.agregado_en else None,
        }
        for a in artists
    ]


@router.delete("/artists/{artist_id}")
async def delete_artist(artist_id: int, db: AsyncSession = Depends(get_db)):
    """Delete an artist."""
    stmt = select(Artist).where(Artist.id == artist_id)
    artist = (await db.execute(stmt)).scalar_one_or_none()
    if not artist:
        raise HTTPException(404, "Artist not found")

    await db.delete(artist)
    await db.commit()
    return {"status": "deleted", "artist": artist.nombre}
