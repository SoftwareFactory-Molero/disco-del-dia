"""Calendar, scoring, and disc detail routes — con webhook Hermes para informes enriquecidos."""

import asyncio
import json
import os
import random
from datetime import datetime, timedelta, date
from calendar import monthrange
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, or_, delete
from database import get_db
from models.base import Artist, Disco, CalendarWeekly, HistorialEscucha, UserToken
from api.routes.auth import require_auth, get_current_user
from services.spotify_client import SpotifyClient, AlbumData
from services.wikipedia_client import WikipediaClient
from services.hermes_webhook import build_disc_payload, request_reports
from api.routes.informes import mark_pending

router = APIRouter(prefix="", tags=["calendar"])

# Pool de artistas aleatorios por semana (7 días × ~6 opciones = ~42)
POOL_SIZE = 42
# Cooldown de álbumes escuchados en meses
LISTEN_COOLDOWN_MONTHS = 6


def calc_novelty(album: Disco) -> float:
    """Novelty: 0-5 puntos. Sin penalizar clásicos."""
    anio = album.anio or 2000
    if anio >= 2020: return 5.0
    elif anio >= 2010: return 4.0
    elif anio >= 2000: return 3.0
    elif anio >= 1990: return 2.0
    else: return 1.0


def calc_historical_connection(album: Disco, previous: Disco | None) -> float:
    """Conexión con anterior: mismo género, década, artista."""
    if not previous: return 5.0
    score = 2.0
    prev_genres_str = previous.genero if hasattr(previous, 'genero') else previous.generos
    curr_genres_str = album.genero if hasattr(album, 'genero') else album.generos
    prev_genres = json.loads(prev_genres_str) if prev_genres_str else []
    curr_genres = json.loads(curr_genres_str) if curr_genres_str else []
    if any(g in curr_genres for g in prev_genres): score += 4.0
    prev_decade = (previous.anio or 2000) // 10 * 10
    curr_decade = (album.anio or 2000) // 10 * 10
    if prev_decade == curr_decade: score += 1.0
    return min(score, 10.0)


def calc_depth(album: Disco) -> float:
    """Profundidad: total_tracks."""
    tracks_count = album.total_tracks or 0
    if tracks_count >= 12: return 10.0
    elif tracks_count >= 8: return 8.0
    elif tracks_count >= 5: return 5.0
    else: return 2.0


def calc_randomness(album: Disco) -> float:
    """Factor aleatorio para variedad. Rango: 0-5."""
    return random.uniform(0, 5.0)


def score_album(album: Disco, previous: Disco | None) -> float:
    """Score total de un álbum."""
    return calc_novelty(album) + calc_historical_connection(album, previous) + calc_depth(album) + calc_randomness(album)


def get_iso_week_id(d: date) -> str:
    """Get ISO week id like '2026-W50'."""
    iso = d.isocalendar()
    return f"{iso[0]}-W{iso[1]:02d}"


async def get_cooldown_album_ids(db: AsyncSession, spotify_id: str) -> set[int]:
    """Get album IDs from calendar days marked listened in the last N months.
    Uses calendario_semanal.fecha (date) as the cooldown reference,
    regardless of historial_escucha data.
    """
    cutoff = datetime.now() - timedelta(days=LISTEN_COOLDOWN_MONTHS * 30)
    stmt = (
        select(CalendarWeekly.disco_id)
        .where(
            CalendarWeekly.user_spotify_id == spotify_id,
            CalendarWeekly.escuchado == 1,
            CalendarWeekly.fecha >= cutoff.isoformat()
        )
    )
    result = await db.execute(stmt)
    return {row[0] for row in result.all()}


def build_week_entries(
    month_dates: list[date],
    week_albums_by_artist: dict,
    all_albums: list,
) -> list[tuple[date, Disco, list[Disco]]]:
    """Build calendar entries for a week of dates."""
    week_entries: list[tuple[date, Disco, list[Disco]]] = []
    used_artists_in_week: set[int] = set()
    used_albums_in_week: set[int] = set()
    previous_album: Disco | None = None

    for day_idx, day_date in enumerate(month_dates):
        # Filtrar álbumes: no repetir artista ni álbum en esta semana
        candidates = []
        for artist_id, artist_albums in week_albums_by_artist.items():
            if artist_id not in used_artists_in_week:
                for a in artist_albums:
                    if int(a.id) not in used_albums_in_week:
                        candidates.append(a)

        if not candidates:
            # Fallback: reusar cualquier artista
            for artist_id, artist_albums in week_albums_by_artist.items():
                for a in artist_albums:
                    if int(a.id) not in used_albums_in_week:
                        candidates.append(a)

        if not candidates:
            # Último fallback: todos los álbumes
            candidates = list(all_albums)

        # Puntuar candidatos
        scored = [(album, score_album(album, previous_album)) for album in candidates]
        scored.sort(key=lambda x: x[1], reverse=True)

        top5 = scored[:5]
        chosen = top5[0][0]

        # Marcar artista y álbum como usados
        if chosen.artista_id is not None:
            used_artists_in_week.add(int(chosen.artista_id))
        used_albums_in_week.add(int(chosen.id))

        week_entries.append((day_date, chosen, [a for a, _ in top5]))
        previous_album = chosen

    return week_entries


def save_week_entries(
    db: AsyncSession,
    week_entries: list[tuple],
    spotify_id: str,
) -> list[int]:
    """Save week entries to DB, return selected album IDs."""
    selected_ids = []
    for day_date, chosen, top5 in week_entries:
        fecha = day_date.isoformat()
        week_id = get_iso_week_id(day_date)

        db.add(CalendarWeekly(
            user_spotify_id=spotify_id,
            semana_id=week_id,
            fecha=fecha,
            disco_id=chosen.id,
            top5_json=json.dumps([a.spotify_album_id for a in top5]),
            randomize_count=0,
        ))
        selected_ids.append(chosen.id)
    return selected_ids


@router.post("/calendar/generate-week")
async def generate_week(
    year: int = Query(2026),
    month: int = Query(12),
    week_num: int = Query(1),
    monday_date: str | None = Query(None, description="Monday date YYYY-MM-DD overrides year/month/week_num"),
    db: AsyncSession = Depends(get_db),
    current_user: UserToken = Depends(require_auth)
):
    """Generar UNA semana concreta. monday_date = lunes de la semana a generar."""
    spotify_id: str = current_user.spotify_id  # type: ignore[attr-defined]

    client = SpotifyClient()
    wiki = WikipediaClient()
    try:
        # Si se pasa monday_date, usarlo directamente como anchor
        if monday_date:
            target_monday = datetime.strptime(monday_date, "%Y-%m-%d").date()
            week_dates = [target_monday + timedelta(days=i) for i in range(7)]
            year, month = target_monday.year, target_monday.month
            first_day = date(year, month, 1)
            first_monday = first_day - timedelta(days=first_day.weekday())
            if first_monday < first_day:
                first_monday += timedelta(weeks=1)
            week_num = round((target_monday - first_monday).days / 7) + 1
            # Con monday_date se genera la semana completa, aunque cruce de mes
            month_dates = week_dates
        else:
            # Modo antiguo: year+month+week_num
            first_day = date(year, month, 1)
            last_day = date(year, month, monthrange(year, month)[1])

            # Primer lunes del MES como anchor
            first_monday = first_day - timedelta(days=first_day.weekday())
            if first_monday < first_day:
                first_monday += timedelta(weeks=1)

            target_monday = first_monday + timedelta(weeks=week_num - 1)
            week_dates = [target_monday + timedelta(days=i) for i in range(7)]
            month_dates = [d for d in week_dates if d.year == year and d.month == month]
            if not month_dates:
                raise HTTPException(400, f"Semana {week_num} fuera de rango para {year}-{month:02d}")
        # No duplicar: solo se generan los días que aún no tienen disco
        taken = set((await db.execute(select(CalendarWeekly.fecha).where(
            CalendarWeekly.user_spotify_id == spotify_id,
            CalendarWeekly.fecha.in_([d.isoformat() for d in month_dates]),
        ))).scalars().all())
        month_dates = [d for d in month_dates if d.isoformat() not in taken]
        if not month_dates:
            raise HTTPException(409, "Esa semana ya está generada")

        # Paso 1: Obtener artistas del usuario
        stmt = select(Artist).where(Artist.user_spotify_id == spotify_id)
        result = await db.execute(stmt)
        all_artists = [row[0] for row in result.all()]
        if not all_artists:
            raise HTTPException(400, "No artists imported. Import artists first.")

        # Paso 2: Seleccionar pool aleatorio de artistas (~40)
        week_artist_pool = list(all_artists)
        random.shuffle(week_artist_pool)
        week_artist_pool = week_artist_pool[:POOL_SIZE]

        async def fetch_albums(artist: Artist) -> list[AlbumData] | Exception:
            return await client.get_artist_albums(artist.spotify_id, limit=5)

        tasks = [fetch_albums(a) for a in week_artist_pool]
        album_lists = await asyncio.gather(*tasks, return_exceptions=True)

        seen_ids: set[str] = set()
        all_albums_raw: list[tuple[AlbumData, Artist]] = []
        for i, artist in enumerate(week_artist_pool):
            albums = album_lists[i]
            if isinstance(albums, Exception) or not isinstance(albums, list):
                continue
            for album in albums:
                if album.spotify_id not in seen_ids:
                    seen_ids.add(album.spotify_id)
                    all_albums_raw.append((album, artist))

        # Paso 3: Crear objetos Disco en DB
        new_discoes = []
        for album_data, artist in all_albums_raw:
            stmt = select(Disco).where(Disco.spotify_album_id == album_data.spotify_id, Disco.user_spotify_id == spotify_id)
            existing = (await db.execute(stmt)).scalar_one_or_none()
            if not existing:
                disco = Disco(
                    user_spotify_id=spotify_id,
                    artista_id=artist.id,
                    spotify_album_id=album_data.spotify_id,
                    titulo=album_data.title,
                    anio=int(album_data.release_date[:4]) if album_data.release_date else None,
                    genero=json.dumps([artist.nombre]),
                    sello="",
                    cover_url=album_data.images[0]["url"] if album_data.images and len(album_data.images) > 0 else None,
                    canciones_json=None,
                    contexto_historico=None,
                    discogs_master_id=None,
                    is_classic=1 if (album_data.release_date and int(album_data.release_date[:4]) < 1990) else 0,
                    total_tracks=album_data.total_tracks,
                )
                db.add(disco)
                new_discoes.append(disco)

        if new_discoes:
            await db.commit()

        # Paso 4: Obtener todos los álbumes del usuario
        stmt = select(Disco).where(Disco.user_spotify_id == spotify_id)
        result = await db.execute(stmt)
        all_albums_raw_db = result.scalars().all()
        if not all_albums_raw_db:
            raise HTTPException(400, "No albums found. Try importing again.")

        all_albums: list[Disco] = []
        for a in all_albums_raw_db:
            a.id = int(a.id)  # type: ignore[assignment]
            a.artista_id = int(a.artista_id) if a.artista_id is not None else None  # type: ignore[assignment]
            all_albums.append(a)

        # Paso 5: Cooldown — álbumes escuchados en los últimos 6 meses
        cooldown_ids = await get_cooldown_album_ids(db, spotify_id)

        # month_dates ya calculado arriba (líneas 243-268)
        # Paso 6: Algoritmo por semana
        week_artist_pool = list(all_artists)
        random.shuffle(week_artist_pool)
        week_artist_pool = week_artist_pool[:POOL_SIZE]

        week_albums_by_artist: dict[int, list[Disco]] = {}
        for artist in week_artist_pool:
            artist_albums = [a for a in all_albums if a.artista_id == artist.id]
            if artist_albums:
                filtered = [a for a in artist_albums if a.id not in cooldown_ids]
                if not filtered:
                    filtered = [min(artist_albums, key=lambda a: a.anio or 9999)]
                week_albums_by_artist[int(artist.id)] = filtered

        week_entries = build_week_entries(month_dates, week_albums_by_artist, all_albums)

        # Paso 8: Guardar
        selected_ids = save_week_entries(db, week_entries, spotify_id)
        await db.commit()

        # Paso 9: Enriquecer
        if selected_ids:
            stmt = select(Disco).where(Disco.id.in_(selected_ids), Disco.user_spotify_id == spotify_id)
            result = await db.execute(stmt)
            selected_albums = result.scalars().all()
            async def enrich_album(disco: Disco):
                if not disco.canciones_json or not disco.contexto_historico:
                    tracks = await client.get_album_tracks(disco.spotify_album_id)
                    disco.canciones_json = json.dumps(tracks)
                    if not disco.contexto_historico:
                        disco.contexto_historico = await wiki.get_album_context(
                            disco.titulo, "", disco.anio
                        )
            await asyncio.gather(*[enrich_album(a) for a in selected_albums])
            await db.commit()

            # Paso 10: pedir informes a Hermes (único generador; asíncrono, no bloquea)
            top_names = [str(x.nombre) for x in sorted(
                all_artists, key=lambda x: x.agregado_en or datetime.min, reverse=True)[:15]]
            artist_names = {int(x.id): str(x.nombre) for x in all_artists}
            week_discs = [
                build_disc_payload(d, artist_names.get(int(d.artista_id), "") if d.artista_id else "", top_names)
                for d in selected_albums
            ]
            if await request_reports(week_discs, get_iso_week_id(month_dates[0])):
                mark_pending(d.id for d in selected_albums)

        return {
            "status": "success",
            "week": week_num,
            "month": f"{year}-{month:02d}",
            "days_generated": len(month_dates),
            "week_id": get_iso_week_id(month_dates[0]),
            "message": f"Semanas {week_num} generada. {len(month_dates)} días.",
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"Generation failed: {str(e)}")
    finally:
        await client.close()
        await wiki.close()


@router.post("/calendar/generate-month")
async def generate_month(
    year: int = 2026,
    month: int = 12,
    db: AsyncSession = Depends(get_db),
    current_user: UserToken = Depends(require_auth)
):
    """Generar álbumes para un mes completo llamando generate-week por semana."""
    spotify_id: str = current_user.spotify_id  # type: ignore[attr-defined]

    # Calcular cuántas semanas tiene el mes
    first_day = date(year, month, 1)
    last_day = date(year, month, monthrange(year, month)[1])
    first_monday = first_day - timedelta(days=(first_day.weekday() - 0) % 7)

    # Contar semanas con días del mes
    week_count = 0
    current = first_monday
    while current <= last_day:
        week_dates = [current + timedelta(days=i) for i in range(7)]
        if any(d.year == year and d.month == month for d in week_dates):
            week_count += 1
        current += timedelta(weeks=1)

    # Limpiar mes
    start_date = f"{year}-{month:02d}-01"
    end_date = f"{year}-{month:02d}-{monthrange(year, month)[1]:02d}"
    await db.execute(
        delete(CalendarWeekly).where(
            CalendarWeekly.fecha >= start_date,
            CalendarWeekly.fecha <= end_date,
            CalendarWeekly.user_spotify_id == spotify_id
        )
    )
    await db.commit()

    # Generar semana por semana
    for wn in range(1, week_count + 1):
        try:
            await generate_week(
                year=year, month=month, week_num=wn, db=db,
                current_user=current_user
            )
        except HTTPException as e:
            if "fuera de rango" in str(e.detail):
                continue  # Week doesn't have days in this month
            raise

    album_count = (await db.execute(
        select(func.count(Disco.id)).where(Disco.user_spotify_id == spotify_id)
    )).scalar_one()

    return {
        "status": "success",
        "month": f"{year}-{month:02d}",
        "weeks_generated": week_count,
        "albums_indexed": album_count,
        "message": f"Mes generado. {week_count} semanas, {album_count} álbumes indexados."
    }


@router.get("/calendar/month")
async def get_month(
    year: int = Query(2026),
    month: int = Query(12),
    db: AsyncSession = Depends(get_db),
    current_user: UserToken = Depends(require_auth)
):
    """Obtener todos los días de un mes."""
    now = datetime.now()
    days_in_month = monthrange(year, month)[1]

    stmt = select(CalendarWeekly).where(
        CalendarWeekly.fecha >= f"{year}-{month:02d}-01",
        CalendarWeekly.fecha <= f"{year}-{month:02d}-{days_in_month:02d}",
        CalendarWeekly.user_spotify_id == current_user.spotify_id  # type: ignore[attr-defined]
    ).order_by(CalendarWeekly.fecha)
    result = await db.execute(stmt)
    entries = result.scalars().all()

    return [
        {
            "fecha": e.fecha,
            "dia": int(e.fecha.split('-')[2]),
            "disc_id": e.disco_id,
            "es_hoy": e.fecha == now.strftime("%Y-%m-%d"),
            "es_pasado": e.fecha < now.strftime("%Y-%m-%d"),
            "escuchado": bool(e.escuchado),
            "randomize_count": e.randomize_count,
        }
        for e in entries
    ]


@router.get("/calendar/week")
async def get_week(db: AsyncSession = Depends(get_db), current_user: UserToken = Depends(require_auth)):
    """Obtener semana actual con detalles."""
    now = datetime.now()
    monday = now - timedelta(days=now.weekday())
    week_id = get_iso_week_id(now)

    stmt = select(CalendarWeekly).where(
        CalendarWeekly.semana_id == week_id,
        CalendarWeekly.user_spotify_id == current_user.spotify_id  # type: ignore[attr-defined]
    ).order_by(CalendarWeekly.fecha)
    result = await db.execute(stmt)
    entries = result.scalars().all()

    if not entries:
        for i in range(1, 53):
            test_monday = monday - timedelta(weeks=i)
            test_week_id = get_iso_week_id(test_monday)
            stmt = select(CalendarWeekly).where(
                CalendarWeekly.semana_id == test_week_id,
                CalendarWeekly.user_spotify_id == current_user.spotify_id  # type: ignore[attr-defined]
            ).order_by(CalendarWeekly.fecha)
            result = await db.execute(stmt)
            entries = result.scalars().all()
            if entries:
                break

    return [
        {
            "fecha": e.fecha,
            "es_hoy": e.fecha == now.strftime("%Y-%m-%d"),
            "es_pasado": e.fecha < now.strftime("%Y-%m-%d"),
            "escuchado": bool(e.escuchado),
            "randomize_count": e.randomize_count,
        }
        for e in entries
    ]


@router.get("/calendar/disc/{disc_id}")
async def get_disc_detail(disc_id: int, db: AsyncSession = Depends(get_db), current_user: UserToken = Depends(require_auth)):
    """Obtener detalle completo de un disco."""
    stmt = select(Disco).where(Disco.id == disc_id, Disco.user_spotify_id == current_user.spotify_id)  # type: ignore[attr-defined]
    result = await db.execute(stmt)
    disc = result.scalar_one_or_none()
    if not disc:
        raise HTTPException(404, "Disc not found")

    result = await db.execute(select(Artist).where(Artist.id == disc.artista_id, Artist.user_spotify_id == current_user.spotify_id))  # type: ignore[attr-defined]
    artist = result.scalar_one_or_none()

    return {
        "id": disc.id,
        "spotify_id": disc.spotify_album_id,
        "titulo": disc.titulo,
        "anio": disc.anio,
        "artista": artist.nombre if artist else "Desconocido",
        "genero": json.loads(disc.genero)[0] if disc.genero else "Desconocido",
        "sello": disc.sello or "",
        "cover_url": disc.cover_url or "",
        "is_classic": bool(disc.is_classic),
        "canciones": json.loads(disc.canciones_json) if disc.canciones_json else [],
        "contexto_historico": disc.contexto_historico or "",
        "spotify_url": f"https://open.spotify.com/album/{disc.spotify_album_id}" if disc.spotify_album_id else "",
    }


@router.get("/calendar/top5/{disc_id}")
async def get_top5(disc_id: int, db: AsyncSession = Depends(get_db), current_user: UserToken = Depends(require_auth)):
    """Obtener las alternativas top5 (EXCLUYENDO el álbum seleccionado)."""
    stmt = select(CalendarWeekly).where(
        CalendarWeekly.disco_id == disc_id,
        CalendarWeekly.user_spotify_id == current_user.spotify_id  # type: ignore[attr-defined]
    ).order_by(CalendarWeekly.fecha)
    result = await db.execute(stmt)
    entries = result.scalars().all()
    if not entries:
        return []
    entry = entries[0]
    if not entry.top5_json:
        return []

    top5_spotify_ids = json.loads(entry.top5_json) if entry.top5_json else []
    if not top5_spotify_ids:
        return []

    # Obtener el disco seleccionado
    stmt = select(Disco).where(Disco.id == disc_id, Disco.user_spotify_id == current_user.spotify_id)  # type: ignore[attr-defined]
    selected_disc = (await db.execute(stmt)).scalar_one_or_none()

    # Obtener todos los discos del top5
    result = await db.execute(select(Disco).where(Disco.spotify_album_id.in_(top5_spotify_ids), Disco.user_spotify_id == current_user.spotify_id))  # type: ignore[attr-defined]
    top5 = [row[0] for row in result.all()]

    # Excluir el disco seleccionado del top5
    selected_album_id = selected_disc.id if selected_disc else None
    alternatives = [d for d in top5 if d.id != selected_album_id]

    # Obtener nombres de artistas para cada disco
    artist_names: dict[int, str] = {}
    for d in alternatives:
        if d.artista_id and d.artista_id not in artist_names:
            stmt = select(Artist).where(Artist.id == d.artista_id, Artist.user_spotify_id == current_user.spotify_id)
            ar = (await db.execute(stmt)).scalar_one_or_none()
            artist_names[d.artista_id] = ar.nombre if ar else ""

    return [
        {
            "id": d.id,
            "spotify_id": d.spotify_album_id,
            "titulo": d.titulo,
            "artista": artist_names.get(d.artista_id, ""),
            "genero": "",
            "sello": "",
            "cover_url": d.cover_url or "",
            "canciones": [],
            "contexto_historico": d.contexto_historico or "",
            "spotify_url": f"https://open.spotify.com/album/{d.spotify_album_id}" if d.spotify_album_id else "",
        }
        for d in alternatives
    ]


@router.put("/calendar/{fecha}/randomize")
async def randomize_disc(fecha: str, db: AsyncSession = Depends(get_db), current_user: UserToken = Depends(require_auth)):
    """Cambiar álbum del día (max 2 veces)."""
    stmt = select(CalendarWeekly).where(CalendarWeekly.fecha == fecha, CalendarWeekly.user_spotify_id == current_user.spotify_id)  # type: ignore[attr-defined]
    result = await db.execute(stmt)
    entries = result.scalars().all()
    entry = entries[0] if entries else None
    if not entry:
        raise HTTPException(404, "Day not found")

    if entry.escuchado:
        raise HTTPException(400, "Ya escuchado — no se puede cambiar")

    if entry.randomize_count >= 2:
        raise HTTPException(400, "Máximo de cambios alcanzado")

    top5_ids = json.loads(entry.top5_json) if entry.top5_json else []
    if len(top5_ids) < 2:
        raise HTTPException(400, "No hay suficientes alternativas")

    current = entry.disco_id
    candidates = [d for d in top5_ids if d != current]
    if not candidates:
        raise HTTPException(400, "No hay alternativas")

    new_id = random.choice(candidates)

    result = await db.execute(select(Disco).where(Disco.spotify_album_id == new_id, Disco.user_spotify_id == current_user.spotify_id))  # type: ignore[attr-defined]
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
async def mark_listened(fecha: str, db: AsyncSession = Depends(get_db), current_user: UserToken = Depends(require_auth)):
    """Marcar un día como escuchado."""
    stmt = select(CalendarWeekly).where(CalendarWeekly.fecha == fecha, CalendarWeekly.user_spotify_id == current_user.spotify_id)  # type: ignore[attr-defined]
    result = await db.execute(stmt)
    entries = result.scalars().all()
    entry = entries[0] if entries else None
    if not entry:
        raise HTTPException(404, "Day not found")

    entry.escuchado = 1
    await db.commit()

    return {
        "status": "listened",
        "fecha": fecha,
        "escuchado": True,
    }


@router.get("/artists")
async def get_artists(
    db: AsyncSession = Depends(get_db),
    current_user: UserToken = Depends(require_auth),
    search: str = Query("", description="Search by artist name"),
    sort: str = Query("nombre", description="Sort by: nombre, total_days, listened_count"),
    order: str = Query("asc", description="Order: asc, desc"),
    page: int = Query(1, ge=1, description="Page number"),
    per_page: int = Query(50, ge=1, le=200, description="Items per page"),
):
    """Lista de artistas con sus discos asignados en el calendario y estado."""
    stmt = select(Artist).where(Artist.user_spotify_id == current_user.spotify_id)  # type: ignore[attr-defined]

    if search.strip():
        stmt = stmt.where(Artist.nombre.ilike(f"%{search.strip()}%"))

    result = await db.execute(stmt)
    artists = result.scalars().all()

    reverse = order.lower() == "desc"
    if sort == "nombre":
        artists = sorted(artists, key=lambda a: a.nombre or "", reverse=reverse)
    elif sort == "total_days":
        artist_data = []
        for artist in artists:
            stmt = (
                select(CalendarWeekly)
                .join(Disco, CalendarWeekly.disco_id == Disco.id)
                .where(Disco.artista_id == artist.id, CalendarWeekly.user_spotify_id == current_user.spotify_id)  # type: ignore[attr-defined]
            )
            cal_result = await db.execute(stmt)
            total_days = len(cal_result.scalars().all())
            artist_data.append((artist, total_days))
        artist_data.sort(key=lambda x: x[1], reverse=reverse)
        artists = [a for a, _ in artist_data]
    elif sort == "listened_count":
        artist_data = []
        for artist in artists:
            stmt = (
                select(CalendarWeekly)
                .join(Disco, CalendarWeekly.disco_id == Disco.id)
                .where(Disco.artista_id == artist.id, CalendarWeekly.user_spotify_id == current_user.spotify_id)  # type: ignore[attr-defined]
            )
            cal_result = await db.execute(stmt)
            cw_list = cal_result.scalars().all()
            listened = sum(1 for cw in cw_list if bool(cw.escuchado))
            artist_data.append((artist, listened))
        artist_data.sort(key=lambda x: x[1], reverse=reverse)
        artists = [a for a, _ in artist_data]

    start = (page - 1) * per_page
    end = start + per_page
    paginated_artists = artists[start:end]
    total_pages = max(1, (len(artists) + per_page - 1) // per_page)

    out = []
    for artist in paginated_artists:
        stmt = (
            select(CalendarWeekly, Disco)
            .join(Disco, CalendarWeekly.disco_id == Disco.id)
            .where(Disco.artista_id == artist.id, CalendarWeekly.user_spotify_id == current_user.spotify_id)  # type: ignore[attr-defined]
            .order_by(CalendarWeekly.fecha)
        )
        cal_result = await db.execute(stmt)
        rows = cal_result.all()

        albums_in_calendar = []
        listened_count = 0
        total_calendar_days = len(rows)
        for row in rows:
            cw = row[0]
            disco = row[1]
            is_listened = bool(cw.escuchado)
            if is_listened:
                listened_count += 1
            albums_in_calendar.append({
                "id": disco.id,
                "titulo": disco.titulo,
                "anio": disco.anio,
                "cover_url": disco.cover_url or "",
                "spotify_url": f"https://open.spotify.com/album/{disco.spotify_album_id}" if disco.spotify_album_id else "",
                "fecha": cw.fecha,
                "escuchado": is_listened,
            })

        out.append({
            "id": artist.id,
            "nombre": artist.nombre,
            "spotify_id": artist.spotify_id,
            "cover_url": artist.cover_url or "",
            "albums_in_calendar": albums_in_calendar,
            "total_days": total_calendar_days,
            "listened_count": listened_count,
        })

    return {
        "data": out,
        "pagination": {
            "page": page,
            "per_page": per_page,
            "total": len(artists),
            "total_pages": total_pages,
        }
    }


@router.get("/artists/{artist_id}/detail")
async def get_artist_detail(artist_id: int, db: AsyncSession = Depends(get_db), current_user: UserToken = Depends(require_auth)):
    """Detalles de un artista: información + álbumes en calendario."""
    stmt = select(Artist).where(Artist.id == artist_id, Artist.user_spotify_id == current_user.spotify_id)  # type: ignore[attr-defined]
    result = await db.execute(stmt)
    artist = result.scalar_one_or_none()
    if not artist:
        raise HTTPException(404, "Artist not found")

    stmt = (
        select(CalendarWeekly, Disco)
        .join(Disco, CalendarWeekly.disco_id == Disco.id)
        .where(Disco.artista_id == artist.id, CalendarWeekly.user_spotify_id == current_user.spotify_id)  # type: ignore[attr-defined]
        .order_by(CalendarWeekly.fecha)
    )
    cal_result = await db.execute(stmt)
    rows = cal_result.all()

    albums_in_calendar = []
    listened_count = 0
    total_calendar_days = len(rows)
    for row in rows:
        cw = row[0]
        disco = row[1]
        is_listened = bool(cw.escuchado)
        if is_listened:
            listened_count += 1
        albums_in_calendar.append({
            "id": disco.id,
            "titulo": disco.titulo,
            "anio": disco.anio,
            "cover_url": disco.cover_url or "",
            "spotify_url": f"https://open.spotify.com/album/{disco.spotify_album_id}" if disco.spotify_album_id else "",
            "fecha": cw.fecha,
            "escuchado": is_listened,
        })

    genres_str = artist.generos
    genres = json.loads(genres_str) if genres_str else []

    return {
        "id": artist.id,
        "nombre": artist.nombre,
        "spotify_id": artist.spotify_id,
        "cover_url": artist.cover_url or "",
        "genres": genres,
        "albums_in_calendar": albums_in_calendar,
        "total_days": total_calendar_days,
        "listened_count": listened_count,
    }
