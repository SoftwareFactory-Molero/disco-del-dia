"""Disco del Día — FastAPI application."""

import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager

from api.routes.auth import router as auth_router
from api.routes.spotify import router as spotify_router
from api.routes.calendar import router as calendar_router
from api.routes.profile import router as profile_router
from api.routes.informes import router as informes_router


@asynccontextmanager
async def lifespan(app: FastAPI):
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
    version="0.12.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router, prefix="/api/auth", tags=["spotify-auth"])
app.include_router(spotify_router, prefix="/api", tags=["spotify"])
app.include_router(calendar_router, prefix="/api", tags=["calendar"])
app.include_router(profile_router, prefix="/api", tags=["profile"])
app.include_router(informes_router, prefix="/api", tags=["reports"])


@app.get("/health")
def health_check():
    return {"status": "ok", "service": "disco-del-dia", "version": "0.3.0"}
