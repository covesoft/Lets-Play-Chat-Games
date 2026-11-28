from __future__ import annotations

import discord

from lets_play.presentation import default_presentation
from lets_play.storage.guild_phrases import GuildPhraseBank


class SettingsView(discord.ui.LayoutView):
    def __init__(self, bot, guild_id: int, presentation=None):
        super().__init__(timeout=300)
        self.bot = bot
        self.guild_id = guild_id
        self.copy = presentation or getattr(bot, "presentation", None) or default_presentation()
        settings = getattr(bot, "settings", None) if bot else None
        forward_emoji_str = getattr(settings, "forward_emoji", None) if settings else None
        self.forward_emoji = self._parse_emoji(forward_emoji_str)
        self.build_layout()

    def _parse_emoji(self, val):
        if not val:
            return None
        if isinstance(val, (discord.PartialEmoji, discord.Emoji)):
            return val
        if isinstance(val, str):
            try:
                return discord.PartialEmoji.from_str(val)
            except Exception:
                return val
        return val

    def build_layout(self):
        self.clear_items()
        container = discord.ui.Container()
        container.add_item(discord.ui.TextDisplay("# Let's Play — Settings"))
        container.add_item(
            discord.ui.TextDisplay(
                "Manage settings for all games here. Open the menu for a specific game to customise it."
            )
        )
        container.add_item(discord.ui.Separator())

        open_btn = discord.ui.Button(
            label="Open",
            emoji=self.forward_emoji,
            style=discord.ButtonStyle.primary,
            custom_id="settings:open:new_rules",
        )
        open_btn.callback = self.open_new_rules_callback
        container.add_item(
            discord.ui.Section(
                "### * New Rules - Follow evolving rules while you chat.",
                accessory=open_btn,
            )
        )
        container.add_item(discord.ui.Separator())
        self.add_item(container)

    async def open_new_rules_callback(self, interaction: discord.Interaction):
        view = NewRulesSettingsView(
            self.bot, self.guild_id, presentation=self.copy, parent_view=self
        )
        try:
            if not interaction.response.is_done():
                await interaction.response.edit_message(view=view)
            else:
                await interaction.edit_original_response(view=view)
        except Exception:
            pass


class NewRulesSettingsView(discord.ui.LayoutView):
    def __init__(self, bot, guild_id: int, presentation=None, parent_view=None):
        super().__init__(timeout=300)
        self.bot = bot
        self.guild_id = guild_id
        self.copy = presentation or getattr(bot, "presentation", None) or default_presentation()
        self.parent_view = parent_view
        settings = getattr(bot, "settings", None) if bot else None
        forward_emoji_str = getattr(settings, "forward_emoji", None) if settings else None
        back_emoji_str = getattr(settings, "back_emoji", None) if settings else None
        self.forward_emoji = self._parse_emoji(forward_emoji_str)
        self.back_emoji = self._parse_emoji(back_emoji_str)
        self.build_layout()

    def _parse_emoji(self, val):
        if not val:
            return None
        if isinstance(val, (discord.PartialEmoji, discord.Emoji)):
            return val
        if isinstance(val, str):
            try:
                return discord.PartialEmoji.from_str(val)
            except Exception:
                return val
        return val

    def build_layout(self):
        self.clear_items()
        container = discord.ui.Container()
        container.add_item(discord.ui.TextDisplay("# New Rules — Settings"))
        container.add_item(
            discord.ui.TextDisplay(
                "Follow evolving rules while you chat. `/start-game new-rules`; minimum 3 players. During a game, everyone posting in the game channel automatically participates. Start a message with `-#`  to whisper."
            )
        )
        container.add_item(discord.ui.Separator())
        container.add_item(discord.ui.TextDisplay("## Card Customisation"))

        dont_forget_btn = discord.ui.Button(
            label="Open",
            emoji=self.forward_emoji,
            style=discord.ButtonStyle.primary,
            custom_id="settings:open:dont_forget",
        )
        dont_forget_btn.callback = self.open_dont_forget_callback
        container.add_item(
            discord.ui.Section(
                "### * Don't Forget - Custom Phrases",
                accessory=dont_forget_btn,
            )
        )

        container.add_item(discord.ui.Separator())
        back_btn = discord.ui.Button(
            label="Back",
            emoji=self.back_emoji,
            style=discord.ButtonStyle.secondary,
            custom_id="settings:back",
        )
        back_btn.callback = self.back_callback
        back_row = discord.ui.ActionRow()
        back_row.add_item(back_btn)
        container.add_item(back_row)

        self.add_item(container)

    async def open_dont_forget_callback(self, interaction: discord.Interaction):
        try:
            async with self.bot.game_runtime.store.transaction() as unit:
                phrases = await GuildPhraseBank(unit).seed(self.guild_id)
        except Exception:
            phrases = ()
        from lets_play.discord_adapter.dont_forget_ui import DontForgetConfigView

        view = DontForgetConfigView(
            self.bot, self.guild_id, phrases, presentation=self.copy, parent_view=self
        )
        try:
            if not interaction.response.is_done():
                await interaction.response.edit_message(view=view)
            else:
                await interaction.edit_original_response(view=view)
        except Exception:
            pass

    async def back_callback(self, interaction: discord.Interaction):
        view = self.parent_view or SettingsView(self.bot, self.guild_id, presentation=self.copy)
        view.build_layout()
        try:
            if not interaction.response.is_done():
                await interaction.response.edit_message(view=view)
            else:
                await interaction.edit_original_response(view=view)
        except Exception:
            pass
