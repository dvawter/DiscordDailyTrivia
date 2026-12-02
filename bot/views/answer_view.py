from datetime import date

import discord

from bot.models.question import Question
from bot.modals.answer_modal import AnswerModal


class AnswerView(discord.ui.View):
    def __init__(self, service, question_date: date, question: Question):
        super().__init__(timeout=None)
        button = discord.ui.Button(
            label="Answer Question",
            style=discord.ButtonStyle.primary,
            custom_id=f"daily_trivia:answer:{question_date.isoformat()}",
        )
        button.callback = self._open_modal
        self.add_item(button)
        self.service = service
        self.question_date = question_date
        self.question = question

    async def _open_modal(self, interaction: discord.Interaction) -> None:
        await interaction.response.send_modal(
            AnswerModal(self.service, self.question_date, self.question)
        )
