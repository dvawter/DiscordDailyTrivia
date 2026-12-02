from datetime import datetime
from zoneinfo import ZoneInfo

import discord
from discord import app_commands
from discord.ext import commands

from bot.repositories.trivia_repository import TriviaRepository
from bot.services.trivia_service import DailyTriviaService


class TriviaCog(commands.Cog):
    def __init__(self, bot: commands.Bot, service: DailyTriviaService, repository: TriviaRepository):
        self.bot = bot
        self.service = service
        self.repository = repository

    def today(self):
        return datetime.now(ZoneInfo(self.bot.config.timezone)).date()

    @app_commands.command(name="leaderboard", description="Show the top trivia players")
    async def leaderboard(self, interaction: discord.Interaction) -> None:
        entries = self.repository.leaderboard()
        if not entries:
            await interaction.response.send_message("No scores yet. Answer today's question to get started.")
            return
        lines = [
            f"**{entry.rank}.** {discord.utils.escape_markdown(entry.username)} — "
            f"{entry.lifetime_points} pts ({entry.lifetime_correct} correct)"
            for entry in entries
        ]
        await interaction.response.send_message(
            embed=discord.Embed(title="Daily Trivia Leaderboard", description="\n".join(lines), color=discord.Color.gold())
        )

    @app_commands.command(name="stats", description="Show your Daily Trivia stats")
    async def stats(self, interaction: discord.Interaction) -> None:
        stats = self.repository.user_stats(interaction.user.id)
        if stats is None:
            await interaction.response.send_message("You don't have any trivia stats yet.", ephemeral=True)
            return
        await interaction.response.send_message(
            f"**{discord.utils.escape_markdown(stats.username)}**\n"
            f"Points: **{stats.lifetime_points}** · Correct: **{stats.lifetime_correct}**\n"
            f"Current streak: **{stats.current_streak}** · Longest streak: **{stats.longest_streak}**",
            ephemeral=True,
        )

    @app_commands.command(name="streak", description="Show your current and longest streak")
    async def streak(self, interaction: discord.Interaction) -> None:
        stats = self.repository.user_stats(interaction.user.id)
        if stats is None:
            await interaction.response.send_message("You don't have a trivia streak yet.", ephemeral=True)
            return
        await interaction.response.send_message(
            f"Current streak: **{stats.current_streak}** · Longest streak: **{stats.longest_streak}**",
            ephemeral=True,
        )

    @app_commands.command(name="question", description="Show today's question status")
    async def question(self, interaction: discord.Interaction) -> None:
        daily = self.service.get_question(self.today())
        if daily is None:
            await interaction.response.send_message("Today's trivia question has not been posted yet.")
            return
        if daily.status == "pending":
            await interaction.response.send_message("Today's question is scheduled but has not been posted yet.")
            return
        content = (
            f"**Daily Trivia #{daily.question_date.isoformat()}** — {daily.status.title()}\n"
            f"{daily.question.question_text}\n"
            f"Category: {daily.question.category} · Difficulty: {daily.question.difficulty.title()}"
        )
        await interaction.response.send_message(content)

    @app_commands.command(name="help", description="List Daily Trivia commands")
    async def help(self, interaction: discord.Interaction) -> None:
        await interaction.response.send_message(
            "**Daily Trivia commands**\n"
            "`/question` — today's question and status\n"
            "`/leaderboard` — top players\n"
            "`/stats` — your score and stats\n"
            "`/streak` — your current and longest streak\n"
            "`/help` — this message\n"
            "Administrators: `/admin channel`, `/admin post-now`, `/admin reveal-now`, `/admin reload`.\n"
            "Use the **Answer Question** button on the daily post to submit privately."
        )
