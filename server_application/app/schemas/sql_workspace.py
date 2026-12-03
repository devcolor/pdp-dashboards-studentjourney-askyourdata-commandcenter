"""The SQL workspace: an analyst's read-only query in, a table and a top-line summary out."""

from typing import Any

from pydantic import BaseModel, Field


class SqlQuery(BaseModel):
    sql: str = Field(min_length=1, max_length=10_000)


class SqlResultColumn(BaseModel):
    name: str
    kind: str = Field(description='"number", "text", "boolean" or "empty".')


class SqlQueryResult(BaseModel):
    columns: list[SqlResultColumn]
    rows: list[list[Any]]
    row_count: int
    truncated: bool = Field(description="More rows matched than the row limit returns.")
    elapsed_ms: int
    summary: str = Field(description="One sentence about the result.")
    facts: list[str] = Field(description="A line per column: its range or its most common value.")
    cautions: list[str]


class SqlSchemaColumn(BaseModel):
    name: str
    type: str
    hidden: bool = Field(
        default=False,
        description="Listed so analysts know it exists, but not in the view: it can't be selected.",
    )


class SqlSchemaTable(BaseModel):
    name: str
    description: str
    columns: list[SqlSchemaColumn]


class SqlSchema(BaseModel):
    tables: list[SqlSchemaTable]
    row_limit: int
    timeout_seconds: int


class SqlTableRows(BaseModel):
    """One page of an analyst view's rows as stored, for Analyst Workspace › Table Explorer."""

    table: str
    description: str
    columns: list[SqlSchemaColumn]
    rows: list[list[Any]]
    total_rows: int
    page: int
    page_count: int
    page_size: int
    sort: str
    descending: bool
