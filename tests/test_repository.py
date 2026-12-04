import json
from datetime import date

import pytest

from bot.models.question import Question
from bot.repositories.database import Database
from bot.repositories.trivia_repository import (
    DuplicateSubmissionError,
    QuestionClosedError,
    TriviaRepository,
)


@pytest.fixture
def repository(tmp_path):
    database = Database(str(tmp_path / "trivia.db"))
    database.initialize()
    return TriviaRepository(database)


def question(identifier="q1", difficulty="medium"):
    return Question(
        identifier,
        identifier,
        "test",
        "A test question?",
        "Tests",
        difficulty,
        "Answer",
        ("Answer", "Wrong 1", "Wrong 2", "Wrong 3"),
    )


def post(repository, day, question_model=None):
    question_model = question_model or question()
    repository.cache_questions([question_model])
    daily = repository.create_daily_question(day, question_model, 123)
    repository.mark_posted(day, 123, 456)
    return daily


def test_question_is_cached_and_not_reused(repository):
    item = question()
    repository.cache_questions([item])
    assert repository.get_unused_question() == item
    repository.create_daily_question(date(2026, 1, 1), item, 123)
    assert repository.get_unused_question() is None


def test_legacy_question_is_upgraded_with_choices(repository):
    legacy = question()
    legacy = Question(
        legacy.id,
        legacy.fingerprint,
        legacy.provider,
        legacy.question_text,
        legacy.category,
        legacy.difficulty,
        legacy.correct_answer,
    )
    repository.cache_questions([legacy])
    assert repository.get_unused_question() is None

    updated = question()
    repository.cache_questions([updated])
    assert repository.get_unused_question() == updated


def test_submission_is_unique_and_question_must_be_open(repository):
    post(repository, date(2026, 1, 1))
    repository.set_submission(date(2026, 1, 1), 42, "TriviaUser", "Answer")
    with pytest.raises(DuplicateSubmissionError):
        repository.set_submission(date(2026, 1, 1), 42, "TriviaUser", "Another answer")
    with pytest.raises(QuestionClosedError):
        repository.set_submission(date(2026, 1, 2), 42, "TriviaUser", "Answer")


def test_selected_multiple_choice_option_is_scored(repository):
    day = date(2026, 1, 1)
    item = question()
    post(repository, day, item)
    repository.set_submission(day, 42, "Correct", item.choices[0])
    repository.set_submission(day, 43, "Incorrect", item.choices[1])

    repository.begin_reveal(day)

    assert repository.user_stats(42).lifetime_points == 2
    assert repository.user_stats(43).lifetime_points == 0


def test_leaderboard_snapshot_records_published_message(repository):
    day = date(2026, 1, 1)
    post(repository, day)
    repository.set_submission(day, 42, "TriviaUser", "Answer")
    entries = repository.leaderboard()

    assert repository.save_leaderboard_snapshot(day, entries, 456) == 1
    snapshot = json.loads(repository.get_setting("leaderboard_snapshot:2026-01-01"))
    assert snapshot[0]["username"] == "TriviaUser"
    assert repository.get_setting("leaderboard_message:2026-01-01") == "456"


def test_scoring_awards_points_to_every_correct_user_and_tracks_streak(repository):
    day_one = date(2026, 1, 1)
    post(repository, day_one, question("q1", "hard"))
    repository.set_submission(day_one, 42, "One", "answer")
    repository.set_submission(day_one, 43, "Two", " ANSWER ")
    repository.set_submission(day_one, 44, "Wrong", "nope")
    daily = repository.begin_reveal(day_one)
    assert daily and daily.status == "revealing"
    repository.begin_reveal(day_one)

    assert repository.user_stats(42).lifetime_points == 3
    assert repository.user_stats(43).lifetime_correct == 1
    assert repository.user_stats(44).lifetime_points == 0

    day_two = date(2026, 1, 2)
    post(repository, day_two, question("q2", "easy"))
    repository.set_submission(day_two, 42, "One", "Answer")
    repository.begin_reveal(day_two)
    stats = repository.user_stats(42)
    assert stats.current_streak == 2
    assert stats.longest_streak == 2
    assert stats.lifetime_points == 4
    assert repository.user_stats(43).current_streak == 0


def test_missed_day_resets_streak(repository):
    first = date(2026, 1, 1)
    post(repository, first)
    repository.set_submission(first, 42, "One", "Answer")
    repository.begin_reveal(first)

    next_day = date(2026, 1, 2)
    post(repository, next_day, question("q2"))
    repository.begin_reveal(next_day)

    third_day = date(2026, 1, 3)
    post(repository, third_day, question("q3"))
    repository.set_submission(third_day, 42, "One", "Answer")
    repository.begin_reveal(third_day)
    stats = repository.user_stats(42)
    assert stats.current_streak == 1
    assert stats.longest_streak == 1
