from typing import Literal

from platformdirs import user_data_path
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


def default_database_url() -> str:
    """Per-user SQLite file, stable across working directories and reinstalls (ADR 0001)."""
    path = user_data_path('habit', appauthor=False) / 'habits.db'
    if not path.is_absolute():
        # platformdirs keeps a relative XDG_DATA_HOME, which would follow the working directory.
        raise ValueError(
            f'Per-user data path {path} is relative. Set XDG_DATA_HOME to an '
            'absolute path, or choose a database with DATABASE_URL.'
        )
    return f'sqlite:///{path}'


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file='.env',
        env_file_encoding='utf-8',
        case_sensitive=True,
        env_ignore_empty=True,
        extra='ignore',
    )

    # Project Details
    PROJECT_NAME: str = 'Habits.py'
    PROJECT_DESCRIPTION: str = 'Track Daily and Weekly Habits from the command line.'
    # Environment
    ENVIRONMENT: Literal['local', 'dev', 'prod'] = 'local'
    DEBUG: bool = False
    # Database
    DATABASE_URL: str = Field(default_factory=default_database_url)


app_settings = Settings()
