# Daily Trivia

A lightweight, self-hosted Discord trivia app. It posts one question per local calendar day, collects private multiple-choice answers through a Discord select menu, and reveals and scores answers at a configurable time. This is an MVP using Python 3.12+, `discord.py`, SQLite, Docker, and Docker Compose.

## Features

- One question per day per configured bot instance; users answer privately and can submit only once.
- Arcade-style Discord posts with colorful embeds, emoji accents, and podium-style leaderboard rankings.
- Correct answers are revealed later; every correct participant earns points.
- Easy/Medium/Hard questions award 1/2/3 points. Current and longest streaks, correct-answer totals, and lifetime points are tracked.
- `/leaderboard`, `/stats`, `/streak`, `/question`, and `/help`.
- Administrator-only `/admin channel`, `/admin post-now`, `/admin reveal-now`, and `/admin reload`.
- Open Trivia Database multiple-choice questions and their four choices are cached in SQLite and not reused.
- SQLite schema migrations run automatically on startup.
- Daily post, reveal, and leaderboard-post jobs run in the bot process. Pending reveals are retried after downtime; dates missed before a question was posted are not backfilled.

## Quick start with Docker Compose

1. Copy `.env.example` to `.env` and set `DISCORD_TOKEN` and `GUILD_ID`.
2. Copy `config/config.example.yaml` to `config/config.yaml`; adjust the timezone and daily times. Set `CHANNEL_ID` in `.env` or use `/admin channel` after inviting the bot.
3. Invite the bot with the `bot` and `applications.commands` scopes. It needs permission to view/send messages in the trivia channel and to use application commands.
4. Start it:

   ```sh
   docker compose up -d --build
   docker compose logs -f
   ```

The database is stored in the Compose-managed `trivia-data` volume at `/data/trivia.db`. Back up that volume to preserve scores and cached questions.

## Local development

Requires Python 3.12 or newer. Copy the configuration example, set `DISCORD_TOKEN` and `GUILD_ID` in the environment (or a local `.env` is not loaded automatically), then run:

```sh
python -m venv .venv
# Activate the virtual environment for your shell
pip install -r requirements-dev.txt
python -m bot.main
```

By default, the database path is `./data/trivia.db`. Override it with `DATABASE_PATH`. For local use, make sure the configuration path is set with `CONFIG_FILE=config/config.yaml` if the file is elsewhere.

## Configuration

`CONFIG_FILE` defaults to `config/config.yaml`. The file is optional; environment variables override matching YAML settings.

| YAML key | Environment variable | Default |
|---|---|---|
| `discord_token` | `DISCORD_TOKEN` | Required |
| `guild_id` | `GUILD_ID` | None (global command sync) |
| `channel_id` | `CHANNEL_ID` | None (set with `/admin channel`) |
| `posting_time` | `POSTING_TIME` | `09:00` |
| `reveal_time` | `REVEAL_TIME` | `18:00` |
| `leaderboard_update_time` | `LEADERBOARD_UPDATE_TIME` | `18:05` |
| `timezone` | `TIMEZONE` | `UTC` |
| `database_path` | `DATABASE_PATH` | `./data/trivia.db` |

Use IANA timezone names such as `America/New_York`. The post and reveal times use 24-hour `HH:MM` format. A configured channel ID is optional: an administrator can set the channel with `/admin channel`.

## Commands and behavior

- `/question` shows today's question when posted and otherwise shows its status.
- `/stats` and `/streak` show the invoking user's tracked stats.
- `/leaderboard` displays the top 10 users by lifetime points.
- `/admin post-now` posts today's question early if it has not already been posted. Repeating it does not create another post.
- `/admin reveal-now` reveals and scores today's posted question.
- `/admin reload` reloads the YAML/environment-backed settings. It does not reconnect the bot if its token was changed; restart the container to apply token changes.

Clicking **Answer Question** shows the full question and a private dropdown of choices. Selecting an option records it privately; other users cannot see the selection before reveal. Previously cached questions without choices are upgraded when OpenTDB returns them again; an already-posted legacy question retains its free-response modal.

At `leaderboard_update_time`, the bot posts the top 10 leaderboard to the configured trivia channel and stores a daily snapshot in SQLite. `/leaderboard` always reads current scores.

## Development and tests

```sh
pip install -r requirements-dev.txt
pytest
```

The tests cover migrations, repository behavior, scoring/streaks, answer-choice UI, and OpenTDB response parsing without requiring Discord credentials or network access.

## MVP notes / future enhancements

- Add configurable accepted-answer aliases and richer answer normalization.
- Add question review/curation and provider selection controls.
- Add configurable leaderboard announcements or a maintained leaderboard message.
- Add operational health checks, metrics, and an admin data-export workflow.
- Add multi-guild isolation if deploying one bot instance to multiple independent communities.

The MVP treats each configured bot instance as one daily trivia community. It uses SQLite and an in-process scheduler rather than a web framework or external job service.
