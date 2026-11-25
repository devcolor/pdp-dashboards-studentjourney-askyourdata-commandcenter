"""Column types that work on PostgreSQL (the default) and on SQLite."""

from datetime import UTC, datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import JSON, DateTime
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.engine import Dialect
from sqlalchemy.types import TypeDecorator, TypeEngine


class Embedding(TypeDecorator[list[float]]):
    """A vector of floats: pgvector's `vector` on PostgreSQL, JSON on SQLite."""

    impl = JSON
    cache_ok = True
    # cosine_distance() and the other pgvector operators. Only used on PostgreSQL.
    comparator_factory = Vector.comparator_factory

    def __init__(self, dimensions: int) -> None:
        super().__init__()
        self.dimensions = dimensions

    def load_dialect_impl(self, dialect: Dialect) -> TypeEngine:
        if dialect.name == "postgresql":
            return dialect.type_descriptor(Vector(self.dimensions))
        return dialect.type_descriptor(JSON())


# A JSON document: JSONB on PostgreSQL (stored parsed, so it can be indexed and queried),
# JSON on SQLite.
JsonDocument = JSON().with_variant(JSONB(), "postgresql")


class UtcDateTime(TypeDecorator[datetime]):
    """A moment, always read back in UTC. PostgreSQL keeps the time zone; SQLite drops it, and a
    time without one reads as the viewer's local time in the browser, hours off."""

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_result_value(self, value: datetime | None, dialect: Dialect) -> datetime | None:
        if value is None or value.tzinfo is not None:
            return value
        return value.replace(tzinfo=UTC)
