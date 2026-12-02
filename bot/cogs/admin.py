import logging
from datetime import datetime
from zoneinfo import ZoneInfo

import discord
import yaml
from discord import app_commands
from discord.ext import commands

from bot.config.settings import Config
from bot.services.trivia_service import DailyTriviaService

logger = logging.getLogger(__name__)


class AdminCog(commands.Cog):
    admin = app_commands.Group(name="admin", description="Daily Trivia administration")

    def __init__(self, bot: commands.Bot, service: DailyTriviaService):
        self.bot = bot
        self.service = service

    @admin.command(name="channel", description="Set the trivia channel")
    @app_commands.checks.has_permissions(administrator=True)
    async def set_channel(self, interaction: discord.Interaction, channel: discord.TextChannel) -> None:
        self.service.repository.set_setting("trivia_channel_id", str(channel.id))
        await interaction.response.send_message(f"Trivia channel set to {channel.mention}.", ephemeral=True)

    @admin.command(name="post-now", description="Post today's question now")
    @app_commands.checks.has_permissions(administrator=True)
    async def post_now(self, interaction: discord.Interaction) -> None:
        await interaction.response.defer(ephemeral=True)
        day = datetime.now(ZoneInfo(self.bot.config.timezone)).date()
        existing = self.service.get_question(day)
        try:
            daily = await self.service.post_question(day)
        except Exception:
            logger.exception("Unable to post daily question", extra={"event": "admin_post_failed"})
            await interaction.followup.send("The question could not be posted. Check the bot logs.", ephemeral=True)
            return
        already_posted = existing is not None and existing.status != "pending"
        message = (
            "Today's question has already been posted."
            if already_posted or daily.status != "posted"
            else "Question posted."
        )
        await interaction.followup.send(message, ephemeral=True)

    @admin.command(name="reveal-now", description="Reveal and score today's question now")
    @app_commands.checks.has_permissions(administrator=True)
    async def reveal_now(self, interaction: discord.Interaction) -> None:
        await interaction.response.defer(ephemeral=True)
        day = datetime.now(ZoneInfo(self.bot.config.timezone)).date()
        try:
            result = await self.service.reveal_question(day)
        except Exception:
            logger.exception("Unable to reveal daily question", extra={"event": "admin_reveal_failed"})
            await interaction.followup.send("The answer could not be revealed. Check the bot logs.", ephemeral=True)
            return
        message = "Today's question was revealed." if result else "There is no posted question to reveal today."
        await interaction.followup.send(message, ephemeral=True)

    @admin.command(name="reload", description="Reload the bot configuration")
    @app_commands.checks.has_permissions(administrator=True)
    async def reload_config(self, interaction: discord.Interaction) -> None:
        try:
            config = Config.load(self.bot.config.config_file)
        except (OSError, ValueError, yaml.YAMLError) as error:
            await interaction.response.send_message(f"Configuration reload failed: {error}", ephemeral=True)
            return
        self.bot.config = config
        if config.guild_id:
            guild = discord.Object(id=config.guild_id)
            self.bot.tree.copy_global_to(guild=guild)
            await self.bot.tree.sync(guild=guild)
        await interaction.response.send_message("Configuration reloaded.", ephemeral=True)
