from __future__ import annotations

import asyncio
import logging
from datetime import date

import discord

from bot.models.question import DailyQuestion, Question
from bot.repositories.trivia_repository import TriviaRepository
from bot.services.question_provider import QuestionProvider
from bot.views.answer_view import AnswerView

logger = logging.getLogger(__name__)


class DailyTriviaService:
    def __init__(
        self,
        bot: discord.Client,
        repository: TriviaRepository,
        provider: QuestionProvider,
    ):
        self.bot = bot
        self.repository = repository
        self.provider = provider
        self._post_lock = asyncio.Lock()
        self._reveal_lock = asyncio.Lock()

    async def get_or_create_daily(self, day: date, channel_id: int) -> DailyQuestion:
        existing = self.repository.get_daily_question(day)
        if existing:
            if existing.status == "pending" and not existing.question.choices:
                question = await self._get_unused_question()
                self.repository.update_pending_question(day, question)
                existing = self.repository.get_daily_question(day)
                if existing is None:
                    raise RuntimeError("Pending daily question disappeared from the database")
            return existing
        question = await self._get_unused_question()
        return self.repository.create_daily_question(day, question, channel_id)

    async def _get_unused_question(self) -> Question:
        question = self.repository.get_unused_question()
        if question is None:
            fetched = await asyncio.to_thread(self.provider.fetch_questions, 20)
            self.repository.cache_questions(fetched)
            question = self.repository.get_unused_question()
        if question is None:
            raise RuntimeError("Question provider returned no new, unused multiple-choice questions")
        return question

    async def post_question(self, day: date, channel_id: int | None = None) -> DailyQuestion:
        async with self._post_lock:
            return await self._post_question(day, channel_id)

    async def _post_question(self, day: date, channel_id: int | None = None) -> DailyQuestion:
        daily = self.repository.get_daily_question(day)
        if daily is not None and daily.status != "pending":
            return daily

        configured_channel = channel_id or self.configured_channel_id()
        if daily is None:
            if configured_channel is None:
                raise ValueError("No trivia channel is configured; use /admin channel")
            daily = await self.get_or_create_daily(day, configured_channel)
        elif not daily.question.choices:
            daily = await self.get_or_create_daily(day, int(daily.channel_id))

        if configured_channel is not None and str(configured_channel) != daily.channel_id:
            self.repository.update_pending_channel(day, configured_channel)
            daily = self.repository.get_daily_question(day)
            if daily is None:
                raise RuntimeError("Pending daily question disappeared from the database")

        if daily.status != "pending":
            return daily

        channel = self.bot.get_channel(int(daily.channel_id))
        if channel is None:
            channel = await self.bot.fetch_channel(int(daily.channel_id))
        embed = discord.Embed(
            title=f"Daily Trivia #{day.isoformat()}",
            description=daily.question.question_text,
            color=discord.Color.blurple(),
        )
        embed.add_field(name="Category", value=daily.question.category, inline=True)
        embed.add_field(name="Difficulty", value=daily.question.difficulty.title(), inline=True)
        message = await channel.send(embed=embed, view=AnswerView(self, day, daily.question))
        self.repository.mark_posted(day, daily.channel_id, message.id)
        logger.info(
            "Daily question posted",
            extra={"event": "question_posted", "question_date": day.isoformat(), "channel_id": daily.channel_id},
        )
        updated = self.repository.get_daily_question(day)
        if updated is None:
            raise RuntimeError("Posted question disappeared from the database")
        return updated

    def configured_channel_id(self) -> int | None:
        stored = self.repository.get_setting("trivia_channel_id")
        if stored:
            return int(stored)
        return self.bot.config.channel_id

    def get_question(self, day: date) -> DailyQuestion | None:
        return self.repository.get_daily_question(day)

    def submit_answer(
        self, day: date, discord_id: int, username: str, answer: str
    ) -> None:
        self.repository.set_submission(day, discord_id, username, answer)
        logger.info(
            "Answer submitted",
            extra={"event": "answer_submitted", "question_date": day.isoformat(), "discord_id": str(discord_id)},
        )

    async def reveal_question(self, day: date) -> DailyQuestion | None:
        async with self._reveal_lock:
            return await self._reveal_question(day)

    async def _reveal_question(self, day: date) -> DailyQuestion | None:
        daily = self.repository.begin_reveal(day)
        if daily is None:
            return None
        channel = self.bot.get_channel(int(daily.channel_id))
        if channel is None:
            channel = await self.bot.fetch_channel(int(daily.channel_id))
        correct_count = self.repository.correct_submission_count(day)
        embed = discord.Embed(
            title=f"Daily Trivia Reveal #{day.isoformat()}",
            description=f"**Answer:** {daily.question.correct_answer}\n"
            f"**Correct players:** {correct_count}",
            color=discord.Color.green(),
        )
        message = await channel.send(embed=embed)
        self.repository.mark_revealed(day, message.id)
        logger.info(
            "Answer revealed",
            extra={
                "event": "answer_revealed",
                "question_date": day.isoformat(),
                "correct_players": correct_count,
            },
        )
        return self.repository.get_daily_question(day)

    async def post_leaderboard(self, day: date) -> discord.Message:
        channel_id = self.configured_channel_id()
        if channel_id is None:
            raise ValueError("No trivia channel is configured; use /admin channel")
        channel = self.bot.get_channel(int(channel_id))
        if channel is None:
            channel = await self.bot.fetch_channel(int(channel_id))

        entries = self.repository.leaderboard(limit=10)
        if entries:
            lines = [
                f"**{entry.rank}.** {discord.utils.escape_markdown(entry.username)} — "
                f"{entry.lifetime_points} pts ({entry.lifetime_correct} correct)"
                for entry in entries
            ]
            description = "\n".join(lines)
        else:
            description = "No scores yet. Be the first to answer a question!"

        embed = discord.Embed(
            title=f"Daily Trivia Leaderboard #{day.isoformat()}",
            description=description,
            color=discord.Color.gold(),
        )
        message = await channel.send(
            embed=embed,
            allowed_mentions=discord.AllowedMentions.none(),
        )
        self.repository.save_leaderboard_snapshot(day, entries, message.id)
        logger.info(
            "Leaderboard posted",
            extra={
                "event": "leaderboard_updated",
                "entries": len(entries),
                "snapshot_date": day.isoformat(),
                "channel_id": str(channel_id),
                "message_id": str(message.id),
            },
        )
        return message
