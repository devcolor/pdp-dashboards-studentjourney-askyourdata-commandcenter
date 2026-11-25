"""Run code against the test database from a synchronous test, with a fresh engine each time."""

import asyncio
from collections.abc import Awaitable, Callable, Coroutine
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import settings
from app.db.session import engine as app_engine


def with_session[T](work: Callable[[AsyncSession], Awaitable[T]]) -> T:
    """Open a session, run `work` with it, and return its result. `work` commits if it must."""

    async def run() -> T:
        engine = create_async_engine(settings.async_database_url)
        try:
            async with async_sessionmaker(engine)() as session:
                return await work(session)
        finally:
            await engine.dispose()

    return asyncio.run(run())


def run_app[T](work: Coroutine[Any, Any, T]) -> T:
    """Run app code that uses the app's own engine, then empty that engine's pool.

    asyncpg connections belong to the event loop that opened them. Each asyncio.run starts a new
    loop, so pooled connections left behind would fail or hang the next test on PostgreSQL.
    """

    async def run() -> T:
        try:
            return await work
        finally:
            await app_engine.dispose()

    return asyncio.run(run())


def fetch_mappings(sql: str) -> list[dict[str, Any]]:
    async def work(session: AsyncSession) -> list[dict[str, Any]]:
        return [dict(row) for row in (await session.execute(text(sql))).mappings()]

    return with_session(work)


def execute(sql: str) -> None:
    """Run one statement and commit it."""

    async def work(session: AsyncSession) -> None:
        await session.execute(text(sql))
        await session.commit()

    with_session(work)


def logged() -> list[dict[str, Any]]:
    """The activity log, oldest first: action, who, what (subject_id) and which college."""
    return fetch_mappings(
        "SELECT action, actor_label, subject_type, subject_id, organization FROM activity_log "
        "ORDER BY occurred_at, id"
    )
