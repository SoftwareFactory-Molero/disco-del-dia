"""Importar dos veces no duplica artistas. Uso (en el contenedor): python tests/test_import_idempotente.py"""
import asyncio, os, sys, tempfile
from types import SimpleNamespace

os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{tempfile.mkdtemp()}/t.db"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import select
from database import engine
from models.base import Artist, Base
from sqlalchemy.ext.asyncio import AsyncSession
import api.routes.spotify as mod

NAME = {"v": "Soen"}


class FakeClient:
    async def get_user_top_artists(self, **_):
        return [{"id": "a", "name": NAME["v"], "genres": []}]

    async def get_user_followed_artists(self, **_):
        return [{"id": "a", "name": NAME["v"]}, {"id": "b", "name": "Marea"}]

    async def close(self):
        pass


async def main():
    mod.SpotifyClient = FakeClient
    async with engine.begin() as c:
        await c.run_sync(Base.metadata.create_all)
    user = SimpleNamespace(spotify_id="u1", refresh_token=None, access_token="x")
    async with AsyncSession(engine) as db:
        first = await mod.import_artists(current_user=user, db=db)
        NAME["v"] = "Soen (nuevo)"
        second = await mod.import_artists(current_user=user, db=db)
        rows = (await db.execute(select(Artist.spotify_id, Artist.nombre).order_by(Artist.spotify_id))).all()
    assert (first["imported"], second["imported"], second["total_artists"]) == (2, 0, 2), (first, second)
    assert [tuple(r) for r in rows] == [("a", "Soen (nuevo)"), ("b", "Marea")], rows
    await engine.dispose()
    print("OK: idempotente")


asyncio.run(main())
