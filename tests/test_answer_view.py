from datetime import date
import asyncio
from types import SimpleNamespace

import discord

from bot.models.question import Question
from bot.repositories.trivia_repository import (
    DuplicateSubmissionError,
    QuestionClosedError,
)
from bot.views.answer_view import AnswerPromptView


class FakeResponse:
    def __init__(self):
        self.messages = []

    async def send_message(self, content, ephemeral=False):
        self.messages.append((content, ephemeral))


class RaisingService:
    def __init__(self, error):
        self.error = error

    def submit_answer(self, *args):
        raise self.error


def test_answer_prompt_offers_each_choice_in_a_select_menu():
    question = Question(
        "q1",
        "q1",
        "test",
        "Which answer is correct?",
        "Tests",
        "easy",
        "Correct",
        ("Correct", "Wrong 1", "Wrong 2", "Wrong 3"),
    )
    view = AnswerPromptView(None, date(2026, 1, 1), question)

    assert len(view.children) == 1
    select = view.children[0]
    assert isinstance(select, discord.ui.Select)
    assert {option.value for option in select.options} == set(question.choices)


def test_duplicate_submission_gets_private_response():
    question = Question("q1", "q1", "test", "Question?", "Tests", "easy", "Correct")
    response = FakeResponse()
    interaction = SimpleNamespace(
        user=SimpleNamespace(id=42, display_name="Player"),
        response=response,
    )
    view = AnswerPromptView(
        RaisingService(DuplicateSubmissionError()),
        date(2026, 1, 1),
        question,
    )

    asyncio.run(view._submit_answer(interaction, "Correct"))

    assert response.messages == [
        ("You have already submitted an answer for this question.", True)
    ]


def test_closed_question_gets_private_response():
    question = Question("q1", "q1", "test", "Question?", "Tests", "easy", "Correct")
    response = FakeResponse()
    interaction = SimpleNamespace(
        user=SimpleNamespace(id=42, display_name="Player"),
        response=response,
    )
    view = AnswerPromptView(
        RaisingService(QuestionClosedError()),
        date(2026, 1, 1),
        question,
    )

    asyncio.run(view._submit_answer(interaction, "Correct"))

    assert response.messages == [
        ("This question is no longer accepting answers.", True)
    ]
