from datetime import date

import discord

from bot.models.question import Question
from bot.views.answer_view import AnswerPromptView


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
