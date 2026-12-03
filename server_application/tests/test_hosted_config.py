"""Hosted connection URL compatibility; all credentials here are test sentinels."""

import pytest
from sqlalchemy.engine import make_url

from app.core.config import Settings


@pytest.mark.parametrize("scheme", ["postgres", "postgresql", "postgresql+asyncpg"])
def test_neon_libpq_options_translate_to_asyncpg(scheme):
    original = (
        f"{scheme}://test:sentinel@database.example/db"
        "?sslmode=require&channel_binding=require&application_name=pdp-kit"
    )
    config = Settings(_env_file=None, DATABASE_URL=original)
    url = make_url(config.async_database_url)
    assert url.drivername == "postgresql+asyncpg"
    assert url.query == {"ssl": "require", "application_name": "pdp-kit"}
    assert url.password == "sentinel"
    assert original == config.DATABASE_URL


def test_existing_asyncpg_ssl_option_is_preserved():
    config = Settings(
        _env_file=None,
        DATABASE_URL="postgresql://test:sentinel@database.example/db?ssl=verify-full&sslmode=require",
    )
    assert make_url(config.async_database_url).query == {"ssl": "verify-full"}


def test_sqlite_url_is_unchanged_except_driver():
    config = Settings(_env_file=None, DATABASE_URL="sqlite:///./test.db")
    assert config.async_database_url == "sqlite+aiosqlite:///./test.db"


def test_pipeline_keeps_libpq_tls_options(monkeypatch):
    from app.core.config import settings
    from app.mock_data.pipeline import _backend_arguments

    monkeypatch.setattr(
        settings,
        "DATABASE_URL",
        "postgresql://test:sentinel@database.example/db?sslmode=require&channel_binding=require",
    )
    arguments, environment = _backend_arguments()
    assert arguments == ["--backend", "postgres"]
    assert make_url(environment["PDP_POSTGRES_URL"]).query == {
        "sslmode": "require",
        "channel_binding": "require",
    }
