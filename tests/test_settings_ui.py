from __future__ import annotations

import discord
import pytest

from lets_play.discord_adapter.dont_forget_ui import DontForgetConfigView
from lets_play.discord_adapter.settings_ui import NewRulesSettingsView, SettingsView


class MockSettings:
    forward_emoji = "➡️"
    back_emoji = "⬅️"
    add_emoji = "➕"
    cancel_emoji = "❌"
    bin_emoji = "🗑"


class MockBot:
    settings = MockSettings()


def test_settings_view_layout():
    bot = MockBot()
    view = SettingsView(bot, 123456789)
    assert len(view.children) > 0
    container = view.children[0]
    assert isinstance(container, discord.ui.Container)

    # Check text displays and section
    texts = [item for item in container.children if isinstance(item, discord.ui.TextDisplay)]
    assert any("# Let's Play — Settings" in t.content for t in texts)
    assert any("Manage settings for all games here" in t.content for t in texts)

    sections = [item for item in container.children if isinstance(item, discord.ui.Section)]
    assert len(sections) == 1
    assert sections[0].accessory.label == "Open"
    assert sections[0].accessory.style == discord.ButtonStyle.primary
    assert sections[0].accessory.custom_id == "settings:open:new_rules"


def test_new_rules_settings_view_layout():
    bot = MockBot()
    view = NewRulesSettingsView(bot, 123456789)
    assert len(view.children) > 0
    container = view.children[0]
    assert isinstance(container, discord.ui.Container)

    texts = [item for item in container.children if isinstance(item, discord.ui.TextDisplay)]
    assert any("# New Rules — Settings" in t.content for t in texts)
    assert any("Follow evolving rules while you chat" in t.content for t in texts)
    assert any("Card Customisation" in t.content for t in texts)

    sections = [item for item in container.children if isinstance(item, discord.ui.Section)]
    assert len(sections) == 1
    assert sections[0].accessory.label == "Open"
    assert sections[0].accessory.style == discord.ButtonStyle.primary
    assert sections[0].accessory.custom_id == "settings:open:dont_forget"

    # Verify back button in action row at bottom
    action_rows = [item for item in container.children if isinstance(item, discord.ui.ActionRow)]
    buttons = [btn for row in action_rows for btn in row.children]
    back_btn = next((b for b in buttons if getattr(b, "label", None) == "Back"), None)
    assert back_btn is not None
    assert back_btn.style == discord.ButtonStyle.secondary
    assert back_btn.custom_id == "settings:back"


def test_dont_forget_config_view_has_back_button():
    bot = MockBot()
    view = DontForgetConfigView(bot, 123456789, ())
    container = view.children[0]
    action_rows = [item for item in container.children if isinstance(item, discord.ui.ActionRow)]
    buttons = [btn for row in action_rows for btn in row.children]
    back_btn = next((b for b in buttons if getattr(b, "label", None) == "Back"), None)
    assert back_btn is not None
    assert back_btn.style == discord.ButtonStyle.secondary
    assert back_btn.custom_id == "dont_forget:back"
