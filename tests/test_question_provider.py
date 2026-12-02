import html

import pytest

from bot.services.opentdb_provider import OpenTDBProvider


def test_opentdb_response_parsing_decodes_entities_and_normalizes_question():
    questions = OpenTDBProvider.parse_payload(
        {
            "response_code": 0,
            "results": [
                {
                    "question": "Who&#039;s the &amp; famous?",
                    "correct_answer": "A &amp; B",
                    "incorrect_answers": ["C", "D", "E"],
                    "category": "Science &amp; Nature",
                    "difficulty": "easy",
                }
            ],
        }
    )
    assert len(questions) == 1
    assert questions[0].question_text == html.unescape("Who&#039;s the &amp; famous?")
    assert questions[0].correct_answer == "A & B"
    assert questions[0].category == "Science & Nature"
    assert questions[0].difficulty == "easy"
    assert set(questions[0].choices) == {"A & B", "C", "D", "E"}


def test_opentdb_skips_questions_without_four_distinct_choices():
    questions = OpenTDBProvider.parse_payload(
        {
            "response_code": 0,
            "results": [
                {
                    "question": "Question?",
                    "correct_answer": "Same",
                    "incorrect_answers": ["Same", "Wrong 1", "Wrong 2"],
                    "category": "Tests",
                    "difficulty": "easy",
                }
            ],
        }
    )
    assert questions == []


def test_opentdb_non_success_response_is_explicit():
    with pytest.raises(RuntimeError, match="response code 5"):
        OpenTDBProvider.parse_payload({"response_code": 5, "results": []})
