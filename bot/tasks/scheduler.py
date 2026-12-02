from __future__ import annotations

import logging
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from discord.ext import commands, tasks

logger = logging.getLogger(__name__)


class SchedulerCog(commands.Cog):
    def __init__(self, bot: commands.Bot, service):
        self.bot = bot
        self.service = service
        self.scheduler.start()

    def cog_unload(self) -> None:
        self.scheduler.cancel()

    @tasks.loop(minutes=1)
    async def scheduler(self) -> None:
        config = self.bot.config
        now = datetime.now(ZoneInfo(config.timezone))
        today = now.date()
        for daily in self.service.repository.daily_questions_to_reveal():
            reveal_date = daily.question_date
            if config.reveal_time <= config.posting_time:
                reveal_date += timedelta(days=1)
            due = datetime.combine(reveal_date, config.reveal_time, tzinfo=now.tzinfo)
            if now >= due:
                await self._run(
                    "answer reveal",
                    lambda day=daily.question_date: self.service.reveal_question(day),
                )

        if now.time().replace(tzinfo=None) >= config.posting_time:
            await self._run("daily post", lambda: self.service.post_question(today))

        snapshot_key = f"leaderboard_snapshot:{today.isoformat()}"
        if (
            now.time().replace(tzinfo=None) >= config.leaderboard_update_time
            and self.service.repository.get_setting(snapshot_key) is None
        ):
            try:
                count = self.service.repository.save_leaderboard_snapshot(today)
                logger.info(
                    "Leaderboard snapshot updated",
                    extra={"event": "leaderboard_updated", "entries": count, "snapshot_date": today.isoformat()},
                )
            except Exception:
                logger.exception("Leaderboard snapshot failed", extra={"event": "leaderboard_update_failed"})

    @scheduler.before_loop
    async def before_scheduler(self) -> None:
        await self.bot.wait_until_ready()

    async def _run(self, task_name: str, operation) -> None:
        try:
            await operation()
        except Exception:
            logger.exception("Scheduled %s failed", task_name, extra={"event": "scheduled_task_failed"})
