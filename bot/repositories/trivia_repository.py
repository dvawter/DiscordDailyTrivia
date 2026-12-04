from __future__ import annotations

import json
import sqlite3
from datetime import date, timedelta
from typing import Iterable

from bot.models.question import (
    DailyQuestion,
    LeaderboardEntry,
    Question,
    UserStats,
    answers_match,
)
from bot.repositories.database import Database

POINTS = {"easy": 1, "medium": 2, "hard": 3}


class DuplicateSubmissionError(Exception):
    pass


class QuestionClosedError(Exception):
    pass


class TriviaRepository:
    def __init__(self, database: Database):
        self.database = database

    def cache_questions(self, questions: Iterable[Question]) -> int:
        rows = [
            (
                q.id, q.fingerprint, q.provider, q.question_text, q.category,
                q.difficulty, q.correct_answer, json.dumps(q.choices),
            )
            for q in questions
        ]
        with self.database.connection() as connection:
            before = connection.total_changes
            connection.executemany(
                "INSERT OR IGNORE INTO questions "
                "(id, fingerprint, provider, question_text, category, difficulty, correct_answer, choices_json) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                rows,
            )
            connection.executemany(
                """
                UPDATE questions SET choices_json = ?
                WHERE fingerprint = ? AND choices_json = '[]' AND ? != '[]'
                """,
                [(row[7], row[1], row[7]) for row in rows],
            )
            return connection.total_changes - before

    def get_unused_question(self) -> Question | None:
        with self.database.connection() as connection:
            row = connection.execute(
                """
                SELECT q.* FROM questions q
                WHERE q.choices_json != '[]' AND NOT EXISTS (
                    SELECT 1 FROM daily_questions d WHERE d.question_id = q.id
                )
                ORDER BY q.created_at, q.id
                LIMIT 1
                """
            ).fetchone()
        return _question_from_row(row) if row else None

    def update_pending_question(self, question_date: date, question: Question) -> None:
        with self.database.connection() as connection:
            cursor = connection.execute(
                """
                UPDATE daily_questions SET question_id = ?
                WHERE question_date = ? AND status = 'pending'
                """,
                (question.id, question_date.isoformat()),
            )
            if cursor.rowcount != 1:
                raise RuntimeError("Unable to replace the pending daily question")

    def create_daily_question(
        self, question_date: date, question: Question, channel_id: int | str
    ) -> DailyQuestion:
        with self.database.connection() as connection:
            connection.execute(
                "INSERT OR IGNORE INTO daily_questions(question_date, question_id, channel_id) "
                "VALUES (?, ?, ?)",
                (question_date.isoformat(), question.id, str(channel_id)),
            )
        result = self.get_daily_question(question_date)
        if result is None:
            raise RuntimeError("Daily question was not created")
        return result

    def get_daily_question(self, question_date: date) -> DailyQuestion | None:
        with self.database.connection() as connection:
            row = connection.execute(
                """
                SELECT d.question_date, d.channel_id, d.message_id, d.status,
                       d.posted_at, d.revealed_at, q.*
                FROM daily_questions d JOIN questions q ON q.id = d.question_id
                WHERE d.question_date = ?
                """,
                (question_date.isoformat(),),
            ).fetchone()
        if row is None:
            return None
        return DailyQuestion(
            question_date=date.fromisoformat(row["question_date"]),
            channel_id=row["channel_id"],
            message_id=row["message_id"],
            status=row["status"],
            posted_at=row["posted_at"],
            revealed_at=row["revealed_at"],
            question=_question_from_row(row),
        )

    def daily_questions_to_reveal(self) -> list[DailyQuestion]:
        with self.database.connection() as connection:
            rows = connection.execute(
                """
                SELECT d.question_date, d.channel_id, d.message_id, d.status,
                       d.posted_at, d.revealed_at, q.*
                FROM daily_questions d JOIN questions q ON q.id = d.question_id
                WHERE d.status IN ('posted', 'revealing')
                ORDER BY d.question_date
                """
            ).fetchall()
        return [_daily_from_row(row) for row in rows]

    def active_daily_questions(self) -> list[DailyQuestion]:
        with self.database.connection() as connection:
            rows = connection.execute(
                """
                SELECT d.question_date, d.channel_id, d.message_id, d.status,
                       d.posted_at, d.revealed_at, q.*
                FROM daily_questions d JOIN questions q ON q.id = d.question_id
                WHERE d.status = 'posted'
                """
            ).fetchall()
        return [_daily_from_row(row) for row in rows]

    def mark_posted(self, question_date: date, channel_id: int | str, message_id: int | str) -> None:
        with self.database.connection() as connection:
            connection.execute(
                """
                UPDATE daily_questions
                SET status = 'posted', channel_id = ?, message_id = ?,
                    posted_at = COALESCE(posted_at, CURRENT_TIMESTAMP)
                WHERE question_date = ? AND status = 'pending'
                """,
                (str(channel_id), str(message_id), question_date.isoformat()),
            )

    def update_pending_channel(self, question_date: date, channel_id: int | str) -> None:
        with self.database.connection() as connection:
            connection.execute(
                "UPDATE daily_questions SET channel_id = ? "
                "WHERE question_date = ? AND status = 'pending'",
                (str(channel_id), question_date.isoformat()),
            )

    def set_setting(self, key: str, value: str) -> None:
        with self.database.connection() as connection:
            connection.execute(
                """
                INSERT INTO settings(key, value) VALUES (?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value,
                    updated_at = CURRENT_TIMESTAMP
                """,
                (key, value),
            )

    def get_setting(self, key: str) -> str | None:
        with self.database.connection() as connection:
            row = connection.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
        return row["value"] if row else None

    def set_submission(
        self, question_date: date, discord_id: int | str, username: str, answer: str
    ) -> None:
        with self.database.connection() as connection:
            daily = connection.execute(
                "SELECT status FROM daily_questions WHERE question_date = ?",
                (question_date.isoformat(),),
            ).fetchone()
            if daily is None or daily["status"] != "posted":
                raise QuestionClosedError("This question is not accepting answers.")
            connection.execute(
                """
                INSERT INTO users(discord_id, username) VALUES (?, ?)
                ON CONFLICT(discord_id) DO UPDATE SET username = excluded.username,
                    updated_at = CURRENT_TIMESTAMP
                """,
                (str(discord_id), username),
            )
            try:
                connection.execute(
                    "INSERT INTO submissions(question_date, discord_id, answer_text) VALUES (?, ?, ?)",
                    (question_date.isoformat(), str(discord_id), answer),
                )
            except sqlite3.IntegrityError as error:
                if "UNIQUE constraint failed: submissions.question_date, submissions.discord_id" in str(error):
                    raise DuplicateSubmissionError("You have already submitted an answer.") from error
                raise

    def begin_reveal(self, question_date: date) -> DailyQuestion | None:
        day = question_date.isoformat()
        with self.database.connection() as connection:
            row = connection.execute(
                """
                SELECT d.question_date, d.channel_id, d.message_id, d.status,
                       d.posted_at, d.revealed_at, q.*
                FROM daily_questions d JOIN questions q ON q.id = d.question_id
                WHERE d.question_date = ?
                """,
                (day,),
            ).fetchone()
            if row is None or row["status"] not in ("posted", "revealing"):
                return None

            if row["status"] == "posted":
                submissions = connection.execute(
                    "SELECT discord_id, answer_text FROM submissions WHERE question_date = ?",
                    (day,),
                ).fetchall()
                correct_ids = {
                    submission["discord_id"]
                    for submission in submissions
                    if answers_match(submission["answer_text"], row["correct_answer"])
                }
                connection.execute(
                    "UPDATE submissions SET is_correct = 0 WHERE question_date = ?",
                    (day,),
                )
                connection.executemany(
                    "UPDATE submissions SET is_correct = 1 "
                    "WHERE question_date = ? AND discord_id = ?",
                    [(day, discord_id) for discord_id in correct_ids],
                )

                current_users = {
                    user["discord_id"]: user
                    for user in connection.execute(
                        "SELECT discord_id, current_streak, last_correct_date FROM users"
                    ).fetchall()
                }
                connection.execute(
                    "UPDATE users SET current_streak = 0, updated_at = CURRENT_TIMESTAMP"
                )
                previous_day = (question_date - timedelta(days=1)).isoformat()
                points = POINTS[row["difficulty"]]
                for discord_id in correct_ids:
                    user = current_users[discord_id]
                    streak = (
                        user["current_streak"] + 1
                        if user["last_correct_date"] == previous_day
                        else 1
                    )
                    connection.execute(
                        """
                        UPDATE users
                        SET current_streak = ?, longest_streak = MAX(longest_streak, ?),
                            lifetime_correct = lifetime_correct + 1,
                            lifetime_points = lifetime_points + ?,
                            last_correct_date = ?, updated_at = CURRENT_TIMESTAMP
                        WHERE discord_id = ?
                        """,
                        (streak, streak, points, day, discord_id),
                    )
                connection.execute(
                    "UPDATE daily_questions SET status = 'revealing' WHERE question_date = ?",
                    (day,),
                )
            refreshed = connection.execute(
                """
                SELECT d.question_date, d.channel_id, d.message_id, d.status,
                       d.posted_at, d.revealed_at, q.*
                FROM daily_questions d JOIN questions q ON q.id = d.question_id
                WHERE d.question_date = ?
                """,
                (day,),
            ).fetchone()
        return _daily_from_row(refreshed)

    def mark_revealed(self, question_date: date, reveal_message_id: int | str) -> None:
        with self.database.connection() as connection:
            connection.execute(
                """
                UPDATE daily_questions
                SET status = 'revealed', reveal_message_id = ?, revealed_at = CURRENT_TIMESTAMP
                WHERE question_date = ? AND status = 'revealing'
                """,
                (str(reveal_message_id), question_date.isoformat()),
            )

    def user_stats(self, discord_id: int | str) -> UserStats | None:
        with self.database.connection() as connection:
            row = connection.execute("SELECT * FROM users WHERE discord_id = ?", (str(discord_id),)).fetchone()
        if row is None:
            return None
        return UserStats(
            discord_id=row["discord_id"],
            username=row["username"],
            current_streak=row["current_streak"],
            longest_streak=row["longest_streak"],
            lifetime_correct=row["lifetime_correct"],
            lifetime_points=row["lifetime_points"],
            last_correct_date=row["last_correct_date"],
        )

    def correct_submission_count(self, question_date: date) -> int:
        with self.database.connection() as connection:
            row = connection.execute(
                "SELECT COUNT(*) AS count FROM submissions WHERE question_date = ? AND is_correct = 1",
                (question_date.isoformat(),),
            ).fetchone()
        return int(row["count"])

    def leaderboard(self, limit: int = 10) -> list[LeaderboardEntry]:
        with self.database.connection() as connection:
            rows = connection.execute(
                """
                SELECT discord_id, username, lifetime_points, lifetime_correct, current_streak
                FROM users
                ORDER BY lifetime_points DESC, lifetime_correct DESC, username COLLATE NOCASE
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [
            LeaderboardEntry(
                rank=index,
                discord_id=row["discord_id"],
                username=row["username"],
                lifetime_points=row["lifetime_points"],
                lifetime_correct=row["lifetime_correct"],
                current_streak=row["current_streak"],
            )
            for index, row in enumerate(rows, start=1)
        ]

    def save_leaderboard_snapshot(
        self,
        snapshot_date: date,
        entries: list[LeaderboardEntry] | None = None,
        message_id: int | str | None = None,
    ) -> int:
        entries = entries if entries is not None else self.leaderboard(limit=10)
        payload = [
            {
                "rank": item.rank,
                "discord_id": item.discord_id,
                "username": item.username,
                "points": item.lifetime_points,
            }
            for item in entries
        ]
        date_key = snapshot_date.isoformat()
        settings = [
            (f"leaderboard_snapshot:{date_key}", json.dumps(payload)),
        ]
        if message_id is not None:
            settings.append((f"leaderboard_message:{date_key}", str(message_id)))
        with self.database.connection() as connection:
            connection.executemany(
                """
                INSERT INTO settings(key, value) VALUES (?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value,
                    updated_at = CURRENT_TIMESTAMP
                """,
                settings,
            )
        return len(entries)


def _question_from_row(row: sqlite3.Row) -> Question:
    return Question(
        id=row["id"],
        fingerprint=row["fingerprint"],
        provider=row["provider"],
        question_text=row["question_text"],
        category=row["category"],
        difficulty=row["difficulty"],
        correct_answer=row["correct_answer"],
        choices=tuple(json.loads(row["choices_json"])),
    )


def _daily_from_row(row: sqlite3.Row) -> DailyQuestion:
    return DailyQuestion(
        question_date=date.fromisoformat(row["question_date"]),
        channel_id=row["channel_id"],
        message_id=row["message_id"],
        status=row["status"],
        posted_at=row["posted_at"],
        revealed_at=row["revealed_at"],
        question=_question_from_row(row),
    )
