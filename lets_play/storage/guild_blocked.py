"""Guild-specific blocked channels and categories storage and business logic."""

from __future__ import annotations

import sqlite3
import time

from lets_play.storage.game_store import _execute, _unit_mutating


class BlockedLimitExceeded(ValueError):
    """Raised when attempting to exceed the 25 items limit per entity type per guild."""


class GuildBlockedStore:
    def __init__(self, unit):
        self.unit = unit

    async def list_blocked(self, guild_id: int, entity_type: str | None = None) -> tuple[int, ...]:
        self.unit._check()
        if type(guild_id) is not int or guild_id <= 0:
            raise ValueError("A positive guild ID is required.")
        if entity_type and entity_type not in ("channel", "category"):
            raise ValueError("Entity type must be 'channel' or 'category'.")

        try:
            if entity_type:
                async with self.unit._conn.execute(
                    "SELECT entity_id FROM nr_guild_blocked_entities WHERE guild_id=? AND entity_type=? ORDER BY created_at_utc",
                    (guild_id, entity_type),
                ) as cursor:
                    rows = await cursor.fetchall()
            else:
                async with self.unit._conn.execute(
                    "SELECT entity_id FROM nr_guild_blocked_entities WHERE guild_id=? ORDER BY created_at_utc",
                    (guild_id,),
                ) as cursor:
                    rows = await cursor.fetchall()
            return tuple(row[0] for row in rows)
        except sqlite3.OperationalError:
            return ()

    async def is_blocked(self, guild_id: int, entity_id: int, parent_category_id: int | None = None) -> bool:
        self.unit._check()
        if type(guild_id) is not int or guild_id <= 0:
            raise ValueError("A positive guild ID is required.")
        if type(entity_id) is not int or entity_id <= 0:
            raise ValueError("A positive entity ID is required.")

        try:
            # Check direct entity blockage (channel or category)
            async with self.unit._conn.execute(
                """SELECT 1 FROM nr_guild_blocked_entities 
                   WHERE guild_id=? AND ((entity_type='channel' AND entity_id=?) OR (entity_type='category' AND entity_id=?))""",
                (guild_id, entity_id, entity_id),
            ) as cursor:
                if await cursor.fetchone() is not None:
                    return True

            # If parent category ID is provided, check if the parent category is blocked
            if parent_category_id is not None:
                if type(parent_category_id) is not int or parent_category_id <= 0:
                    raise ValueError("A positive parent category ID is required.")
                async with self.unit._conn.execute(
                    "SELECT 1 FROM nr_guild_blocked_entities WHERE guild_id=? AND entity_type='category' AND entity_id=?",
                    (guild_id, parent_category_id),
                ) as cursor:
                    if await cursor.fetchone() is not None:
                        return True
            return False
        except sqlite3.OperationalError:
            return False

    @_unit_mutating
    async def add(self, guild_id: int, entity_type: str, entity_id: int) -> tuple[int, ...]:
        if type(guild_id) is not int or guild_id <= 0:
            raise ValueError("A positive guild ID is required.")
        if entity_type not in ("channel", "category"):
            raise ValueError("Entity type must be 'channel' or 'category'.")
        if type(entity_id) is not int or entity_id <= 0:
            raise ValueError("A positive entity ID is required.")

        # Enforce strict limit of 25 items per entity type per guild
        async with self.unit._conn.execute(
            "SELECT COUNT(*) FROM nr_guild_blocked_entities WHERE guild_id=? AND entity_type=?",
            (guild_id, entity_type),
        ) as cursor:
            row = await cursor.fetchone()
            count = row[0] if row else 0

        if count >= 25:
            raise BlockedLimitExceeded(
                f"Maximum limit of 25 blocked {entity_type}s reached for guild {guild_id}."
            )

        now = int(time.time())
        await _execute(
            self.unit._conn,
            """INSERT INTO nr_guild_blocked_entities(guild_id, entity_type, entity_id, created_at_utc)
               VALUES (?, ?, ?, ?)
               ON CONFLICT(guild_id, entity_type, entity_id) DO NOTHING""",
            (guild_id, entity_type, entity_id, now),
        )
        return await self.list_blocked(guild_id, entity_type)

    @_unit_mutating
    async def remove(self, guild_id: int, entity_type: str, entity_id: int) -> tuple[int, ...]:
        if type(guild_id) is not int or guild_id <= 0:
            raise ValueError("A positive guild ID is required.")
        if entity_type not in ("channel", "category"):
            raise ValueError("Entity type must be 'channel' or 'category'.")
        if type(entity_id) is not int or entity_id <= 0:
            raise ValueError("A positive entity ID is required.")

        await _execute(
            self.unit._conn,
            "DELETE FROM nr_guild_blocked_entities WHERE guild_id=? AND entity_type=? AND entity_id=?",
            (guild_id, entity_type, entity_id),
        )
        return await self.list_blocked(guild_id, entity_type)

    @_unit_mutating
    async def clear(self, guild_id: int, entity_type: str | None = None) -> int:
        if type(guild_id) is not int or guild_id <= 0:
            raise ValueError("A positive guild ID is required.")
        if entity_type and entity_type not in ("channel", "category"):
            raise ValueError("Entity type must be 'channel' or 'category'.")

        if entity_type:
            return await _execute(
                self.unit._conn,
                "DELETE FROM nr_guild_blocked_entities WHERE guild_id=? AND entity_type=?",
                (guild_id, entity_type),
            )
        else:
            return await _execute(
                self.unit._conn,
                "DELETE FROM nr_guild_blocked_entities WHERE guild_id=?",
                (guild_id,),
            )
