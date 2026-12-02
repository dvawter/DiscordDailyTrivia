from datetime import date

import discord

from bot.models.question import Question
from bot.repositories.trivia_repository import (
    DuplicateSubmissionError,
    QuestionClosedError,
)


class AnswerModal(discord.ui.Modal):
    answer = discord.ui.TextInput(
        label="Your answer",
        placeholder="Enter your answer",
        min_length=1,
        max_length=500,
        required=True,
    )

    def __init__(self, service, question_date: date, question: Question):
        super().__init__(title="Daily Trivia Answer")
        self.service = service
        self.question_date = question_date
        self.answer.label = f"Answer: {question.question_text[:37]}".strip()

    async def on_submit(self, interaction: discord.Interaction) -> None:
        try:
            self.service.submit_answer(
                self.question_date,
                interaction.user.id,
                interaction.user.display_name,
                str(self.answer.value),
            )
        except DuplicateSubmissionError:
            await interaction.response.send_message(
                "You have already submitted an answer for this question.",
                ephemeral=True,
            )
            return
        except QuestionClosedError:
            await interaction.response.send_message(
                "This question is no longer accepting answers.",
                ephemeral=True,
            )
            return
        await interaction.response.send_message(
            "✅ Your answer has been recorded.",
            ephemeral=True,
        )
