"""Calendar, scoring, and disc detail routes."""

import json
import random
from datetime import datetime, timedelta
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, or_, delete
from database import get_db
from models.base import Artist, Disco, CalendarWeekly, HistorialEscucha
from services.spotify_client import SpotifyClient
from services.discogs_client import DiscogsClient
from services.wikipedia_client import WikipediaClient

router = APIRouter(prefix="", tags=["calendar"])


def calc_novelty(album: Disco) -> float:
    """Novelty: +2 for lesser-known, 0 for most famous.
    NO penaliza clásicos — solo el disco MÁS famoso del artista."""
    # In MVP: all get base novelty. Full version uses Discogs popularity.
    return 1.0


def calc_historical_connection(album: Disco, previous: Disco | None) -> float:
    """Connection to previous: same genre, decade, label.
    Range: 2-10."""
    if not previous:
        return 5.0

    score = 2.0

    # Same genre?
    prev_genres = json.loads(previous.generos) if previous.generos else []
    curr_genres = json.loads(album.generos) if album.generos else []
    if any(g in curr_genres for g in prev_genres):
        score += 4.0

    # Same artist? (bonus for deep dive)
    if album.artista_id == previous.artista_id:
        score += 2.0

    # Same decade?
    prev_decade = (previous.anio or 2000) // 10 * 10
    curr_decade = (album.anio or 2000) // 10 * 10
    if prev_decade == curr_decade:
        score += 1.0

    return min(score, 10.0)


def calc_depth(album: Disco) -> float:
    """Depth: more tracks = better experience.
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


@router.post("/calendar/generate-week")
async def generate_week(db: AsyncSession = Depends(get_db)):
    """Generate 7 albums for the current week."""
    result = await db.execute(select(Artist))
    artists = result.scalars().all()
    if not artists:
        raise HTTPException(400, "No artists imported. Import artists first.")

    client = SpotifyClient()
    discogs = DiscogsClient()
    wiki = WikipediaClient()
    try:
        # Get all albums
        all_albums: list[Disco] = []
        for artist in artists:
            albums = await client.get_artist_albums(artist.spotify_id, limit=10)
            for album_data in albums:
                stmt = select(Disco).where(Disco.spotify_album_id == album_data.spotify_id)
                existing = (await db.execute(stmt)).scalar_one_or_none()
                if not existing:
                    tracks = await client.get_album_tracks(album_data.spotify_id)
                    # Get Discogs info
                    discogs_info = await discogs.search_master(artist.nombre, album_data.title)
                    discogs_master_id = discogs_info["id"] if discogs_info else None
                    discogs_genres = []
                    discogs_context = ""
                    if discogs_master_id:
                        master = await discogs.get_master(discogs_master_id)
                        if master:
                            discogs_genres = master.genres or []
                            discogs_context = master.description or ""

                    # Get Wikipedia context
                    wiki_context = await wiki.get_album_context(album_data.title, artist.nombre, album_data.release_date)

                    db.add(Disco(
                        artista_id=artist.id,
                        spotify_album_id=album_data.spotify_id,
                        titulo=album_data.title,
                        anio=int(album_data.release_date[:4]) if album_data.release_date else None,
                        generos=json.dumps(discogs_genres or [artist.nombre]),
                        sello=discogs_info.get("label", "") if discogs_info else "",
                        cover_url=album_data.images[0]["url"] if album_data.images else None,
                        canciones_json=json.dumps(tracks),
                        contexto_historico=wiki_context or discogs_context,
                        discogs_master_id=discogs_master_id,
                        is_classic=1 if (album_data.release_date and int(album_data.release_date[:4]) < 1990) else 0,
                    ))
                    all_albums.append(Disco(
                        artista_id=artist.id,
                        spotify_album_id=album_data.spotify_id,
                        titulo=album_data.title,
                        anio=int(album_data.release_date[:4]) if album_data.release_date else None,
                        generos=json.dumps(discogs_genres or [artist.nombre]),
                        sello="",
                        cover_url=album_data.images[0]["url"] if album_data.images else None,
                        canciones_json=json.dumps(tracks),
                        contexto_historico=wiki_context or discogs_context,
                        discogs_master_id=discogs_master_id,
                        is_classic=1 if (album_data.release_date and int(album_data.release_date[:4]) < 1990) else 0,
                        total_tracks=album_data.total_tracks,
                    ))

        await db.commit()

        # Generate week
        now = datetime.now()
        monday = now - timedelta(days=now.weekday())
        week_id = f"2026-W{now.isocalendar()[1]}"

        await db.execute(delete(CalendarWeekly).where(CalendarWeekly.semana_id == week_id))

        previous_album: Disco | None = None
        for day_offset in range(7):
            date = monday + timedelta(days=day_offset)
            scored = []
            for album in all_albums:
                score = score_album(album, previous_album)
                scored.append((album, score))

            scored.sort(key=lambda x: x[1], reverse=True)
            top5 = scored[:5]
            chosen = top5[0][0]

            db.add(CalendarWeekly(
                semana_id=week_id,
                fecha=date.strftime("%Y-%m-%d"),
                disco_id=chosen.id,
                top5_json=json.dumps([a.spotify_album_id for a, _ in top5]),
                randomize_count=0,
            ))
            previous_album = chosen

        await db.commit()

        album_count = len(await db.execute(select(func.count(Disco.id))))

        return {
            "status": "success",
            "week_id": week_id,
            "albums_indexed": album_count,
            "days_generated": 7,
            "message": f"Semana generada. {album_count} álbumes indexados con info de Discogs/Wikipedia."
        }
    except Exception as e:
        raise HTTPException(500, f"Generation failed: {str(e)}")
    finally:
        await client.close()
        await discogs.close()
        await wiki.close()


@router.get("/calendar/week")
async def get_week(db: AsyncSession = Depends(get_db)):
    """Get current week's calendar."""
    now = datetime.now()
    monday = now - timedelta(days=now.weekday())
    week_id = f"2026-W{now.isocalendar()[1]}"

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


@router.get("/calendar/disc/{disc_id}")
async def get_disc_detail(disc_id: int, db: AsyncSession = Depends(get_db)):
    """Get full disc detail."""
    result = await db.execute(select(Disco).where(Disco.id == disc_id))
    disc = result.scalar_one_or_none()
    if not disc:
        raise HTTPException(404, "Disc not found")

    result = await db.execute(select(Artist).where(Artist.id == disc.artista_id))
    artist = result.scalar_one_or_none()

    return {
        "id": disc.id,
        "spotify_id": disc.spotify_album_id,
        "titulo": disc.titulo,
        "anio": disc.anio,
        "artista": artist.nombre if artist else "Desconocido",
        "genero": json.loads(disc.generos)[0] if disc.generos else "Desconocido",
        "sello": disc.sello or "",
        "cover_url": disc.cover_url or "",
        "is_classic": bool(disc.is_classic),
        "canciones": json.loads(disc.canciones_json) if disc.canciones_json else [],
        "contexto_historico": disc.contexto_historico or "",
        "spotify_url": f"https://open.spotify.com/album/{disc.spotify_album_id}" if disc.spotify_album_id else "",
    }


@router.put("/calendar/{fecha}/randomize")
async def randomize_disc(fecha: str, db: AsyncSession = Depends(get_db)):
    """Randomize a day's disc."""
    result = await db.execute(select(CalendarWeekly).where(CalendarWeekly.fecha == fecha))
    entry = result.scalar_one_or_none()
    if not entry:
        raise HTTPException(404, "Day not found")

    if entry.escuchado:
        raise HTTPException(400, "Ya escuchado — no se puede cambiar")

    if entry.randomize_count >= 2:
        raise HTTPException(400, "Máximo de cambios alcanzado")

    # Parse top 5
    top5_ids = json.loads(entry.top5_json) if entry.top5_json else []
    if len(top5_ids) < 2:
        raise HTTPException(400, "No hay suficientes alternativas")

    # Pick a different disc from top 5
    import random
    current = entry.disco_id
    candidates = [d for d in top5_ids if d != current]
    if not candidates:
        raise HTTPException(400, "No hay alternativas")

    new_id = random.choice(candidates)

    # Verify the new disc exists
    result = await db.execute(select(Disco).where(Disco.spotify_album_id == new_id))
    new_disc = result.scalar_one_or_none()
    if not new_disc:
        raise HTTPException(404, "Alternative disc not found")

    entry.disco_id = new_disc.id
    entry.randomize_count += 1
    await db.commit()

    return {
        "status": "changed",
        "new_disc_id": new_disc.id,
        "new_disc_title": new_disc.titulo,
        "randomize_count": entry.randomize_count,
        "randomize_remaining": 2 - entry.randomize_count,
    }


@router.put("/calendar/{fecha}/listen")
async def mark_listened(fecha: str, db: AsyncSession = Depends(get_db)):
    """Mark a day's disc as listened."""
    result = await db.execute(select(CalendarWeekly).where(CalendarWeekly.fecha == fecha))
    entry = result.scalar_one_or_none()
    if not entry:
        raise HTTPException(404, "Day not found")

    entry.escuchado = 1
    await db.commit()

    return {
        "status": "listened",
        "fecha": fecha,
        "escuchado": True,
    }
