"""Tests run against their own database, migrated to head, so development data is never touched.

They use the same kind of database the app is set up for (`mise run db:choose`): PostgreSQL or
SQLite. `mise run api:test-sqlite` (TEST_ON_SQLITE=true) runs them on SQLite
either way.
The test database is named after the development one: pdp_kit_dev becomes pdp_kit_test.
"""

import asyncio
import os
import sqlite3
from collections.abc import Callable, Iterator
from datetime import UTC, datetime
from itertools import count
from pathlib import Path

from dotenv import dotenv_values
from sqlalchemy.engine import make_url

_SERVER_ROOT = Path(__file__).resolve().parents[1]
# A contributor's own choice (.env.development.local) wins over the committed .env.development.
_CONFIGURED_URL = os.getenv("DATABASE_URL") or (
    dotenv_values(_SERVER_ROOT / ".env.development.local").get("DATABASE_URL")
    or dotenv_values(_SERVER_ROOT / ".env.development").get("DATABASE_URL", "")
)


def _default_test_database_url() -> str:
    """The configured database, but a separate test copy: pdp_kit_dev becomes pdp_kit_test."""
    if not _CONFIGURED_URL:
        return "postgresql+asyncpg://postgres:postgres@localhost:5435/pdp_kit_test"
    url = make_url(_CONFIGURED_URL)
    database = Path(url.database or "pdp_kit_dev")
    test_name = database.stem.removesuffix("_dev") + "_test"
    if url.drivername.startswith("sqlite") or os.getenv("TEST_ON_SQLITE") == "true":
        # A file next to the development database.
        return f"sqlite:///./{test_name}.db"
    # A database on the same PostgreSQL server.
    return url.set(database=test_name).render_as_string(hide_password=False)


TEST_DATABASE_URL = os.getenv("TEST_DATABASE_URL", _default_test_database_url())
# Must be set before app settings are imported; real env vars override the .env files.
os.environ["DATABASE_URL"] = TEST_DATABASE_URL
# Every test starts the API; remaking the views each time only slows them down. One test checks it.
os.environ["REFRESH_VIEWS_ON_STARTUP"] = "false"

import asyncpg  # noqa: E402
import pytest  # noqa: E402
from alembic.config import Config  # noqa: E402
from anyio.from_thread import BlockingPortal  # noqa: E402
from fastapi import Request  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from alembic import command  # noqa: E402
from app.api.dependencies import SessionDep, current_actor  # noqa: E402
from app.core.access import AiFeature, Permission, Role  # noqa: E402
from app.core.config import SERVER_ROOT, settings  # noqa: E402
from app.main import app  # noqa: E402
from app.mock_data.seed import load_normalized_tables  # noqa: E402
from app.mock_data.tutoring_sample import upload_samples  # noqa: E402
from app.models.college_data import UPLOAD_TABLES  # noqa: E402
from app.models.user import UserStatus  # noqa: E402
from app.services.activity import Actor  # noqa: E402
from app.services.passwords import hash_password  # noqa: E402
from app.services.people import new_person  # noqa: E402
from app.services.uploads import filing  # noqa: E402
from tests.database import with_session  # noqa: E402
from tests.people import sign_in_as  # noqa: E402


@pytest.fixture(autouse=True)
def no_live_claude_credentials(monkeypatch):
    """Tests never use a contributor's real Claude credential."""
    from pydantic import SecretStr

    monkeypatch.setattr(settings, "ANTHROPIC_API_KEY", SecretStr(""))


# asyncpg itself takes a plain postgresql:// URL, without SQLAlchemy's driver suffix.
_ASYNCPG_URL = TEST_DATABASE_URL.replace("postgresql+asyncpg://", "postgresql://")


# SQLite keeps the whole database in one file.
_SQLITE_PATH = (
    Path(make_url(settings.async_database_url).database or "")
    if settings.database_engine == "sqlite"
    else None
)


# Every table the tests write to, emptied before each test. users after the tables that point at it.
_TABLES = (
    "documents",
    "shared_pages",
    *(table.__tablename__ for table in UPLOAD_TABLES),
    "student_keys",
    "data_uploads",
    "activity_log",
    "access_links",
    "sessions",
    "college_settings",
    "users",
)


async def _create_test_database_if_missing() -> None:
    server_url, database_name = _ASYNCPG_URL.rsplit("/", 1)
    connection = await asyncpg.connect(f"{server_url}/postgres")
    try:
        exists = await connection.fetchval(
            "SELECT 1 FROM pg_database WHERE datname = $1", database_name
        )
        if not exists:
            await connection.execute(f'CREATE DATABASE "{database_name}"')
    finally:
        await connection.close()


async def _empty_tables() -> None:
    connection = await asyncpg.connect(_ASYNCPG_URL)
    try:
        present = {
            row["tablename"]
            for row in await connection.fetch(
                "SELECT tablename FROM pg_tables WHERE schemaname = 'public'"
            )
        }
        tables = [table for table in _TABLES if table in present]
        if tables:
            await connection.execute(f"TRUNCATE {', '.join(tables)}")
    finally:
        await connection.close()


@pytest.fixture(scope="session", autouse=True)
def migrated_database() -> None:
    if _SQLITE_PATH:
        _SQLITE_PATH.unlink(missing_ok=True)  # start from an empty file every run
    else:
        asyncio.run(_create_test_database_if_missing())
    command.upgrade(Config(toml_file=str(SERVER_ROOT / "pyproject.toml")), "head")


@pytest.fixture(autouse=True)
def clean_tables() -> None:
    if _SQLITE_PATH:
        with sqlite3.connect(_SQLITE_PATH) as connection:
            existing = {
                row[0]
                for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")
            }
            for table in _TABLES:
                if table in existing:
                    connection.execute(f"DELETE FROM {table}")
    else:
        asyncio.run(_empty_tables())


# The default client is a SuperAdmin, so the many tests of what SuperAdmins do needn't each sign
# someone in: its requests carry this test-only header, and only the tests' stand-in for
# current_actor knows it. Every other request goes the real way, through the session cookie:
# `anonymous_client`, and `client_as(role)`, which signs a new person in.
_TEST_ACTOR_HEADER = "X-Test-Actor"
TEST_SUPER_ADMIN = Actor(
    id=None,
    label="Test SuperAdmin",
    roles=(Role.SUPER_ADMIN,),
    permissions=frozenset(Permission),
    ai_features=frozenset(AiFeature),  # SuperAdmins always have it
)
CLIENT_PASSWORD = "test password 1"


async def _current_actor_in_tests(request: Request, session: SessionDep) -> Actor:
    if request.headers.get(_TEST_ACTOR_HEADER) == "super-admin":
        return TEST_SUPER_ADMIN
    return await current_actor(request, session)


@pytest.fixture
def app_portal() -> Iterator[BlockingPortal]:
    """The app, started, on one event loop that every client in the test shares, as the real app
    has one: a pooled database connection belongs to the loop that opened it, so clients on loops
    of their own couldn't share the pool."""
    # Set for each test, as a test may clear the overrides it made (test_health does).
    app.dependency_overrides[current_actor] = _current_actor_in_tests
    with TestClient(app) as runner:
        yield runner.portal


def _client_on(portal: BlockingPortal, headers: dict[str, str] | None = None) -> TestClient:
    """A client with cookies of its own, sending its requests through the shared loop. Like the
    app, it sends the write header (X-Requested-By) with every request."""
    test_client = TestClient(app, headers={"X-Requested-By": "pdp-kit", **(headers or {})})
    test_client.portal = portal
    return test_client


@pytest.fixture
def super_admin_client(app_portal: BlockingPortal) -> TestClient:
    """A SuperAdmin, by the test-only header."""
    return _client_on(app_portal, {_TEST_ACTOR_HEADER: "super-admin"})


@pytest.fixture
def client(super_admin_client: TestClient) -> TestClient:
    """The default: a SuperAdmin. A module about signing in makes it `anonymous_client` instead
    (test_auth.py)."""
    return super_admin_client


@pytest.fixture
def anonymous_client(app_portal: BlockingPortal) -> TestClient:
    """Nobody signed in, until the test signs someone in with it."""
    return _client_on(app_portal)


@pytest.fixture
def client_as(app_portal: BlockingPortal) -> Callable[[Role], TestClient]:
    """`client_as(Role.ANALYST)`: a new active person with that role, signed in for real (their
    password, POST /auth/sign-in, the cookie), and their client."""
    numbers = count(1)

    def sign_in_as(role: Role) -> TestClient:
        email = f"{role.lower()}.{next(numbers)}@college.edu"

        async def add(session) -> None:
            person = new_person(f"Test {role}", email, [role], UserStatus.ACTIVE)
            person.password_hash = hash_password(CLIENT_PASSWORD)
            person.password_set_at = datetime.now(UTC)
            session.add(person)
            await session.commit()

        with_session(add)
        test_client = _client_on(app_portal)
        signed_in = test_client.post(
            "/api/v1/auth/sign-in", json={"email": email, "password": CLIENT_PASSWORD}
        )
        assert signed_in.status_code == 204, signed_in.text
        return test_client

    return sign_in_as


@pytest.fixture
def analyst_client(anonymous_client: TestClient) -> TestClient:
    """An Analyst, signed in for real (their session cookie): what Data Uploads needs. Built on
    `anonymous_client`, as the default `client` is a SuperAdmin by the test-only header."""
    sign_in_as(anonymous_client, Role.ANALYST)
    return anonymous_client


@pytest.fixture
def tutoring_uploaded(tmp_path, monkeypatch) -> None:
    """Each college's synthetic tutoring file, uploaded as the seed does, kept in a temporary
    folder. Each test starts with no uploads, so nothing's tutored until it's used."""
    monkeypatch.setattr(filing, "COLLEGES_FOLDER", tmp_path)
    with_session(upload_samples)


@pytest.fixture(scope="session")
def normalized_tables(migrated_database: None) -> None:
    """The generated colleges through the whole pipeline, once. MockCollege's 110,000 rows are left
    out to keep the tests quick; test_cohort_records has what's special about them."""

    with_session(lambda session: load_normalized_tables(session, include_mock_college=False))
