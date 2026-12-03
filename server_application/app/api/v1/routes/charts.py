"""Chart Studio and the Insight Builder: what a chart can show, and a chart built and run."""

from fastapi import APIRouter, Depends, HTTPException, status

from app.api.dependencies import require
from app.core.access import Permission
from app.core.config import settings
from app.db.session import engine
from app.schemas.chart import (
    ChartKindOption,
    ChartOptions,
    ChartQuery,
    ChartResult,
    CollegeOption,
    GroupingOption,
    IntentOption,
    MeasureOption,
)
from app.services import chart_catalog as catalog
from app.services import charts as service

router = APIRouter(prefix="/charts", tags=["Analyst Workspace"])


@router.get("/options")
async def chart_options() -> ChartOptions:
    """The measures, groupings, colleges and chart kinds a chart can use now."""
    return ChartOptions(
        measures=[
            MeasureOption(id=m.id, label=m.label, definition=m.definition, kind=m.kind)
            for m in catalog.MEASURES.values()
            if not m.retired
        ],
        groupings=[
            GroupingOption(id=g.id, label=g.label, is_time=g.is_time, note=g.note)
            for g in catalog.GROUPINGS.values()
            if not g.retired
        ],
        colleges=[CollegeOption(id=code, label=label) for code, label in catalog.COLLEGES.items()],  # type: ignore[arg-type]
        chart_kinds=[
            ChartKindOption(id=kind, label=label, good_for=good_for)
            for kind, (label, good_for) in catalog.CHART_KINDS.items()
        ],
        intents=[
            IntentOption(id=intent, label=label, example=example, kinds=list(kinds))
            for intent, (label, example, kinds) in catalog.INTENTS.items()
        ],
        min_group_size=catalog.MIN_GROUP_SIZE,
        max_series=catalog.MAX_SERIES,
        max_pie_slices=catalog.MAX_PIE_SLICES,
    )


# Chart Studio's: for those who query the data. /charts/options stays open: every chart, Ask's
# too, reads its field names from it.
@router.post(
    "/query",
    responses={400: {"description": "A spec the server won't build"}},
    dependencies=[Depends(require(Permission.QUERY_DATA))],
)
async def run_chart(payload: ChartQuery) -> ChartResult:
    """Write the chart's SQL from its spec, run it read-only, and return its rows to draw."""
    if settings.database_engine != "postgresql":
        raise HTTPException(status.HTTP_501_NOT_IMPLEMENTED, "Charts need PostgreSQL, not SQLite.")
    return await service.run_chart(engine, payload.spec, payload.college)
