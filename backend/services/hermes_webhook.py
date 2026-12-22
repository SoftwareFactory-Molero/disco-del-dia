"""Cliente del webhook de Hermes: único generador de informes de disco.

El backend NO genera informes. Envía los datos del disco al webhook de Hermes
(firma HMAC V2), un agente investiga (Wikipedia, Discogs...) y guarda el informe
llamando a POST /api/informes/save con REPORTS_API_KEY.
"""

import asyncio
import hashlib
import hmac
import json
import logging
import os
import time
from typing import Iterable

import requests

log = logging.getLogger("hermes_webhook")

WEBHOOK_URL = os.getenv("HERMES_WEBHOOK_URL", "http://127.0.0.1:8644/webhooks/disco-batch-reports")
WEBHOOK_SECRET = os.getenv("HERMES_WEBHOOK_SECRET", "")
WEBHOOK_ENABLED = os.getenv("HERMES_WEBHOOK_ENABLED", "true").lower() == "true"
WEBHOOK_TIMEOUT = float(os.getenv("HERMES_WEBHOOK_TIMEOUT", "10"))


def build_disc_payload(disco, artista: str, top_artists: Iterable[str] = ()) -> dict:
    """Datos de un disco para el agente. `artista` es el NOMBRE (no el id)."""
    try:
        canciones = [t.get("name", "") for t in json.loads(disco.canciones_json or "[]")]
    except (json.JSONDecodeError, TypeError, AttributeError):
        canciones = []
    # Campos PLANOS (strings): el webhook trunca listas/dicts anidados a 2000 caracteres.
    return {
        "disc_id": int(disco.id),
        "titulo": str(disco.titulo),
        "artista": artista,
        "anio": disco.anio,
        "sello": getattr(disco, "sello", None) or "",
        "total_tracks": disco.total_tracks,
        "canciones": " | ".join(c for c in canciones if c)[:1500],
        "contexto_historico": (disco.contexto_historico or "")[:1200],
        "discogs_master_id": disco.discogs_master_id or "",
        "spotify_album_id": str(disco.spotify_album_id or ""),
        "top_artistas_usuario": ", ".join(list(top_artists)[:15]),
    }


def _post_one(disc: dict, week_id: str) -> bool:
    """Un POST por disco con campos planos (el webhook trunca los anidados a 2000 caracteres)."""
    body = json.dumps({"task": "generate_report", "week_id": week_id, **disc}).encode()
    ts = str(int(time.time()))
    sig = hmac.new(WEBHOOK_SECRET.encode(), f"{ts}.{body.decode()}".encode(), hashlib.sha256).hexdigest()
    try:
        resp = requests.post(
            WEBHOOK_URL,
            data=body,
            headers={
                "Content-Type": "application/json",
                "X-Webhook-Signature-V2": sig,
                "X-Webhook-Timestamp": ts,
            },
            timeout=WEBHOOK_TIMEOUT,
        )
    except requests.RequestException as e:
        log.error("Webhook Hermes inalcanzable: %s", e)
        return False
    if resp.status_code in (200, 202):
        log.info("Webhook Hermes OK (%s) disco %s, semana %s", resp.status_code, disc.get("disc_id"), week_id)
        return True
    log.error("Webhook Hermes rechazó el disco %s: %s %s", disc.get("disc_id"), resp.status_code, resp.text[:200])
    return False


def _post_all(discs: list[dict], week_id: str) -> int:
    if not WEBHOOK_ENABLED:
        log.info("Webhook Hermes desactivado")
        return 0
    if not WEBHOOK_SECRET:
        log.error("HERMES_WEBHOOK_SECRET no definido")
        return 0
    return sum(_post_one(d, week_id) for d in discs)


async def request_reports(discs: list[dict], week_id: str) -> bool:
    """Pide informes a Hermes sin bloquear el event loop. True si el webhook aceptó TODOS los discos."""
    if not discs:
        return False
    return await asyncio.to_thread(_post_all, discs, week_id) == len(discs)
