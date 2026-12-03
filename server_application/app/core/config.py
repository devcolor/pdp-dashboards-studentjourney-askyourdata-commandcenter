"""Application settings, resolved per environment.

APP_ENV picks the environment (development | staging | production). Settings are then
loaded from, in increasing priority:

    .env.<APP_ENV>          committed, non-secret defaults
    .env.<APP_ENV>.local    git-ignored, local secrets and overrides
    real environment vars   what a hosting platform injects

so the same code runs everywhere and only configuration changes.
"""

import os
from enum import StrEnum
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url

from app.core.ai import AI_MODEL_IDS

SERVER_ROOT = Path(__file__).resolve().parents[2]

# Swagger UI. Hidden in production; error responses point here otherwise.
DOCS_PATH = "/docs"


class Environment(StrEnum):
    DEVELOPMENT = "development"
    STAGING = "staging"
    PRODUCTION = "production"


def _current_environment() -> Environment:
    return Environment(os.getenv("APP_ENV", Environment.DEVELOPMENT))


def _env_files(environment: Environment) -> tuple[Path, ...]:
    return (
        SERVER_ROOT / f".env.{environment}",
        SERVER_ROOT / f".env.{environment}.local",
    )


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=_env_files(_current_environment()),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_ENV: Environment = Environment.DEVELOPMENT
    PROJECT_NAME: str = "Braid API"
    VERSION: str = "0.1.0"
    API_V1_PREFIX: str = "/api/v1"

    DATABASE_URL: str = ""
    DATABASE_ECHO: bool = False
    DATABASE_POOL_SIZE: int = 5
    DATABASE_MAX_OVERFLOW: int = 10

    CORS_ORIGINS: list[str] = []

    # Remake the views (the dashboards' records, the analyst views) when the API starts, so they
    # match the code. Tests turn it off, as each test starts the API; one test checks it.
    REFRESH_VIEWS_ON_STARTUP: bool = True

    # How long a shared dashboard link works, in days.
    SHARED_PAGE_DAYS: int = 30

    # The server's AI switch: nothing reaches a model while it's off, whatever AI Settings says.
    # On by default; turn it off wherever server_application/README.md's "AI on real college
    # data: the rules" aren't met yet.
    ASK_AI_ENABLED: bool = True

    # Direct Claude calls for FAQ review and matching; never exposed to the browser.
    ANTHROPIC_API_KEY: SecretStr = SecretStr("")
    INSIGHT_REVIEW_MODEL: str = "claude-opus-4-7"
    INSIGHT_REVIEW_TIMEOUT_SECONDS: float = Field(default=150, ge=1, le=180)
    ASK_MATCHING_MODEL: str = "claude-opus-4-7"
    ASK_MATCHING_TIMEOUT_SECONDS: float = Field(default=25, ge=1, le=60)
    # Each AI use picks its models by one rule: the more the AI writes, the stronger the model;
    # when it only reads a question into choices, the smallest model that reads it reliably. A real
    # check of realistic questions decides, and each list ends in a backup for when AI Settings
    # doesn't allow the first.
    #
    # Askme Analyst: a question answered as a ready-to-save insight draft. Tried in
    # order: the first that AI Settings allows answers. Only models tested with it (effort and
    # structured output); in .env as JSON: ASK_ANALYST_MODELS='["claude-sonnet-5-5"]'.
    ASK_ANALYST_MODELS: list[str] = Field(
        default=["claude-opus-5-5", "claude-sonnet-5-5"], min_length=1
    )
    ASK_ANALYST_TIMEOUT_SECONDS: float = Field(default=120, ge=1, le=180)
    # How hard the model thinks before it writes the recipe: lower is quicker, higher more careful.
    ASK_ANALYST_EFFORT: Literal["low", "medium", "high"] = "high"
    # Askme What-If: reads a question into the page's choices (outcome, lever, students), never
    # numbers. Tried in order like ASK_ANALYST_MODELS; quick and small, so the cheapest first.
    WHAT_IF_MODELS: list[str] = Field(
        default=["claude-haiku-5-5", "claude-sonnet-5-5"], min_length=1
    )
    WHAT_IF_TIMEOUT_SECONDS: float = Field(default=20, ge=1, le=60)

    # Sign-in (app/services/auth.py): the longest a session lasts after signing in, in hours, and
    # how long it lasts without a request, in minutes.
    SESSION_MAX_HOURS: int = 8
    SESSION_IDLE_MINUTES: int = 60
    # Failed sign-ins allowed for one email within the window; past them, sign-in waits (429).
    SIGN_IN_FAILURES_ALLOWED: int = 10
    SIGN_IN_FAILURE_WINDOW_MINUTES: int = 15
    # Send the session cookie over HTTPS only. Empty for the default: off in development, where the
    # app and the tests' client use plain http://localhost; on everywhere else.
    SESSION_COOKIE_SECURE: bool | None = None
    # Where the app is, for the links the command line prints (mise run api:sign-in-link).
    APP_BASE_URL: str = "http://localhost:3000"

    @property
    def is_production(self) -> bool:
        return self.APP_ENV is Environment.PRODUCTION

    @property
    def session_cookie_secure(self) -> bool:
        if self.SESSION_COOKIE_SECURE is not None:
            return self.SESSION_COOKIE_SECURE
        return self.APP_ENV is not Environment.DEVELOPMENT

    @property
    def session_cookie_name(self) -> str:
        """With HTTPS, the `__Host-` prefix: the browser then keeps the cookie only if it's Secure,
        for this host alone and every path, so no other subdomain can set or replace it."""
        return "__Host-pdp_session" if self.session_cookie_secure else "pdp_session"

    @property
    def docs_path(self) -> str | None:
        """Where Swagger UI is served, or None in production, where it is turned off."""
        return None if self.is_production else DOCS_PATH

    @property
    def async_database_url(self) -> str:
        """DATABASE_URL with an async driver (asyncpg or aiosqlite), whatever form it is in."""
        value = self.DATABASE_URL
        for prefix in ("postgres://", "postgresql://"):
            if value.startswith(prefix):
                value = "postgresql+asyncpg://" + value.removeprefix(prefix)
                break
        if value.startswith("postgresql+asyncpg://"):
            url = make_url(value)
            query = dict(url.query)
            # Neon supplies libpq options; asyncpg accepts SSL as `ssl` instead.
            if "sslmode" in query:
                query.setdefault("ssl", query.pop("sslmode"))
            query.pop("channel_binding", None)
            return url.set(query=query).render_as_string(hide_password=False)
        if value.startswith("sqlite://"):
            return "sqlite+aiosqlite://" + value.removeprefix("sqlite://")
        return value

    @property
    def database_engine(self) -> Literal["postgresql", "sqlite"]:
        """PostgreSQL by default; SQLite when DATABASE_URL starts with sqlite://."""
        return "sqlite" if self.async_database_url.startswith("sqlite") else "postgresql"

    @field_validator("ASK_ANALYST_MODELS", "WHAT_IF_MODELS")
    @classmethod
    def _known_models(cls, models: list[str]) -> list[str]:
        # A typo would otherwise show up only as "AI Settings doesn't allow it".
        if unknown := [model for model in models if model not in AI_MODEL_IDS]:
            raise ValueError(f"Not in app/core/ai.py AI_MODELS: {', '.join(unknown)}")
        return models

    @model_validator(mode="after")
    def _require_database_url(self) -> Settings:
        # Fail at startup with a clear message instead of on the first query.
        if not self.DATABASE_URL:
            raise ValueError(
                f"DATABASE_URL is not set for APP_ENV={self.APP_ENV}. "
                f"Set it in .env.{self.APP_ENV}.local or as an environment variable."
            )
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
