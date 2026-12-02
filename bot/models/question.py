from dataclasses import dataclass
from datetime import date
import re
import unicodedata


@dataclass(frozen=True)
class Question:
    id: str
    fingerprint: str
    provider: str
    question_text: str
    category: str
    difficulty: str
    correct_answer: str
    choices: tuple[str, ...] = ()


@dataclass(frozen=True)
class DailyQuestion:
    question_date: date
    channel_id: str
    message_id: str | None
    status: str
    posted_at: str | None
    revealed_at: str | None
    question: Question


@dataclass(frozen=True)
class UserStats:
    discord_id: str
    username: str
    current_streak: int
    longest_streak: int
    lifetime_correct: int
    lifetime_points: int
    last_correct_date: str | None


@dataclass(frozen=True)
class LeaderboardEntry:
    rank: int
    discord_id: str
    username: str
    lifetime_points: int
    lifetime_correct: int
    current_streak: int


def normalize_answer(answer: str) -> str:
    normalized = unicodedata.normalize("NFKC", answer).casefold()
    return re.sub(r"\s+", " ", normalized).strip()


def answers_match(submitted: str, correct: str) -> bool:
    return normalize_answer(submitted) == normalize_answer(correct)
