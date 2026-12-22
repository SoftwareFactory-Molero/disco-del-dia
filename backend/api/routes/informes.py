"""Informes de disco: los genera el agente de Hermes vía webhook; aquí solo se sirven y se guardan."""

import hmac
import os
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from fastapi.requests import Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from api.routes.auth import require_auth
from database import get_db
from models.base import Artist, CalendarWeekly, Disco, Informe
from services.hermes_webhook import build_disc_payload, request_reports

router = APIRouter(prefix="/informes", tags=["reports"])

MIN_REPORT_CHARS = 800
# No reenviar la misma petición mientras el agente trabaja (evita lanzar N agentes).
PENDING_TTL = timedelta(minutes=30)
_pending: dict[int, datetime] = {}


def _check_api_key(request: Request, body: dict) -> None:
    expected = os.getenv("REPORTS_API_KEY", "")
    given = request.headers.get("x-api-key", "") or body.get("api_key", "") or ""
    if not expected or not hmac.compare_digest(given.encode(), expected.encode()):
        raise HTTPException(401, "Invalid API key")


def mark_pending(disc_ids) -> None:
    """Marca informes ya pedidos (p. ej. al generar una semana) para no pedirlos dos veces."""
    now = datetime.utcnow()
    for disc_id in disc_ids:
        _pending[int(disc_id)] = now


async def _upsert(db: AsyncSession, disc_id: int, texto: str) -> None:
    existing = (await db.execute(select(Informe).where(Informe.disco_id == disc_id))).scalar_one_or_none()
    if existing:
        existing.texto = texto  # type: ignore[assignment]
        existing.fecha_generacion = datetime.utcnow()  # type: ignore[assignment]
    else:
        db.add(Informe(disco_id=disc_id, texto=texto))


async def _request_for_disc(disc_id: int, db: AsyncSession, spotify_id: str) -> bool:
    disco = (await db.execute(
        select(Disco).where(Disco.id == disc_id, Disco.user_spotify_id == spotify_id)
    )).scalar_one_or_none()
    if not disco:
        raise HTTPException(404, "Disc not found")
    artist = (await db.execute(select(Artist).where(Artist.id == disco.artista_id))).scalar_one_or_none()
    top = (await db.execute(
        select(Artist).where(Artist.user_spotify_id == spotify_id).order_by(Artist.agregado_en.desc()).limit(15)
    )).scalars().all()
    payload = build_disc_payload(disco, str(artist.nombre) if artist else "", [str(a.nombre) for a in top])
    return await request_reports([payload], f"disc-{disc_id}")


@router.get("/week/{year}/{month}/{week}")
async def get_week_reports(
    year: int,
    month: int,
    week: int,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_auth),
):
    """Informes de todos los discos de una semana."""
    spotify_id: str = current_user.spotify_id  # type: ignore[attr-defined]
    entries = (await db.execute(
        select(CalendarWeekly).where(
            CalendarWeekly.user_spotify_id == spotify_id,
            CalendarWeekly.semana_id == f"{year}-W{week:02d}",
        ).order_by(CalendarWeekly.fecha)
    )).scalars().all()

    reports = []
    for entry in entries:
        disco = (await db.execute(select(Disco).where(Disco.id == entry.disco_id))).scalar_one_or_none()
        artist = None
        if disco and disco.artista_id:
            artist = (await db.execute(select(Artist).where(Artist.id == disco.artista_id))).scalar_one_or_none()
        informe = (await db.execute(select(Informe).where(Informe.disco_id == entry.disco_id))).scalar_one_or_none()
        reports.append({
            "fecha": entry.fecha,
            "disc_id": int(disco.id) if disco else None,
            "titulo": str(disco.titulo) if disco else "Unknown",
            "artista": str(artist.nombre) if artist else "",
            "informe": informe.texto if informe and informe.texto else None,
        })
    return reports


@router.get("/{disc_id}")
async def get_informe(
    disc_id: int,
    solicitar: bool = True,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_auth),
):
    """Informe del disco. Si no existe lo pide a Hermes una vez (con solicitar=false solo consulta)."""
    spotify_id: str = current_user.spotify_id  # type: ignore[attr-defined]
    if not (await db.execute(select(Disco.id).where(Disco.id == disc_id, Disco.user_spotify_id == spotify_id))).first():
        raise HTTPException(404, "Disc not found")
    informe = (await db.execute(select(Informe).where(Informe.disco_id == disc_id))).scalar_one_or_none()
    if informe and informe.texto:  # type: ignore[attr-defined]
        return {"disc_id": disc_id, "texto": informe.texto, "generado": True, "estado": "listo"}

    since = _pending.get(disc_id)
    if since and datetime.utcnow() - since < PENDING_TTL:
        return {"disc_id": disc_id, "generado": False, "estado": "pendiente"}
    if not solicitar:
        return {"disc_id": disc_id, "generado": False, "estado": "sin_informe"}

    ok = await _request_for_disc(disc_id, db, spotify_id)
    if ok:
        _pending[disc_id] = datetime.utcnow()
    return {"disc_id": disc_id, "generado": False, "estado": "pendiente" if ok else "error"}


@router.post("/solicitar/{disc_id}")
async def solicitar_informe(
    disc_id: int,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_auth),
):
    """Fuerza (re)generar el informe de un disco aunque ya exista."""
    spotify_id: str = current_user.spotify_id  # type: ignore[attr-defined]
    ok = await _request_for_disc(disc_id, db, spotify_id)
    if ok:
        _pending[disc_id] = datetime.utcnow()
    return {"disc_id": disc_id, "solicitado": ok}


@router.post("/save")
async def save_informe(request: Request, db: AsyncSession = Depends(get_db)):
    """Guarda un informe. Lo llama el agente de Hermes (cabecera x-api-key)."""
    body = await request.json()
    _check_api_key(request, body)
    disc_id = body.get("disc_id")
    texto = (body.get("texto") or "").strip()
    if not disc_id or not texto:
        raise HTTPException(400, "Missing disc_id or texto")
    if len(texto) < MIN_REPORT_CHARS:
        raise HTTPException(422, f"Informe demasiado corto (<{MIN_REPORT_CHARS} caracteres)")
    if not (await db.execute(select(Disco).where(Disco.id == disc_id))).scalar_one_or_none():
        raise HTTPException(404, "Disc not found")
    await _upsert(db, int(disc_id), texto)
    await db.commit()
    _pending.pop(int(disc_id), None)
    return {"disc_id": disc_id, "saved": True}
