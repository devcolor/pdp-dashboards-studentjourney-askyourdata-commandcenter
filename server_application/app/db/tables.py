"""What's in the database right now, for code that must cope with a table not existing yet."""

from sqlalchemy import inspect
from sqlalchemy.ext.asyncio import AsyncSession


async def existing_tables(session: AsyncSession) -> set[str]:
    """The names of the tables in the database's default schema."""
    connection = await session.connection()
    return set(
        await connection.run_sync(
            lambda sync_connection: inspect(sync_connection).get_table_names()
        )
    )
