"""Calendar and album generation routes."""

import json
import random
from datetime import datetime, timedelta
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from database import get_db
from models.base import Artist, Disco, CalendarWeekly
from services.spotify_client import SpotifyClient

router = APIRouter(prefix="/calendar", tags=["calendar"])


def calc_novelty(album: Disco) -> float:
    """Novelty score: +2 for non-obvious albums, 0 for famous ones.
    No penaliza clásicos — solo el disco MÁS famoso del artista."""
    # In MVP, all get base novelty. Full version uses Discogs popularity.
    return 1.0


def calc_historical_connection(album: Disco, previous: Disco | None) -> float:
    """Connection to previous album: same genre, decade, or label.
    Range: 2-10."""
    if not previous:
        return 5.0  # No connection needed for first day

    score = 2.0  # Base

    # Same genre?
    prev_genres = json.loads(previous.generos) if previous.generos else []
    curr_genres = json.loads(album.generos) if album.generos else []
    if any(g in curr_genres for g in prev_genres):
        score += 4.0

    # Same artist? (bonus for deep dive)
    if album.artista_id == previous.artista_id:
        score += 2.0

    return min(score, 10.0)


def calc_depth(album: Disco) -> float:
    """Depth score: more tracks = better experience.
    Range: 0-10."""
    tracks = album.total_tracks or 0
    if tracks >= 12:
        return 10.0
    elif tracks >= 8:
        return 8.0
    elif tracks >= 5:
        return 5.0
    else:
        return 2.0


def calc_randomness(album: Disco) -> float:
    """Random factor for variety.
    Range: 0-5."""
    return random.uniform(0, 5.0)


def score_album(album: Disco, previous: Disco | None) -> float:
    """Calculate total score for an album."""
    novelty = calc_novelty(album)
    connection = calc_historical_connection(album, previous)
    depth = calc_depth(album)
    randomness = calc_randomness(album)
    return novelty + connection + depth + randomness


@router.post("/generate-week")
async def generate_week(db: AsyncSession = Depends(get_db)):
    """Generate 7 albums for the current week."""
    # Get all artists
    result = await db.execute(select(Artist))
    artists = result.scalars().all()
    if not artists:
        raise HTTPException(400, "No artists imported. Import artists first.")

    client = SpotifyClient()
    try:
        # Get all albums for all artists
        all_albums: list[Disco] = []
        for artist in artists:
            albums = await client.get_artist_albums(artist.spotify_id, limit=10)
            for album_data in albums:
                # Check if already in DB
                stmt = select(Disco).where(Disco.spotify_album_id == album_data.spotify_id)
                existing = (await db.execute(stmt)).scalar_one_or_none()
                if not existing:
                    db.add(Disco(
                        artista_id=artist.id,
                        spotify_album_id=album_data.spotify_id,
                        titulo=album_data.title,
                        anio=int(album_data.release_date[:4]) if album_data.release_date else None,
                        generos=json.dumps([artist.nombre]),
                        cover_url=album_data.images[0]["url"] if album_data.images else None,
                        canciones_json=json.dumps(
                            [{"name": t["name"], "duration_ms": t["duration_ms"]}
                             for t in await client.get_album_tracks(album_data.spotify_id)]
                        ) if album_data.total_tracks > 0 else None,
                        is_classic=1 if (album_data.release_date and int(album_data.release_date[:4]) < 1990) else 0,
                    ))
                    all_albums.append(Disco(
                        artista_id=artist.id,
                        spotify_album_id=album_data.spotify_id,
                        titulo=album_data.title,
                        anio=int(album_data.release_date[:4]) if album_data.release_date else None,
                        generos=json.dumps([artist.nombre]),
                        cover_url=album_data.images[0]["url"] if album_data.images else None,
                        canciones_json="[]",
                    ))

        await db.commit()
        await db.refresh()

        # Generate week (7 days)
        now = datetime.now()
        monday = now - timedelta(days=now.weekday())
        week_id = f"2026-W{(now.isocalendar()[1])}"

        # Delete existing week
        await db.execute(
            delete(CalendarWeekly).where(CalendarWeekly.semana_id == week_id)
        )

        previous_album: Disco | None = None
        for day_offset in range(7):
            date = monday + timedelta(days=day_offset)

            # Score all available albums
            scored = []
            for album in all_albums:
                score = score_album(album, previous_album)
                scored.append((album, score))

            # Sort by score desc, pick top 5
            scored.sort(key=lambda x: x[1], reverse=True)
            top5 = scored[:5]
            chosen = top5[0][0]

            # Save to calendar
            db.add(CalendarWeekly(
                semana_id=week_id,
                fecha=date.strftime("%Y-%m-%d"),
                disco_id=chosen.id,
                top5_json=json.dumps([a.spotify_album_id for a, _ in top5]),
                randomize_count=0,
            ))

            previous_album = chosen

        await db.commit()

        # Count imported albums
        album_count = len(await db.execute(select(func.count(Disco.id))))

        return {
            "status": "success",
            "week_id": week_id,
            "albums_indexed": album_count,
            "days_generated": 7,
            "message": f"Semana generada para {week_id}. {album_count} álbumes indexados."
        }
    except Exception as e:
        raise HTTPException(500, f"Generation failed: {str(e)}")
    finally:
        await client.close()


@router.get("/week")
async def get_week(db: AsyncSession = Depends(get_db)):
    """Get current week's calendar."""
    now = datetime.now()
    monday = now - timedelta(days=now.weekday())
    week_id = f"2026-W{(now.isocalendar()[1])}"

    result = await db.execute(
        select(CalendarWeekly).where(CalendarWeekly.semana_id == week_id).order_by(CalendarWeekly.fecha)
    )
    entries = result.scalars().all()

    return [
        {
            "fecha": e.fecha,
            "es_hoy": e.fecha == now.strftime("%Y-%m-%d"),
            "es_pasado": e.fecha < now.strftime("%Y-%m-%d"),
            "escuchado": e.escuchado,
            "randomize_count": e.randomize_count,
        }
        for e in entries
    ]
