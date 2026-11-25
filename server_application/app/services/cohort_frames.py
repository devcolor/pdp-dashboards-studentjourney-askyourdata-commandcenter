"""Loads the AR cohort records that match a dashboard's filters, as Polars frames.

The records are a view onto the normalized tables (app/mock_data/cohort_records.py).
"""

from typing import NamedTuple

import polars as pl
from sqlalchemy import Boolean, ColumnElement, Float, Integer, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.mock_data.cohort_records import cohort_records
from app.schemas.dashboard import DashboardFilters, FilterOptions


def _polars_type(column_type: object) -> type[pl.DataType]:
    if isinstance(column_type, Boolean):
        return pl.Boolean
    if isinstance(column_type, Integer):
        return pl.Int64
    if isinstance(column_type, Float):
        return pl.Float64
    return pl.String


# The record columns the dashboards use, with Polars types, so an empty result still has them.
FRAME_SCHEMA = {column.name: _polars_type(column.type) for column in cohort_records.columns}


def record_conditions(
    filters: DashboardFilters, *, ignore: frozenset[str] = frozenset()
) -> list[ColumnElement[bool]]:
    """The filters as conditions on the records, leaving out any filter named in `ignore`."""
    table = cohort_records
    return [
        table.c[field].is_(None) if value == "unknown" else table.c[field] == value
        for field, value in filters.model_dump(exclude_none=True).items()
        if field not in ignore
    ]


def _filter_value(value: object) -> str:
    """A record's value as its filter spells it: blanks are "unknown", booleans are lowercase."""
    if value is None:
        return "unknown"
    return str(value).lower() if isinstance(value, bool) else str(value)


async def load_filter_options(session: AsyncSession, organization: str) -> FilterOptions:
    """The values each filter has records for at this college, so it offers no empty choices.
    Sorted, so the answer is the same every time; the app orders the choices itself."""
    table = cohort_records
    options = {}
    for field in DashboardFilters.model_fields:
        if field != "organization":
            statement = (
                select(table.c[field])
                .where(table.c.organization == organization)
                .distinct()
                .order_by(table.c[field])
            )
            values = (await session.scalars(statement)).all()
            options[field] = [_filter_value(value) for value in values]
    return options


async def load_cohort_frame(
    session: AsyncSession, filters: DashboardFilters, *, ignore: frozenset[str] = frozenset()
) -> pl.DataFrame:
    """The records matching the filters, leaving out any filter named in `ignore`."""
    table = cohort_records
    statement = select(*(table.c[name] for name in FRAME_SCHEMA)).where(
        *record_conditions(filters, ignore=ignore)
    )
    rows = (await session.execute(statement)).mappings().all()
    return pl.DataFrame([dict(row) for row in rows], schema=FRAME_SCHEMA)


class DashboardFrames(NamedTuple):
    """A dashboard's three sets of records: as filtered, across every cohort year, every college."""

    frame: pl.DataFrame
    trend_frame: pl.DataFrame
    benchmark_frame: pl.DataFrame | None


async def load_dashboard_frames(
    session: AsyncSession, filters: DashboardFilters
) -> DashboardFrames:
    """One read for a dashboard: every college and cohort year with the other filters, split here.

    The trend ignores the cohort year, and the benchmark (only with a college chosen) ignores the
    college; both are slices of the one read, which is cheaper than reading the view three times.
    Neither filter takes "unknown", so a plain equality matches `record_conditions`.
    """
    broadest = await load_cohort_frame(
        session, filters, ignore=frozenset({"organization", "cohort_year"})
    )

    def in_college(frame: pl.DataFrame) -> pl.DataFrame:
        if filters.organization is None:
            return frame
        return frame.filter(pl.col("organization") == filters.organization)

    def in_year(frame: pl.DataFrame) -> pl.DataFrame:
        if filters.cohort_year is None:
            return frame
        return frame.filter(pl.col("cohort_year") == filters.cohort_year)

    trend_frame = in_college(broadest)
    return DashboardFrames(
        frame=in_year(trend_frame),
        trend_frame=trend_frame,
        benchmark_frame=in_year(broadest) if filters.organization else None,
    )
