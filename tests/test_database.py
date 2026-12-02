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
    assert [row["version"] for row in versions] == ["001_initial.sql"]


def test_database_migration_is_idempotent(tmp_path):
    database = Database(str(tmp_path / "trivia.db"))
    database.initialize()
    database.initialize()

    with database.connection() as connection:
        assert connection.execute("SELECT COUNT(*) FROM schema_migrations").fetchone()[0] == 1
