import sqlite3
from pathlib import Path

from bot.repositories.database import Database


def test_database_initializes_schema_and_migrations(tmp_path):
    database = Database(str(tmp_path / "trivia.db"))
    database.initialize()

    with database.connection() as connection:
        tables = {
            row["name"]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            )
        }
        versions = connection.execute("SELECT version FROM schema_migrations").fetchall()

    assert {"users", "questions", "daily_questions", "submissions", "settings"} <= tables
    assert [row["version"] for row in versions] == [
        "001_initial.sql",
        "002_question_choices.sql",
    ]
    with database.connection() as connection:
        columns = {
            row["name"] for row in connection.execute("PRAGMA table_info(questions)")
        }
    assert "choices_json" in columns


def test_database_migration_is_idempotent(tmp_path):
    database = Database(str(tmp_path / "trivia.db"))
    database.initialize()
    database.initialize()

    with database.connection() as connection:
        assert connection.execute("SELECT COUNT(*) FROM schema_migrations").fetchone()[0] == 2


def test_choices_migration_preserves_legacy_questions(tmp_path):
    database_path = tmp_path / "legacy.db"
    migration_dir = Path(__file__).resolve().parents[1] / "database" / "migrations"
    connection = sqlite3.connect(database_path)
    connection.execute(
        "CREATE TABLE schema_migrations "
        "(version TEXT PRIMARY KEY, applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)"
    )
    connection.executescript(
        (migration_dir / "001_initial.sql").read_text(encoding="utf-8")
    )
    connection.execute(
        "INSERT INTO questions "
        "(id, fingerprint, provider, question_text, category, difficulty, correct_answer) "
        "VALUES ('legacy', 'legacy', 'test', 'Question?', 'Tests', 'easy', 'Answer')"
    )
    connection.execute("INSERT INTO schema_migrations(version) VALUES ('001_initial.sql')")
    connection.commit()
    connection.close()

    database = Database(str(database_path))
    database.initialize()

    with database.connection() as connection:
        question = connection.execute(
            "SELECT question_text, choices_json FROM questions WHERE id = 'legacy'"
        ).fetchone()
    assert question["question_text"] == "Question?"
    assert question["choices_json"] == "[]"
