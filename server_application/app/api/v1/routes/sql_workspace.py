from fastapi import APIRouter, Depends, HTTPException, status

from app.api.dependencies import require
from app.core.access import Permission
from app.core.config import settings
from app.db.session import engine
from app.schemas.sql_workspace import SqlQuery, SqlQueryResult, SqlSchema, SqlTableRows
from app.services import sql_workspace as service

# SQL Playground and Table Explorer: for those who query the data (Analysts and SuperAdmins).
router = APIRouter(
    prefix="/sql",
    tags=["Analyst Workspace"],
    dependencies=[Depends(require(Permission.QUERY_DATA))],
)


def _require_postgresql() -> None:
    if settings.database_engine != "postgresql":
        raise HTTPException(
            status.HTTP_501_NOT_IMPLEMENTED, "The Analyst Workspace needs PostgreSQL, not SQLite."
        )


@router.get("/schema", responses={422: {"description": "Unknown college"}})
async def get_schema(college: str | None = None) -> SqlSchema:
    """The read-only views an analyst can query, with their columns. Given a college code (from
    `/uploads/options`), only that college's own views and the shared ones."""
    _require_postgresql()
    return await service.read_schema(engine, college)


@router.post(
    "/query", responses={400: {"description": "Not a read query, or the database refused it"}}
)
async def run_query(payload: SqlQuery) -> SqlQueryResult:
    """Run one read-only query and get the rows back, with a top-line summary."""
    _require_postgresql()
    return await service.run_query(engine, payload.sql)


@router.get(
    "/tables/{name}/rows",
    responses={
        400: {"description": "No such column to sort by"},
        404: {"description": "Not a table an analyst can read, or not in the college's list"},
        422: {"description": "Unknown college"},
    },
)
async def browse_table(
    name: str,
    page: int = 1,
    sort: str | None = None,
    descending: bool = False,
    college: str | None = None,
) -> SqlTableRows:
    """One page of a table's rows as stored, read-only, for Analyst Workspace › Table Explorer.
    Given a college code, only a table in that college's list."""
    _require_postgresql()
    return await service.browse_table(engine, name, page, sort, descending, college)
