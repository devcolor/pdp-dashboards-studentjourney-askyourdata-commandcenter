"""Runs an analyst's SQL against the read-only `analyst` schema, like a warehouse worksheet.

Read-only is enforced by the database, not just by checking the text:
- each query runs in a READ ONLY transaction that's always rolled back,
- as the `pdp_analyst` role, which can only read the views in the `analyst` schema (no raw tables,
  no pseudonymous student keys),
- with a statement timeout and a row limit.
The text checks below only give clearer errors for the common mistakes.
"""

import re
import time
from collections import Counter
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from decimal import Decimal
from typing import Any

from fastapi.encoders import jsonable_encoder
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

from app.core.service_errors import BadRequest
from app.mock_data.cohort_records import RecordsNotBuiltError, records_built
from app.schemas.sql_workspace import (
    SqlQueryResult,
    SqlResultColumn,
    SqlSchema,
    SqlSchemaColumn,
    SqlSchemaTable,
    SqlTableRows,
)
from app.services.dashboard_measures import SMALL_GROUP_SIZE
from app.services.uploads.datasets import college_of, find_college, find_dataset

ANALYST_ROLE = "pdp_analyst"
ANALYST_SCHEMA = "analyst"
ROW_LIMIT = 500
TIMEOUT_SECONDS = 5
# Rows per page in Analyst Workspace › Table Explorer.
PAGE_SIZE = 100

TABLE_DESCRIPTIONS = {
    "ar_cohort_records": (
        "One student per row, from the AR cohort file (synthetic). No student keys."
    ),
    "organizations": "The organizations, by code. Join on ar_cohort_records.organization.",
    "cohort_memberships": (
        "All the cohort file says, by student and cohort (synthetic). No ids or Pell."
    ),
    "course_enrollments": "One row per student per course per term (synthetic). No ids.",
    "student_attributes": (
        "Facts from enrichment files, such as on-campus housing (synthetic). No ids."
    ),
    "institution_events": "Events at each institution, such as closures and powwows (synthetic).",
    "term_enrollments": (
        "One row per student per fall or spring term, and whether they enrolled the next term "
        "(synthetic). No ids."
    ),
    "users": "The people at the college and their roles. Names and emails are masked.",
    "activity_log": "Who did what, and when. Names are masked.",
    "insights": "Questions analysts have answered, with their recipe and latest answer.",
    "insight_categories": "The topics insights are grouped under.",
    "data_uploads": "Every file a college uploaded, with its check report.",
    "shared_pages": "Dashboard pages shared by link, as they were on the day they were shared.",
    "access_links": "One-time invite and reset links: who they're for and when they expire.",
    "college_settings": "The college's AI settings: whether AI is on, and which models.",
    "documents": "Text documents Askme can search.",
}

# Columns an analyst can see exist but can't select: each view leaves them out. Password columns
# aren't listed at all (users.password_hash, users.password_set_at).
HIDDEN_COLUMNS = {
    "users": ("deactivation",),
    "access_links": ("token_hash",),
    "shared_pages": ("token",),
    "documents": ("embedding",),
    "data_uploads": ("stored_as",),
}

# Comments before the query: -- to the end of a line, or /* ... */. Analysts often start with one.
_LEADING_COMMENTS = re.compile(r"\A(?:\s*(?:--[^\n]*(?:\n|\Z)|/\*.*?\*/))+", re.DOTALL)
_READ_QUERY = re.compile(r"^\s*(select|with)\b", re.IGNORECASE)
_COUNT_COLUMN = re.compile(r"(^n$|count|students)", re.IGNORECASE)


class SqlWorkspaceError(BadRequest):
    """A query the workspace won't run, or the database refused; the message is for the analyst."""


def prepare_query(sql: str) -> str:
    """The query without comments before it or a trailing semicolon, or SqlWorkspaceError for a
    non-read query. Comments above the query are skipped, so its first word is the one checked."""
    query = _LEADING_COMMENTS.sub("", sql).strip().rstrip(";").strip()
    if ";" in query:
        raise SqlWorkspaceError("Run one statement at a time.")
    if not _READ_QUERY.match(query):
        raise SqlWorkspaceError("The workspace is read-only: start the query with SELECT or WITH.")
    return query


def _column_kind(values: list[Any]) -> str:
    present = [value for value in values if value is not None]
    if not present:
        return "empty"
    if all(isinstance(value, bool) for value in present):
        return "boolean"
    if all(isinstance(value, int | float | Decimal) for value in present):
        return "number"
    return "text"


def _format_number(value: float) -> str:
    return f"{value:,.0f}" if float(value).is_integer() or abs(value) >= 100 else f"{value:,.1f}"


def describe_column(name: str, kind: str, values: list[Any]) -> str | None:
    """A line about one column: a number's range and average, or text's most common value."""
    present = [value for value in values if value is not None]
    if not present:
        return None
    if kind == "number":
        numbers = [float(value) for value in present]
        low, high, average = min(numbers), max(numbers), sum(numbers) / len(numbers)
        if low == high:
            return f"{name} is {_format_number(low)} in every row."
        return (
            f"{name} ranges from {_format_number(low)} to {_format_number(high)}, "
            f"averaging {_format_number(average)}."
        )
    most_common, count = Counter(str(value) for value in present).most_common(1)[0]
    distinct = len(set(map(str, present)))
    if distinct == 1:
        return f"{name} is {most_common} in every row."
    if distinct == len(present):
        return f"{name} is different in every row ({distinct} values)."
    return (
        f"{name} has {distinct} different values; the most common is {most_common} ({count} rows)."
    )


def build_cautions(
    columns: list[SqlResultColumn], rows: list[list[Any]], truncated: bool
) -> list[str]:
    cautions = []
    if truncated:
        cautions.append(f"Showing the first {ROW_LIMIT} rows. Add a filter or GROUP BY to see all.")
    for index, column in enumerate(columns):
        if column.kind != "number" or not _COUNT_COLUMN.search(column.name):
            continue
        small = [
            row[index]
            for row in rows
            if row[index] is not None and 0 < row[index] < SMALL_GROUP_SIZE
        ]
        if small:
            cautions.append(
                f"{len(small)} rows have fewer than {SMALL_GROUP_SIZE} students in {column.name}; "
                "read those with care, and don't share them outside the college."
            )
    return cautions


def summarize(
    columns: list[SqlResultColumn], rows: list[list[Any]], truncated: bool
) -> tuple[str, list[str]]:
    row_word = "row" if len(rows) == 1 else "rows"
    more = "+" if truncated else ""
    column_word = "column" if len(columns) == 1 else "columns"
    summary = f"{len(rows):,}{more} {row_word} and {len(columns)} {column_word}."
    facts = [
        fact
        for index, column in enumerate(columns)
        if (fact := describe_column(column.name, column.kind, [row[index] for row in rows]))
    ]
    return summary, facts[:6]


@asynccontextmanager
async def _analyst_connection(engine: AsyncEngine) -> AsyncIterator[AsyncConnection]:
    """A connection that can only read, as the analyst role, in a transaction always rolled back."""
    async with engine.connect() as connection:
        transaction = await connection.begin()
        try:
            await connection.execute(text("SET TRANSACTION READ ONLY"))
            await connection.execute(text(f"SET LOCAL statement_timeout = '{TIMEOUT_SECONDS}s'"))
            await connection.execute(text(f"SET LOCAL ROLE {ANALYST_ROLE}"))
            await connection.execute(text(f"SET LOCAL search_path = {ANALYST_SCHEMA}"))
            yield connection
        except DBAPIError as error:
            # A typo shows the database's own message; missing records say how to build them.
            async with engine.connect() as check:
                if not await records_built(check):
                    raise RecordsNotBuiltError from error
            raise SqlWorkspaceError(_database_message(error)) from error
        finally:
            await transaction.rollback()


async def run_query(engine: AsyncEngine, sql: str) -> SqlQueryResult:
    query = prepare_query(sql)
    started = time.perf_counter()
    async with _analyst_connection(engine) as connection:
        # The ) on its own line, so a comment ending the query cannot swallow it.
        result = await connection.execute(
            text(f"SELECT * FROM ({query}\n) AS analyst_query LIMIT {ROW_LIMIT + 1}")
        )
        names = list(result.keys())
        fetched = [list(row) for row in result.fetchall()]
    elapsed_ms = round((time.perf_counter() - started) * 1000)

    truncated = len(fetched) > ROW_LIMIT
    rows = fetched[:ROW_LIMIT]
    columns = [
        SqlResultColumn(name=name, kind=_column_kind([row[index] for row in rows]))
        for index, name in enumerate(names)
    ]
    summary, facts = summarize(columns, rows, truncated)
    return SqlQueryResult(
        columns=columns,
        rows=jsonable_encoder(rows),
        row_count=len(rows),
        truncated=truncated,
        elapsed_ms=elapsed_ms,
        summary=summary,
        facts=facts,
        cautions=build_cautions(columns, rows, truncated),
    )


def _database_message(error: DBAPIError) -> str:
    """The database's own first line, saying what was wrong (a typo, a missing column, a write)."""
    message = str(error.orig).strip().splitlines()[0]
    message = re.sub(r"^<class '[^']+'>:\s*", "", message)
    if "canceling statement due to statement timeout" in message:
        return f"The query took longer than {TIMEOUT_SECONDS} seconds. Try a filter or a GROUP BY."
    return message


class UnknownCollegeError(SqlWorkspaceError):
    """A college code that isn't one of the simulated colleges."""

    status_code = 422


def _description(view: str) -> str:
    """A view's line in the schema: a college dataset's comes from its source.yaml, so it's written
    in one place; the PDP views have their own."""
    if view in TABLE_DESCRIPTIONS:
        return TABLE_DESCRIPTIONS[view]
    dataset = find_dataset(view)
    return dataset.description if dataset else ""


def _shown_to(view: str, college: str | None) -> bool:
    """Whether a college's list holds a view: its own and those of no one college. No college, all.
    This only narrows what's listed; a query may still name any view."""
    return college is None or college_of(view) in (None, college)


async def _with_hidden_columns(
    connection: AsyncConnection, columns_by_table: dict[str, list[SqlSchemaColumn]]
) -> None:
    """Adds each hidden column after its view's own columns, marked hidden.

    Only the name and type are read, from the table's definition, never its rows.
    """
    result = await connection.execute(
        text(
            "SELECT table_name, column_name, data_type, udt_name FROM information_schema.columns "
            "WHERE table_schema = 'public' AND table_name::text = ANY(:tables) "
            "ORDER BY table_name, ordinal_position"
        ),
        {"tables": list(HIDDEN_COLUMNS)},
    )
    for table_name, column_name, data_type, udt_name in result:
        if table_name in columns_by_table and column_name in HIDDEN_COLUMNS[table_name]:
            type_name = udt_name if data_type == "USER-DEFINED" else data_type
            columns_by_table[table_name].append(
                SqlSchemaColumn(name=column_name, type=type_name, hidden=True)
            )


async def read_schema(engine: AsyncEngine, college: str | None = None) -> SqlSchema:
    """The views an analyst can query, with their columns. Hidden columns are listed, marked.
    Given a college, only the views its analyst works with: its own datasets and the shared ones,
    not another college's."""
    if college is not None and find_college(college) is None:
        raise UnknownCollegeError(f"Unknown college '{college}'.")
    async with engine.connect() as connection:
        result = await connection.execute(
            text(
                "SELECT table_name, column_name, data_type FROM information_schema.columns "
                "WHERE table_schema = :schema ORDER BY table_name, ordinal_position"
            ),
            {"schema": ANALYST_SCHEMA},
        )
        columns_by_table: dict[str, list[SqlSchemaColumn]] = {}
        for table_name, column_name, data_type in result:
            columns_by_table.setdefault(table_name, []).append(
                SqlSchemaColumn(name=column_name, type=data_type)
            )
        await _with_hidden_columns(connection, columns_by_table)
    return SqlSchema(
        tables=[
            SqlSchemaTable(name=name, description=_description(name), columns=columns)
            for name, columns in columns_by_table.items()
            if _shown_to(name, college)
        ],
        row_limit=ROW_LIMIT,
        timeout_seconds=TIMEOUT_SECONDS,
    )


class UnknownTableError(SqlWorkspaceError):
    """A table name that isn't one of the analyst's views."""

    status_code = 404


def _quote(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


async def browse_table(
    engine: AsyncEngine,
    name: str,
    page: int = 1,
    sort: str | None = None,
    descending: bool = False,
    college: str | None = None,
) -> SqlTableRows:
    """One page of an analyst view's rows, as stored, for Analyst Workspace › Table Explorer.

    Only a view the analyst role can read: the name and sort column must be in its schema, so no
    text from the request reaches the SQL unchecked, and it runs as that role, read-only. Given a
    college, only a view in that college's list.
    """
    schema = await read_schema(engine, college)
    table = next((t for t in schema.tables if t.name == name), None)
    if table is None:
        raise UnknownTableError(f"{name} isn't a table an analyst can read.")
    # A hidden column is in the listing but not in the view: it shows no value, and can't be sorted.
    column_names = [column.name for column in table.columns if not column.hidden]
    if sort is not None and sort not in column_names:
        raise SqlWorkspaceError(f"{name} has no column {sort}.")
    sort = sort or column_names[0]
    selected = ", ".join(
        f"NULL AS {_quote(column.name)}" if column.hidden else _quote(column.name)
        for column in table.columns
    )
    order = _quote(sort) + (" DESC" if descending else "") + " NULLS LAST"
    page = max(page, 1)
    relation = f"{ANALYST_SCHEMA}.{_quote(name)}"
    async with _analyst_connection(engine) as connection:
        total = (await connection.execute(text(f"SELECT count(*) FROM {relation}"))).scalar_one()
        result = await connection.execute(
            text(
                f"SELECT {selected} FROM {relation} ORDER BY {order} "
                f"LIMIT {PAGE_SIZE} OFFSET {(page - 1) * PAGE_SIZE}"
            )
        )
        rows = [list(row) for row in result.fetchall()]
    return SqlTableRows(
        table=name,
        description=table.description,
        columns=table.columns,
        rows=jsonable_encoder(rows),
        total_rows=total,
        page=page,
        page_count=max(1, -(-total // PAGE_SIZE)),
        page_size=PAGE_SIZE,
        sort=sort,
        descending=descending,
    )
