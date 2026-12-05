from datetime import date

from bot.models.question import DailyQuestion, LeaderboardEntry, Question
from bot.views.embeds import answer_prompt_embed, leaderboard_embed, question_embed, reveal_embed


def make_question() -> Question:
    return Question(
        id="question-1",
        fingerprint="fingerprint",
        provider="test",
        question_text="Which planet is known as the Red Planet?",
        category="Science",
        difficulty="easy",
        correct_answer="Mars",
        choices=("Mars", "Venus", "Jupiter", "Mercury"),
    )


def test_question_embeds_show_arcade_branding_and_private_answer_hint():
    embed = question_embed(date(2026, 12, 5), make_question())
    prompt = answer_prompt_embed(make_question())

    assert embed.title == "🎮 DAILY CHALLENGE • 2026-12-05"
    assert embed.author.name == "🕹️ DAILY TRIVIA ARCADE"
    assert "private until the reveal" in embed.footer.text
    assert prompt.title == "🕹️ LOCK IN YOUR ANSWER"
    assert "Only you can see your selection" in prompt.footer.text


def test_reveal_embed_pluralizes_correct_player_count():
    daily = DailyQuestion(
        question_date=date(2026, 12, 5),
        channel_id="123",
        message_id="456",
        status="revealed",
        posted_at=None,
        revealed_at=None,
        question=make_question(),
    )

    one_player = reveal_embed(daily, 1)
    multiple_players = reveal_embed(daily, 3)

    assert "1 player got it right" in one_player.description
    assert "3 players got it right" in multiple_players.description
    assert "Mars" in one_player.description


def test_leaderboard_embed_uses_medals_and_shows_streaks():
    entries = [
        LeaderboardEntry(1, "1", "First Player", 12, 6, 3),
        LeaderboardEntry(2, "2", "Second Player", 8, 4, 0),
    ]

    embed = leaderboard_embed(entries, date(2026, 12, 5))

    assert "🥇 **First Player**" in embed.description
    assert "🥈 **Second Player**" in embed.description
    assert "🔥 3-day streak" in embed.description
    assert "2026-12-05" in embed.title
