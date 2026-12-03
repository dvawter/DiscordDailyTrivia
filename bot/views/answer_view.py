from datetime import date
import random

import discord

from bot.models.question import Question
from bot.modals.answer_modal import AnswerModal
from bot.repositories.trivia_repository import (
    DuplicateSubmissionError,
    QuestionClosedError,
)


class AnswerView(discord.ui.View):
    def __init__(self, service, question_date: date, question: Question):
        super().__init__(timeout=None)
        button = discord.ui.Button(
            label="Answer Question",
            style=discord.ButtonStyle.primary,
            custom_id=f"daily_trivia:answer:{question_date.isoformat()}",
        )
        button.callback = self._show_private_prompt
        self.add_item(button)
        self.service = service
        self.question_date = question_date
        self.question = question

    async def _show_private_prompt(self, interaction: discord.Interaction) -> None:
        embed = discord.Embed(
            title="Today's question",
            description=self.question.question_text,
            color=discord.Color.blurple(),
        )
        embed.add_field(name="Category", value=self.question.category, inline=True)
        embed.add_field(
            name="Difficulty",
            value=self.question.difficulty.title(),
            inline=True,
        )
        await interaction.response.send_message(
            embed=embed,
            view=AnswerPromptView(self.service, self.question_date, self.question),
            ephemeral=True,
        )


class AnswerPromptView(discord.ui.View):
    def __init__(self, service, question_date: date, question: Question):
        super().__init__(timeout=300)
        self.service = service
        self.question_date = question_date
        self.question = question
        self.choice_select: discord.ui.Select | None = None

        if question.choices:
            choices = list(question.choices)
            random.shuffle(choices)
            self.choice_select = discord.ui.Select(
                placeholder="Select your answer",
                options=[
                    discord.SelectOption(label=choice, value=choice)
                    for choice in choices
                ],
                min_values=1,
                max_values=1,
            )
            self.choice_select.callback = self._select_answer
            self.add_item(self.choice_select)
        else:
            button = discord.ui.Button(
                label="Enter answer",
                style=discord.ButtonStyle.primary,
            )
            button.callback = self._enter_legacy_answer
            self.add_item(button)

    async def _select_answer(self, interaction: discord.Interaction) -> None:
        if self.choice_select is None:
            raise RuntimeError("Answer choices are not available")
        await self._submit_answer(interaction, self.choice_select.values[0])

    async def _enter_legacy_answer(self, interaction: discord.Interaction) -> None:
        await interaction.response.send_modal(
            AnswerModal(self.service, self.question_date)
        )

    async def _submit_answer(
        self, interaction: discord.Interaction, answer: str
    ) -> None:
        try:
            self.service.submit_answer(
                self.question_date,
                interaction.user.id,
                interaction.user.display_name,
                answer,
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
