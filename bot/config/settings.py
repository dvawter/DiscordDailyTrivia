from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import datetime, time
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import yaml


@dataclass(frozen=True)
class Config:
    discord_token: str
    guild_id: int | None
    channel_id: int | None
    posting_time: time
    reveal_time: time
    leaderboard_update_time: time
    timezone: str
    database_path: str
    config_file: str

    @classmethod
    def load(cls, config_file: str | None = None) -> Config:
        path = config_file or os.getenv("CONFIG_FILE", "config/config.yaml")
        values: dict[str, Any] = {}
        file_path = Path(path)
        if file_path.is_file():
            with file_path.open("r", encoding="utf-8") as stream:
                loaded = yaml.safe_load(stream) or {}
            if not isinstance(loaded, dict):
                raise ValueError(f"Configuration in {file_path} must be a mapping")
            values.update(loaded)

        env_keys = {
            "discord_token": "DISCORD_TOKEN",
            "guild_id": "GUILD_ID",
            "channel_id": "CHANNEL_ID",
            "posting_time": "POSTING_TIME",
            "reveal_time": "REVEAL_TIME",
            "leaderboard_update_time": "LEADERBOARD_UPDATE_TIME",
            "timezone": "TIMEZONE",
            "database_path": "DATABASE_PATH",
        }
        for key, env_name in env_keys.items():
            if env_name in os.environ:
                values[key] = os.environ[env_name]

        token = str(values.get("discord_token", "")).strip()
        if not token:
            raise ValueError("Set discord_token in the config file or DISCORD_TOKEN")

        timezone = str(values.get("timezone", "UTC"))
        try:
            ZoneInfo(timezone)
        except ZoneInfoNotFoundError as error:
            raise ValueError(f"Unknown IANA timezone: {timezone}") from error

        return cls(
            discord_token=token,
            guild_id=_optional_int(values.get("guild_id"), "guild_id"),
            channel_id=_optional_int(values.get("channel_id"), "channel_id"),
            posting_time=_parse_time(values.get("posting_time", "09:00"), "posting_time"),
            reveal_time=_parse_time(values.get("reveal_time", "18:00"), "reveal_time"),
            leaderboard_update_time=_parse_time(
                values.get("leaderboard_update_time", "18:05"),
                "leaderboard_update_time",
            ),
            timezone=timezone,
            database_path=str(values.get("database_path", "./data/trivia.db")),
            config_file=str(file_path),
        )


def _optional_int(value: Any, name: str) -> int | None:
    if value is None or str(value).strip() == "":
        return None
    try:
        parsed = int(value)
    except (TypeError, ValueError) as error:
        raise ValueError(f"{name} must be an integer Discord ID") from error
    if parsed <= 0:
        raise ValueError(f"{name} must be a positive Discord ID")
    return parsed


def _parse_time(value: Any, name: str) -> time:
    try:
        return datetime.strptime(str(value), "%H:%M").time()
    except ValueError as error:
        raise ValueError(f"{name} must use 24-hour HH:MM format") from error
