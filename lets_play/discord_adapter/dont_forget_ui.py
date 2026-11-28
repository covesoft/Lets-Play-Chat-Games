from __future__ import annotations

import discord
from beacon import DestructiveConfirmationView

from lets_play.new_rules.phrase_bank import PhraseBankError
from lets_play.presentation import default_presentation
from lets_play.storage.guild_phrases import GuildPhraseBank


class AddPhraseModal(discord.ui.Modal):
    def __init__(self, bot, guild_id: int, view_instance, copy=None):
        self.copy = copy or getattr(bot, "presentation", None) or default_presentation()
        super().__init__(title=self.copy.text("dont_forget.modal_title"))
        self.bot = bot
        self.guild_id = guild_id
        self.view_instance = view_instance

        self.phrase_input = discord.ui.TextInput(
            label=self.copy.text("dont_forget.input_label"),
            placeholder=self.copy.text("dont_forget.input_placeholder"),
            max_length=80,
            required=True,
        )
        self.add_item(self.phrase_input)

    async def on_submit(self, interaction: discord.Interaction):
        text = self.phrase_input.value.strip()
        try:
            async with self.bot.game_runtime.store.transaction() as unit:
                bank = await GuildPhraseBank(unit).add(self.guild_id, text)
            await self.view_instance.refresh_phrases(interaction, bank)
        except PhraseBankError as e:
            msg = self.copy.text("dont_forget.error_add", e=e)
            if not interaction.response.is_done():
                await interaction.response.send_message(msg, ephemeral=True)
            else:
                await interaction.followup.send(msg, ephemeral=True)
        except Exception as e:
            msg = self.copy.text("dont_forget.error_generic", e=e)
            if not interaction.response.is_done():
                await interaction.response.send_message(msg, ephemeral=True)
            else:
                await interaction.followup.send(msg, ephemeral=True)


class GoToPageModal(discord.ui.Modal):
    def __init__(
        self, parent_view: DontForgetConfigView, total_pages: int, initial_value: str | None = None
    ):
        copy = parent_view.copy
        super().__init__(title=copy.text("dont_forget.goto_modal_title"))
        self.parent_view = parent_view
        self.total_pages = total_pages

        self.page_input = discord.ui.TextInput(
            label=copy.text("dont_forget.goto_input_label", total_pages=total_pages),
            default=initial_value or str(self.parent_view.page),
            min_length=1,
            max_length=len(str(total_pages)),
            required=True,
        )
        self.add_item(self.page_input)

    async def on_submit(self, interaction: discord.Interaction):
        try:
            page_num = int(self.page_input.value)
            if 1 <= page_num <= self.total_pages:
                self.parent_view.page = page_num
                self.parent_view.build_layout()
                if not interaction.response.is_done():
                    await interaction.response.edit_message(view=self.parent_view)
                else:
                    await interaction.edit_original_response(view=self.parent_view)
            else:
                msg = self.parent_view.copy.text(
                    "dont_forget.error_page_range", total_pages=self.total_pages
                )
                if not interaction.response.is_done():
                    await interaction.response.send_message(msg, ephemeral=True)
                else:
                    await interaction.followup.send(msg, ephemeral=True)
        except ValueError:
            msg = self.parent_view.copy.text("dont_forget.error_invalid_number")
            if not interaction.response.is_done():
                await interaction.response.send_message(msg, ephemeral=True)
            else:
                await interaction.followup.send(msg, ephemeral=True)


class DontForgetConfigView(discord.ui.LayoutView):
    def __init__(self, bot, guild_id: int, phrases, presentation=None, parent_view=None):
        super().__init__(timeout=300)
        self.bot = bot
        self.guild_id = guild_id
        self.phrases = phrases or ()
        self.page = 1
        self.per_page = 6
        self.parent_view = parent_view
        self.copy = presentation or getattr(bot, "presentation", None) or default_presentation()
        settings = getattr(bot, "settings", None) if bot else None
        add_emoji_str = getattr(settings, "add_emoji", None) if settings else None
        cancel_emoji_str = getattr(settings, "cancel_emoji", None) if settings else None
        bin_emoji_str = getattr(settings, "bin_emoji", None) if settings else None
        info_emoji_str = getattr(settings, "info_emoji", None) if settings else None
        back_emoji_str = getattr(settings, "back_emoji", None) if settings else None
        self.add_emoji = self._parse_emoji(add_emoji_str)
        self.cancel_emoji = self._parse_emoji(cancel_emoji_str)
        self.bin_emoji = self._parse_emoji(bin_emoji_str)
        self.info_emoji = self._parse_emoji(info_emoji_str)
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
        if self.phrases:
            phrases_count_btn = discord.ui.Button(
                label=self.copy.text("dont_forget.slots_count", count=len(self.phrases)),
                style=discord.ButtonStyle.secondary,
                disabled=True,
            )
            container.add_item(
                discord.ui.Section(
                    discord.ui.TextDisplay(self.copy.text("dont_forget.title")),
                    accessory=phrases_count_btn,
                )
            )
        else:
            container.add_item(discord.ui.TextDisplay(self.copy.text("dont_forget.title")))
        container.add_item(discord.ui.TextDisplay(self.copy.text("dont_forget.description")))
        container.add_item(discord.ui.Separator())

        if self.phrases:
            total_pages = (len(self.phrases) + self.per_page - 1) // self.per_page or 1
            if self.page > total_pages:
                self.page = total_pages
            if self.page < 1:
                self.page = 1

            start = (self.page - 1) * self.per_page
            end = start + self.per_page
            current_phrases = self.phrases[start:end]

            for idx, p in enumerate(current_phrases):
                remove_btn = discord.ui.Button(
                    emoji=self.bin_emoji,
                    style=discord.ButtonStyle.secondary,
                    custom_id=f"dont_forget:remove:{p.phrase_id}",
                )
                remove_btn.callback = self.make_remove_callback(p.phrase_id)
                section = discord.ui.Section(
                    f"`{p.phrase_id}.` {p.text}",
                    accessory=remove_btn,
                )
                container.add_item(section)
                if self.page == 1 and idx == 4 and len(self.phrases) > 5:
                    container.add_item(
                        discord.ui.TextDisplay(
                            f"""-# {self.info_emoji} {self.copy.text("dont_forget.limit_notice")}"""
                        )
                    )

            # Pagination controls (only if total_pages > 1)
            if total_pages > 1:
                container.add_item(discord.ui.Separator())
                nav_row = discord.ui.ActionRow()
                left_btn = discord.ui.Button(
                    emoji="◀️",
                    style=discord.ButtonStyle.primary,
                    disabled=(self.page == 1),
                )
                left_btn.callback = self.prev_page
                go_btn = discord.ui.Button(
                    label=self.copy.text(
                        "dont_forget.page_button", page=self.page, total_pages=total_pages
                    ),
                    style=discord.ButtonStyle.secondary,
                    disabled=(total_pages <= 1),
                )
                go_btn.callback = self.goto_callback
                right_btn = discord.ui.Button(
                    emoji="▶️",
                    style=discord.ButtonStyle.primary,
                    disabled=(self.page == total_pages),
                )
                right_btn.callback = self.next_page
                nav_row.add_item(left_btn)
                nav_row.add_item(go_btn)
                nav_row.add_item(right_btn)
                container.add_item(nav_row)

            # Buttons
            container.add_item(discord.ui.Separator())
            add_btn = discord.ui.Button(
                label=self.copy.text("buttons.dont_forget_add"),
                emoji=self.add_emoji,
                style=discord.ButtonStyle.primary,
                custom_id="dont_forget:add",
                disabled=len(self.phrases) >= 15,
            )
            add_btn.callback = self.add_callback
            reset_btn = discord.ui.Button(
                label=self.copy.text("buttons.dont_forget_reset"),
                emoji=self.bin_emoji,
                style=discord.ButtonStyle.danger,
                custom_id="dont_forget:reset",
            )
            reset_btn.callback = self.reset_callback

            row = discord.ui.ActionRow()
            row.add_item(add_btn)
            row.add_item(reset_btn)
            container.add_item(row)
            container.add_item(discord.ui.Separator())
            back_btn = discord.ui.Button(
                label="Back",
                emoji=self.back_emoji,
                style=discord.ButtonStyle.secondary,
                custom_id="dont_forget:back",
            )
            back_btn.callback = self.back_callback
            back_row = discord.ui.ActionRow()
            back_row.add_item(back_btn)
            container.add_item(back_row)
        else:
            add_btn = discord.ui.Button(
                label=self.copy.text("buttons.dont_forget_add"),
                emoji=self.add_emoji,
                style=discord.ButtonStyle.primary,
                custom_id="dont_forget:add",
            )
            add_btn.callback = self.add_callback
            container.add_item(
                discord.ui.Section(
                    discord.ui.TextDisplay(self.copy.text("dont_forget.empty_description")),
                    accessory=add_btn,
                )
            )
            container.add_item(discord.ui.Separator())
            back_btn = discord.ui.Button(
                label="Back",
                emoji=self.back_emoji,
                style=discord.ButtonStyle.secondary,
                custom_id="dont_forget:back",
            )
            back_btn.callback = self.back_callback
            back_row = discord.ui.ActionRow()
            back_row.add_item(back_btn)
            container.add_item(back_row)

        self.add_item(container)

    async def prev_page(self, interaction: discord.Interaction):
        if self.page > 1:
            self.page -= 1
            self.build_layout()
            try:
                if not interaction.response.is_done():
                    await interaction.response.edit_message(view=self)
                else:
                    await interaction.edit_original_response(view=self)
            except Exception:
                pass

    async def next_page(self, interaction: discord.Interaction):
        total_pages = (len(self.phrases) + self.per_page - 1) // self.per_page or 1
        if self.page < total_pages:
            self.page += 1
            self.build_layout()
            try:
                if not interaction.response.is_done():
                    await interaction.response.edit_message(view=self)
                else:
                    await interaction.edit_original_response(view=self)
            except Exception:
                pass

    async def goto_callback(self, interaction: discord.Interaction):
        total_pages = (len(self.phrases) + self.per_page - 1) // self.per_page or 1
        modal = GoToPageModal(self, total_pages)
        await interaction.response.send_modal(modal)

    def make_remove_callback(self, phrase_id: str):
        async def remove_callback(interaction: discord.Interaction):
            try:
                async with self.bot.game_runtime.store.transaction() as unit:
                    bank = await GuildPhraseBank(unit).remove(self.guild_id, phrase_id)
                await self.refresh_phrases(interaction, bank)
            except Exception as e:
                msg = self.copy.text("dont_forget.error_generic", e=e)
                if not interaction.response.is_done():
                    await interaction.response.send_message(msg, ephemeral=True)
                else:
                    await interaction.followup.send(msg, ephemeral=True)

        return remove_callback

    async def add_callback(self, interaction: discord.Interaction):
        modal = AddPhraseModal(self.bot, self.guild_id, self, copy=self.copy)
        await interaction.response.send_modal(modal)

    async def reset_callback(self, interaction: discord.Interaction):
        async def confirm_reset(i: discord.Interaction):
            try:
                async with self.bot.game_runtime.store.transaction() as unit:
                    bank = await GuildPhraseBank(unit).reset(self.guild_id)
                self.phrases = bank or ()
                total_pages = (len(self.phrases) + self.per_page - 1) // self.per_page or 1
                if self.page > total_pages:
                    self.page = total_pages
                if self.page < 1:
                    self.page = 1
                self.build_layout()
            except Exception as e:
                try:
                    msg = self.copy.text("dont_forget.error_generic", e=e)
                    if not i.response.is_done():
                        await i.response.send_message(msg, ephemeral=True)
                    else:
                        await i.followup.send(msg, ephemeral=True)
                except Exception:
                    pass

        view = DestructiveConfirmationView(
            user=interaction.user,
            title_text=self.copy.text("dont_forget.reset_title"),
            body_text=self.copy.text("dont_forget.reset_body"),
            on_confirmation_callback=confirm_reset,
            parent_view=self,
            parent_view_rebuild_function=self.build_layout,
        )
        await interaction.response.edit_message(view=view)

    async def back_callback(self, interaction: discord.Interaction):
        view = self.parent_view
        if view is None:
            from lets_play.discord_adapter.settings_ui import NewRulesSettingsView

            view = NewRulesSettingsView(self.bot, self.guild_id, presentation=self.copy)
        view.build_layout()
        try:
            if not interaction.response.is_done():
                await interaction.response.edit_message(view=view)
            else:
                await interaction.edit_original_response(view=view)
        except Exception:
            pass

    async def refresh_phrases(self, interaction: discord.Interaction, new_phrases):
        self.phrases = new_phrases or ()
        total_pages = (len(self.phrases) + self.per_page - 1) // self.per_page or 1
        if self.page > total_pages:
            self.page = total_pages
        if self.page < 1:
            self.page = 1
        self.build_layout()
        try:
            if not interaction.response.is_done():
                await interaction.response.edit_message(view=self)
            else:
                await interaction.edit_original_response(view=self)
        except Exception:
            pass
