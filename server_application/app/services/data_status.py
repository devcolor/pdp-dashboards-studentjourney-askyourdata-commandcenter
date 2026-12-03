"""When the data was last updated, for "based on data last updated ..." on shared pages.

Data arrives on its own schedule: PDP files when the college loads them, its own files (tutoring)
when it uploads them. So it's the newer of the latest PDP load and the latest upload that loaded.
"""

from datetime import UTC, datetime

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.tables import existing_tables

# The data model's own record of each load (normalized-data-model), made by the pipeline.
_LOAD_RUN_TABLE = "load_run"
# The upload log (app/models/college_data.py).
_UPLOADS_TABLE = "data_uploads"


def _as_utc(moment: datetime | str | None) -> datetime | None:
    """load_run keeps UTC without a time zone; say so. SQLite hands it back as text."""
    if isinstance(moment, str):
        moment = datetime.fromisoformat(moment)
    if moment is None or moment.tzinfo is not None:
        return moment
    return moment.replace(tzinfo=UTC)


async def data_last_updated(session: AsyncSession) -> datetime | None:
    """The newer of the latest PDP load and the latest upload that loaded, or None before either."""
    tables = await existing_tables(session)
    queries = {
        _LOAD_RUN_TABLE: f"SELECT max(finished_at) FROM {_LOAD_RUN_TABLE}",
        _UPLOADS_TABLE: f"SELECT max(uploaded_at) FROM {_UPLOADS_TABLE} WHERE loaded",
    }
    moments = [await session.scalar(text(sql)) for table, sql in queries.items() if table in tables]
    known = [moment for moment in map(_as_utc, moments) if moment is not None]
    return max(known, default=None)
