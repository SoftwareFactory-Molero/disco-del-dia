"""Base models."""

from sqlalchemy import Column, Integer, String, DateTime, Index, func
from database import Base


class UserBase(Base):
    __abstract__ = True

    id = Column(Integer, primary_key=True, autoincrement=True)
    created_at = Column(DateTime, server_default=func.now())


class UserToken(Base):
    """Store OAuth tokens for users."""
    __tablename__ = "user_tokens"

    id = Column(Integer, primary_key=True, autoincrement=True)
    spotify_id = Column(String, nullable=False, index=True)
    display_name = Column(String, nullable=True)
    email = Column(String, nullable=True)
    access_token = Column(String, nullable=False)
    refresh_token = Column(String, nullable=True)
    token_expiry = Column(DateTime, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


class Artist(Base):
    """Artist from user's Spotify library."""
    __tablename__ = "artistas"
    __table_args__ = (Index("uq_artistas_usuario_spotify", "user_spotify_id", "spotify_id", unique=True),)

    id = Column(Integer, primary_key=True, autoincrement=True)
    spotify_id = Column(String, nullable=False)
    user_spotify_id = Column(String, nullable=True, index=True)  # User who owns this artist
    nombre = Column(String, nullable=False)
    generos = Column(String, nullable=True)  # JSON array
    cover_url = Column(String, nullable=True)  # Artist image URL
    agregado_en = Column(DateTime, server_default=func.now())


class Disco(Base):
    """Album/disc."""
    __tablename__ = "discos"
    __table_args__ = (Index("uq_discos_usuario_album", "user_spotify_id", "spotify_album_id", unique=True),)

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_spotify_id = Column(String, nullable=True, index=True)  # User who owns this disc
    artista_id = Column(Integer, nullable=True)
    spotify_album_id = Column(String, nullable=True)
    titulo = Column(String, nullable=False)
    anio = Column(Integer, nullable=True)
    total_tracks = Column(Integer, nullable=True)
    genero = Column(String, nullable=True)
    sello = Column(String, nullable=True)
    cover_url = Column(String, nullable=True)
    is_classic = Column(Integer, default=0)  # 0=not, 1=yes
    canciones_json = Column(String, nullable=True)  # JSON array
    contexto_historico = Column(String, nullable=True)  # Wikipedia extract
    discogs_master_id = Column(String, nullable=True)


class CalendarWeekly(Base):
    """Weekly calendar: 7 days, one disc per day."""
    __tablename__ = "calendario_semanal"
    __table_args__ = (Index("uq_calendario_usuario_fecha", "user_spotify_id", "fecha", unique=True),)

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_spotify_id = Column(String, nullable=True, index=True)  # User who owns this calendar
    semana_id = Column(String, nullable=False, index=True)
    fecha = Column(String, nullable=False)  # "YYYY-MM-DD"
    disco_id = Column(Integer, nullable=True)
    randomize_count = Column(Integer, default=0)
    seleccion_manual = Column(Integer, default=0)
    escuchado = Column(Integer, default=0)
    top5_json = Column(String, nullable=True)  # JSON array of album IDs


class HistorialEscucha(Base):
    """Listening history."""
    __tablename__ = "historial_escucha"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_spotify_id = Column(String, nullable=True, index=True)  # User who listened
    semana_id = Column(String, nullable=True)
    fecha = Column(String, nullable=True)
    disco_id = Column(Integer, nullable=True)
    escuchado = Column(Integer, default=0)
    terminado_en = Column(DateTime, nullable=True)


class Informe(Base):
    """Report for an album — LLM-generated, reusable."""
    __tablename__ = "informes"

    id = Column(Integer, primary_key=True, autoincrement=True)
    disco_id = Column(Integer, nullable=False, index=True)
    texto = Column(String, nullable=False, default="")
    fecha_generacion = Column(DateTime, server_default=func.now())
