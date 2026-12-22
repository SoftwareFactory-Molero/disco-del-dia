"""Migraciones idempotentes de esquema (SQLite). Se ejecutan al arrancar."""
import logging
import re

from sqlalchemy import text

log = logging.getLogger("migrations")

# tabla -> (columna con UNIQUE global a quitar, índice único por usuario a crear)
PER_USER = {
    "discos": ("spotify_album_id", "uq_discos_usuario_album"),
    "calendario_semanal": ("fecha", "uq_calendario_usuario_fecha"),
}


async def _has_global_unique(conn, table: str, col: str) -> bool:
    for _, name, unique, *_ in (await conn.execute(text(f"PRAGMA index_list({table})"))).fetchall():
        if unique:
            cols = [r[2] for r in (await conn.execute(text(f"PRAGMA index_info({name})"))).fetchall()]
            if cols == [col]:
                return True
    return False


async def migrate(engine) -> None:
    async with engine.begin() as conn:
        for table, (col, index) in PER_USER.items():
            exists = (await conn.execute(text("SELECT 1 FROM sqlite_master WHERE type='table' AND name=:t"), {"t": table})).first()
            if not exists:
                continue
            if await _has_global_unique(conn, table, col):
                log.warning("Migrando %s: UNIQUE(%s) global -> por usuario", table, col)
                ddl = (await conn.execute(text("SELECT sql FROM sqlite_master WHERE name=:t"), {"t": table})).scalar_one()
                new_ddl = re.sub(rf",\s*UNIQUE\s*\(\s*{col}\s*\)", "", ddl, count=1)
                if new_ddl == ddl:
                    raise RuntimeError(f"No se pudo quitar UNIQUE({col}) de {table}")
                new_ddl = new_ddl.replace(f"CREATE TABLE {table}", f"CREATE TABLE {table}__new", 1)
                new_ddl = new_ddl.replace(f'CREATE TABLE "{table}"', f"CREATE TABLE {table}__new", 1)
                await conn.execute(text(new_ddl))
                await conn.execute(text(f"INSERT INTO {table}__new SELECT * FROM {table}"))
                await conn.execute(text(f"DROP TABLE {table}"))
                await conn.execute(text(f"ALTER TABLE {table}__new RENAME TO {table}"))
            await conn.execute(text(f"CREATE UNIQUE INDEX IF NOT EXISTS {index} ON {table}(user_spotify_id, {col})"))
