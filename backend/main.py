"""Disco del Día — FastAPI application."""

import os
from fastapi import FastAPI, Response
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from sqlalchemy import text

import settings

from api.routes.auth import router as auth_router
from api.routes.spotify import router as spotify_router
from api.routes.calendar import router as calendar_router
from api.routes.profile import router as profile_router
from api.routes.informes import router as informes_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings.validate()
    from database import engine
    from models.base import Base
    from migrations import migrate
    await migrate(engine)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    await engine.dispose()


app = FastAPI(
    title="Disco del Día",
    version=settings.APP_VERSION,
    lifespan=lifespan,
)

# La app y la API comparten origen (nginx): CORS solo si se configura explícitamente
_origins = [o.strip() for o in os.getenv("CORS_ORIGINS", "").split(",") if o.strip()]
if _origins:
    app.add_middleware(CORSMiddleware, allow_origins=_origins, allow_credentials=True,
                       allow_methods=["GET", "POST", "PUT"], allow_headers=["Content-Type", "X-API-Key"])

app.include_router(auth_router, prefix="/api/auth", tags=["spotify-auth"])
app.include_router(spotify_router, prefix="/api", tags=["spotify"])
app.include_router(calendar_router, prefix="/api", tags=["calendar"])
app.include_router(profile_router, prefix="/api", tags=["profile"])
app.include_router(informes_router, prefix="/api", tags=["reports"])


@app.get("/health")
async def health_check(response: Response):
    from database import engine
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
    except Exception:  # noqa: BLE001
        response.status_code = 503
        return {"status": "db_error", "env": settings.APP_ENV, "version": settings.APP_VERSION}
    return {"status": "ok", "env": settings.APP_ENV, "version": settings.APP_VERSION}
