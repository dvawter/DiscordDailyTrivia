from __future__ import annotations

import logging

import discord
from discord.ext import commands

from bot.cogs.admin import AdminCog
from bot.cogs.trivia import TriviaCog
from bot.config.settings import Config
from bot.logging_config import configure_logging
from bot.repositories.database import Database
from bot.repositories.trivia_repository import TriviaRepository
from bot.services.opentdb_provider import OpenTDBProvider
from bot.services.trivia_service import DailyTriviaService
from bot.tasks.scheduler import SchedulerCog
from bot.views.answer_view import AnswerView

logger = logging.getLogger(__name__)


class TriviaBot(commands.Bot):
    def __init__(self, config: Config, repository: TriviaRepository, provider: OpenTDBProvider):
        intents = discord.Intents.none()
        intents.guilds = True
        super().__init__(command_prefix="!", intents=intents)
        self.config = config
        self.repository = repository
        self.provider = provider
        self.trivia_service = DailyTriviaService(self, repository, provider)

    async def setup_hook(self) -> None:
        await self.add_cog(TriviaCog(self, self.trivia_service, self.repository))
        await self.add_cog(AdminCog(self, self.trivia_service))
        await self.add_cog(SchedulerCog(self, self.trivia_service))
        for daily in self.repository.active_daily_questions():
            if daily.message_id:
                self.add_view(
                    AnswerView(self.trivia_service, daily.question_date, daily.question),
                    message_id=int(daily.message_id),
                )

        if self.config.guild_id:
            guild = discord.Object(id=self.config.guild_id)
            self.tree.copy_global_to(guild=guild)
            await self.tree.sync(guild=guild)
        else:
            await self.tree.sync()

    async def on_ready(self) -> None:
        logger.info(
            "Daily Trivia bot ready",
            extra={"event": "bot_ready", "bot_user": str(self.user)},
        )


def main() -> None:
    configure_logging()
    config = Config.load()
    database = Database(config.database_path)
    database.initialize()
    repository = TriviaRepository(database)
    bot = TriviaBot(config, repository, OpenTDBProvider())
    bot.run(config.discord_token, log_handler=None)


if __name__ == "__main__":
    main()
