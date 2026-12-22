"""Aislamiento entre usuarios. Uso (en el contenedor): python tests/test_multiusuario.py"""
import asyncio, os, sys, tempfile

os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{tempfile.mkdtemp()}/t.db"
os.environ["JWT_SECRET"] = "secreto-solo-para-pruebas-0123456789abcdef"
os.environ["HERMES_WEBHOOK_ENABLED"] = "false"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import httpx
from database import async_session, engine
from main import app
from models.base import Artist, Base, UserToken
from api.routes.auth import create_jwt_token
from api.routes import calendar as cal
from services.spotify_client import AlbumData


class FakeSpotify:
    async def get_artist_albums(self, artist_id, limit=5):
        return [AlbumData(spotify_id=f"alb-{artist_id}-{i}", title=f"Disco {artist_id} {i}",
                          release_date="2001-01-01", total_tracks=1, images=[]) for i in range(3)]

    async def get_album_tracks(self, album_id):
        return [{"name": "t", "duration_ms": 1000}]

    async def close(self):
        pass


class FakeWiki:
    async def get_album_context(self, *a):
        return ""

    async def close(self):
        pass


def client(uid=None):
    cookies = {"session": create_jwt_token(uid)} if uid else {}
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t", cookies=cookies)


async def main():
    cal.SpotifyClient, cal.WikipediaClient = FakeSpotify, FakeWiki
    async with engine.begin() as c:
        await c.run_sync(Base.metadata.create_all)
    async with async_session() as db:
        for uid in ("ana", "bea"):
            db.add(UserToken(spotify_id=uid, access_token="x"))
            for i in range(8):  # las dos siguen a los MISMOS artistas
                db.add(Artist(spotify_id=f"art{i}", user_spotify_id=uid, nombre=f"Artista {i}"))
        await db.commit()

    failures = []

    def check(cond, msg):
        if not cond:
            failures.append(msg)

    async with client("ana") as ana, client("bea") as bea, client() as anon:
        url = "/api/calendar/generate-week?monday_date=2027-01-11"
        for name, c in (("ana", ana), ("bea", bea)):
            r = await c.post(url)
            check(r.status_code == 200, f"{name} no puede generar su semana: {r.status_code} {r.text[:120]}")
        days_a = (await ana.get("/api/calendar/month?year=2027&month=1")).json()
        days_b = (await bea.get("/api/calendar/month?year=2027&month=1")).json()
        check(len(days_a) == 7 and len(days_b) == 7, f"calendarios: ana={len(days_a)} bea={len(days_b)}")
        ids_a, ids_b = {d["disc_id"] for d in days_a}, {d["disc_id"] for d in days_b}
        check(not ids_a & ids_b, "comparten filas de disco")
        if days_a:
            disc = days_a[0]["disc_id"]
            for path in (f"/api/calendar/disc/{disc}", f"/api/informes/{disc}?solicitar=false"):
                r = await bea.get(path)
                check(r.status_code == 404, f"bea accede a algo de ana: {path} -> {r.status_code}")
            r = await ana.put("/api/calendar/2027-01-11/randomize")
            check(r.status_code == 200, f"cambiar disco falla: {r.status_code} {r.text[:120]}")
            await ana.put("/api/calendar/2027-01-12/listen")
            check((await ana.get("/api/profile")).json()["stats"]["listened"] == 1, "no cuenta los escuchados")
            check((await bea.get("/api/profile")).json()["stats"]["listened"] == 0, "bea ve escuchados de ana")
        for path in ("/api/calendar/month", "/api/artists", "/api/profile", "/api/informes/1"):
            r = await anon.get(path)
            check(r.status_code == 401, f"sin sesión {path} -> {r.status_code}")

    await engine.dispose()
    print("\n".join("FALLA: " + f for f in failures) or "OK: usuarios aislados")
    sys.exit(bool(failures))


asyncio.run(main())
