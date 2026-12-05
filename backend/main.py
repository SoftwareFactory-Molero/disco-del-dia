"""Disco del Día — FastAPI application."""

import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager

from api.routes.auth import router as auth_router
from api.routes.spotify import router as spotify_router
from api.routes.calendar import router as calendar_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    from database import engine
    from models.base import Base
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    await engine.dispose()


app = FastAPI(
    title="Disco del Día",
    version="0.2.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router, prefix="/api/auth/spotify", tags=["spotify-auth"])
app.include_router(spotify_router, prefix="/api", tags=["spotify"])
app.include_router(calendar_router, prefix="/api/calendar", tags=["calendar"])


@app.get("/health")
def health_check():
    return {"status": "ok", "service": "disco-del-dia", "version": "0.2.0"}
