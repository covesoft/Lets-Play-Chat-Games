"""Unit tests for guild-specific blocked channels and categories."""

from datetime import UTC, datetime

import pytest

from lets_play.storage.game_store import TransactionAborted, open_game_store
from lets_play.storage.guild_blocked import BlockedLimitExceeded, GuildBlockedStore
from lets_play.storage.opening_flow import OpeningFlow, OpeningStatus


@pytest.mark.asyncio
async def test_guild_blocked_crud_and_limits(tmp_path):
    db = tmp_path / "game.sqlite3"
    async with open_game_store(db) as store:
        guild_id = 9999

        # Initially empty
        async with store.transaction() as unit:
            blocked_store = GuildBlockedStore(unit)
            assert await blocked_store.list_blocked(guild_id, "channel") == ()
            assert await blocked_store.list_blocked(guild_id, "category") == ()
            assert not await blocked_store.is_blocked(guild_id, 101)

        # Add channel
        async with store.transaction() as unit:
            blocked_store = GuildBlockedStore(unit)
            res = await blocked_store.add(guild_id, "channel", 101)
            assert res == (101,)
            assert await blocked_store.is_blocked(guild_id, 101)

        # Duplicate addition is idempotent
        async with store.transaction() as unit:
            blocked_store = GuildBlockedStore(unit)
            res = await blocked_store.add(guild_id, "channel", 101)
            assert res == (101,)

        # Add category
        async with store.transaction() as unit:
            blocked_store = GuildBlockedStore(unit)
            res = await blocked_store.add(guild_id, "category", 202)
            assert res == (202,)
            assert await blocked_store.is_blocked(guild_id, 202)

        # Parent category inheritance check
        async with store.transaction() as unit:
            blocked_store = GuildBlockedStore(unit)
            # Channel 303 is not blocked directly, but its parent category 202 is blocked
            assert await blocked_store.is_blocked(guild_id, 303, parent_category_id=202)

        # Remove channel
        async with store.transaction() as unit:
            blocked_store = GuildBlockedStore(unit)
            res = await blocked_store.remove(guild_id, "channel", 101)
            assert res == ()
            assert not await blocked_store.is_blocked(guild_id, 101)

        # Test limit of 25 per entity type
        async with store.transaction() as unit:
            blocked_store = GuildBlockedStore(unit)
            for i in range(1, 26):
                await blocked_store.add(guild_id, "channel", 1000 + i)

        # 26th item should raise BlockedLimitExceeded (triggering TransactionAborted on unit exit)
        with pytest.raises((BlockedLimitExceeded, TransactionAborted)):
            async with store.transaction() as unit:
                blocked_store = GuildBlockedStore(unit)
                await blocked_store.add(guild_id, "channel", 2000)

        # Test clear by type and all
        async with store.transaction() as unit:
            blocked_store = GuildBlockedStore(unit)
            await blocked_store.clear(guild_id, "category")
            assert await blocked_store.list_blocked(guild_id, "category") == ()

            await blocked_store.clear(guild_id)
            assert await blocked_store.list_blocked(guild_id, "channel") == ()


@pytest.mark.asyncio
async def test_admission_gate_blocked_check(tmp_path):
    db = tmp_path / "game.sqlite3"
    async with open_game_store(db) as store:
        guild_id = 8888
        channel_id = 5555
        category_id = 4444

        # Block the channel
        async with store.transaction() as unit:
            await GuildBlockedStore(unit).add(guild_id, "channel", channel_id)

        async with store.transaction(write=False) as unit:
            status = await OpeningFlow(unit).admission_gate(
                guild_id, channel_id, now=datetime.now(UTC), source_id="src1"
            )
            assert status is OpeningStatus.CHANNEL_BLOCKED

        # Test parent category blockage in admission gate
        async with store.transaction() as unit:
            # Unblock channel, block category 4444
            await GuildBlockedStore(unit).remove(guild_id, "channel", channel_id)
            await GuildBlockedStore(unit).add(guild_id, "category", category_id)

        async with store.transaction(write=False) as unit:
            status = await OpeningFlow(unit).admission_gate(
                guild_id, 6666, now=datetime.now(UTC), source_id="src2", parent_category_id=category_id
            )
            assert status is OpeningStatus.CHANNEL_BLOCKED
