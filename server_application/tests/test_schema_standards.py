"""Rules every table follows, checked on the models so a new table can't drift from them."""

from sqlalchemy import JSON
from sqlalchemy.dialects import postgresql

from app.models import Base

_POSTGRESQL = postgresql.dialect()


def test_every_json_column_is_jsonb_on_postgresql() -> None:
    """JSON columns use app/db/types.py: JsonDocument, so PostgreSQL stores them as JSONB
    (parsed, indexable, queryable)."""
    plain_json = [
        f"{table.name}.{column.name}"
        for table in Base.metadata.tables.values()
        for column in table.columns
        if isinstance(column.type, JSON)
        and column.type.compile(dialect=_POSTGRESQL).upper() != "JSONB"
    ]

    assert plain_json == []
