"""Insights: questions an analyst (or, later, the AI) has answered, which Askme answers from.

An insight's `definition` is its recipe: the question, the SQL that answers it, its chart and up to
three bullet templates. Its `answer` is that recipe run on the latest data, kept so Askme needn't
run it each time (app/services/insights.py). Neither ever holds a student's row: the SQL runs as
the analyst role, which can only read the analyst views.
"""

import uuid
from typing import Any

from sqlalchemy import CheckConstraint, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.db.types import JsonDocument

INSIGHT_STATUSES = ("draft", "published", "retired")
INSIGHT_SOURCES = ("analyst", "ai")


def _one_of(column: str, values: tuple[str, ...]) -> CheckConstraint:
    allowed = ", ".join(f"'{value}'" for value in values)
    return CheckConstraint(f"{column} IN ({allowed})", name=column)


class InsightCategory(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A topic insights are grouped under, such as "Gateway Courses"."""

    __tablename__ = "insight_categories"

    name: Mapped[str] = mapped_column(String(80), unique=True)
    # Where it's listed: lowest first.
    sort_order: Mapped[int]
    # Who made or last changed it: plain text until sign-in.
    created_by: Mapped[str] = mapped_column(String(120))
    updated_by: Mapped[str] = mapped_column(String(120))


class Insight(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """One answered question: its recipe (`definition`) and its latest result (`answer`)."""

    __tablename__ = "insights"
    __table_args__ = (_one_of("status", INSIGHT_STATUSES), _one_of("source", INSIGHT_SOURCES))

    category_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("insight_categories.id"))
    # draft: being written; published: Askme answers from it; retired: kept, but not used.
    status: Mapped[str] = mapped_column(String(16))
    # Who wrote it: an analyst, or the AI (checked before it's published).
    source: Mapped[str] = mapped_column(String(16))
    # InsightDefinition: question, title, keywords, bullets, and a strategy or a query.
    definition: Mapped[dict[str, Any]] = mapped_column(JsonDocument)
    # {college: InsightAnswer}, each college's latest answer; empty until it's first asked.
    answer: Mapped[dict[str, Any] | None] = mapped_column(JsonDocument)
    # Where it's listed in its category: lowest first.
    sort_order: Mapped[int]
    created_by: Mapped[str] = mapped_column(String(120))
    updated_by: Mapped[str] = mapped_column(String(120))

    category: Mapped[InsightCategory] = relationship(lazy="joined")
