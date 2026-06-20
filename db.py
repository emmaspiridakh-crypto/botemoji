"""
Lightweight async SQLite wrapper for storing which user installed the bot
into each guild.

Uses aiosqlite so we never block the event loop on disk I/O.
"""

import logging
import os

import aiosqlite

log = logging.getLogger("copyemoji.db")

DB_PATH = os.environ.get("DB_PATH", "data/copyemoji.sqlite3")


class Database:
    def __init__(self, conn: aiosqlite.Connection):
        self._conn = conn

    @classmethod
    async def create(cls) -> "Database":
        os.makedirs(os.path.dirname(DB_PATH) or ".", exist_ok=True)
        conn = await aiosqlite.connect(DB_PATH)
        await conn.execute(
            """
            CREATE TABLE IF NOT EXISTS guild_installers (
                guild_id    INTEGER PRIMARY KEY,
                installer_id INTEGER NOT NULL,
                resolved_via TEXT NOT NULL DEFAULT 'audit_log'
            )
            """
        )
        await conn.commit()
        return cls(conn)

    async def set_installer(self, guild_id: int, installer_id: int, resolved_via: str = "audit_log") -> None:
        await self._conn.execute(
            """
            INSERT INTO guild_installers (guild_id, installer_id, resolved_via)
            VALUES (?, ?, ?)
            ON CONFLICT(guild_id) DO UPDATE SET
                installer_id = excluded.installer_id,
                resolved_via = excluded.resolved_via
            """,
            (guild_id, installer_id, resolved_via),
        )
        await self._conn.commit()
        log.info("Recorded installer for guild=%s -> user=%s (via %s)", guild_id, installer_id, resolved_via)

    async def get_installer(self, guild_id: int) -> int | None:
        async with self._conn.execute(
            "SELECT installer_id FROM guild_installers WHERE guild_id = ?",
            (guild_id,),
        ) as cur:
            row = await cur.fetchone()
            return row[0] if row else None

    async def close(self) -> None:
        await self._conn.close()
