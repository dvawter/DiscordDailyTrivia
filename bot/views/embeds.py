from datetime import date

import discord

from bot.models.question import DailyQuestion, LeaderboardEntry, Question


ARCADE_COLOR = discord.Color.from_rgb(124, 58, 237)
REVEAL_COLOR = discord.Color.from_rgb(46, 204, 113)
LEADERBOARD_COLOR = discord.Color.from_rgb(255, 190, 11)


def _brand(embed: discord.Embed) -> discord.Embed:
    embed.set_author(name="🕹️ DAILY TRIVIA ARCADE")
    return embed


def _difficulty_icon(difficulty: str) -> str:
    return {
        "easy": "🟢",
        "medium": "🟡",
        "hard": "🔴",
    }.get(difficulty.lower(), "⚡")


def question_embed(day: date, question: Question) -> discord.Embed:
    embed = discord.Embed(
        title=f"🎮 DAILY CHALLENGE • {day.isoformat()}",
        description=f"**{question.question_text}**",
        color=ARCADE_COLOR,
    )
    embed.add_field(name="🎯 CATEGORY", value=question.category, inline=True)
    embed.add_field(
        name=f"{_difficulty_icon(question.difficulty)} DIFFICULTY",
        value=question.difficulty.title(),
        inline=True,
    )
    embed.set_footer(text="🔐 Lock in your answer • Your choice stays private until the reveal")
    return _brand(embed)


def answer_prompt_embed(question: Question) -> discord.Embed:
    embed = discord.Embed(
        title="🕹️ LOCK IN YOUR ANSWER",
        description=f"**{question.question_text}**",
        color=ARCADE_COLOR,
    )
    embed.add_field(name="🎯 CATEGORY", value=question.category, inline=True)
    embed.add_field(
        name=f"{_difficulty_icon(question.difficulty)} DIFFICULTY",
        value=question.difficulty.title(),
        inline=True,
    )
    embed.set_footer(text="🔒 Only you can see your selection")
    return _brand(embed)


def reveal_embed(daily: DailyQuestion, correct_count: int) -> discord.Embed:
    players = "player" if correct_count == 1 else "players"
    embed = discord.Embed(
        title=f"🏁 THE REVEAL • {daily.question_date.isoformat()}",
        description=(
            f"**{daily.question.question_text}**\n\n"
            f"✅ **Correct answer:** {daily.question.correct_answer}\n\n"
            f"🎉 **{correct_count}** {players} got it right!"
        ),
        color=REVEAL_COLOR,
    )
    embed.set_footer(text="Thanks for playing • The next daily challenge is on its way")
    return _brand(embed)


def leaderboard_embed(
    entries: list[LeaderboardEntry], day: date | None = None
) -> discord.Embed:
    if entries:
        medals = {1: "🥇", 2: "🥈", 3: "🥉"}
        lines = []
        for entry in entries:
            rank = medals.get(entry.rank, f"🎮 **{entry.rank}.**")
            streak = f"🔥 {entry.current_streak}-day streak" if entry.current_streak else "—"
            lines.append(
                f"{rank} **{discord.utils.escape_markdown(entry.username)}**\n"
                f"⚡ **{entry.lifetime_points} pts** · ✅ {entry.lifetime_correct} correct · {streak}"
            )
        description = "\n".join(lines)
    else:
        description = "🎯 No scores yet—be the first player on the board!"

    title = "🏆 HIGH SCORES"
    if day is not None:
        title = f"{title} • {day.isoformat()}"
    embed = discord.Embed(
        title=title,
        description=description,
        color=LEADERBOARD_COLOR,
    )
    embed.set_footer(text="⚡ Points · ✅ Correct answers · 🔥 Current streak")
    return _brand(embed)
