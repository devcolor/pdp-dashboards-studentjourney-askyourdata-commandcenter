"""Write a chart's SQL from its spec, run it as the analyst, and shape the rows for drawing.

The only place chart SQL is written: Chart Studio and insights both come here, so the same choices
always give the same numbers, and every chart leaves out groups under the minimum. The SQL is built
from catalog pieces only (app/services/chart_catalog.py), never from text a person sends.
"""

from typing import Any

from sqlalchemy.ext.asyncio import AsyncEngine

from app.core.service_errors import BadRequest
from app.schemas.chart import ChartPoint, ChartResult, ChartSpec
from app.services.chart_catalog import (
    CHART_KINDS,
    COLLEGES,
    GROUPINGS,
    INTENTS,
    MAX_LINES,
    MAX_SERIES,
    MEASURES,
    MIN_GROUP_SIZE,
    ChartKind,
    Grouping,
    Measure,
)
from app.services.sql_workspace import run_query


class ChartSpecError(BadRequest):
    """A spec the server won't build; the message is for the analyst."""


def _measures(spec: ChartSpec) -> list[Measure]:
    return [MEASURES[measure_id] for measure_id in spec.measures]


def _grouping(grouping_id: str | None) -> Grouping | None:
    return GROUPINGS.get(grouping_id) if grouping_id else None


def check_spec(spec: ChartSpec, *, allow_retired: bool = False) -> None:
    """Refuse ids the catalog doesn't have, or (for a new chart) has retired."""
    for measure_id in spec.measures:
        measure = MEASURES.get(measure_id)
        if measure is None:
            raise ChartSpecError(f"There's no measure {measure_id!r}.")
        if measure.retired and not allow_retired:
            raise ChartSpecError(f"{measure.label} is retired: pick another measure.")
    for grouping_id in (spec.across, spec.split_by):
        grouping = GROUPINGS.get(grouping_id) if grouping_id else None
        if grouping_id and grouping is None:
            raise ChartSpecError(f"There's no grouping {grouping_id!r}.")
        if grouping and grouping.retired and not allow_retired:
            raise ChartSpecError(f"{grouping.label} is retired: pick another grouping.")
    if spec.split_by == spec.across:
        raise ChartSpecError("A chart can't run across and split by the same grouping.")
    kinds = {measure.kind for measure in _measures(spec)}
    if len(spec.measures) > 1 and kinds != {"rate"}:
        raise ChartSpecError(
            "Counts and shares are charted on their own, not beside other measures."
        )
    if spec.split_by and len(spec.measures) > 1:
        raise ChartSpecError("With a split, a chart shows one measure.")


def is_split(spec: ChartSpec) -> bool:
    return spec.split_by is not None


def unit_of(spec: ChartSpec) -> str:
    """Percent for rates and shares; a count of students otherwise."""
    return "students" if any(m.kind == "count" for m in _measures(spec)) else "%"


def _guarded(measure: Measure, share_within: str = "") -> str:
    """A measure's value, or nothing when fewer than the minimum students are behind it."""
    if measure.kind == "share":
        value = f"round(100.0 * count(*) / sum(count(*)) OVER ({share_within}))"
    else:
        value = measure.rate
    return f"CASE WHEN {measure.base} >= {MIN_GROUP_SIZE} THEN {value} END"


def sql_text(value: str) -> str:
    """A SQL string literal, quotes doubled."""
    return "'" + value.replace("'", "''") + "'"


def build_query(spec: ChartSpec, college: str) -> str:
    """The read-only query: one row per point, as x, series, value, and the students behind it."""
    if college not in COLLEGES:
        raise ChartSpecError(f"There's no college {college!r}.")
    across = GROUPINGS[spec.across]
    where = f"WHERE organization = {sql_text(college)}\n  AND {across.value} IS NOT NULL"
    if is_split(spec):
        split = GROUPINGS[spec.split_by or ""]
        value = _guarded(_measures(spec)[0], f"PARTITION BY {across.value}")
        return f"""SELECT {across.value} AS x,
       {split.value} AS series,
       {value} AS value,
       count(*) AS students
FROM ar_cohort_records
{where}
GROUP BY 1, 2
ORDER BY 1, 2;"""
    columns = ",\n         ".join(
        f"{_guarded(measure)} AS m{index}" for index, measure in enumerate(_measures(spec))
    )
    lines = ", ".join(
        f"({index}, {sql_text(measure.label)}, m{index})"
        for index, measure in enumerate(_measures(spec))
    )
    return f"""SELECT x, line.series, line.value, students
FROM (
  SELECT {across.value} AS x,
         {columns},
         count(*) AS students
  FROM ar_cohort_records
  {where}
  GROUP BY 1
) AS by_x
CROSS JOIN LATERAL (VALUES {lines}) AS line(position, series, value)
ORDER BY x, line.position;"""


def _number(value: Any) -> float | None:
    return None if value is None else float(value)


def shape_rows(
    spec: ChartSpec, rows: list[dict[str, Any]]
) -> tuple[list[str], list[ChartPoint], list[str]]:
    """The series shown, their points, and the split groups left out. A split shows its largest
    MAX_SERIES groups, so the colors go to the groups with the most students."""
    if is_split(spec):
        sizes: dict[str, float] = {}
        for row in rows:
            sizes[str(row["series"])] = sizes.get(str(row["series"]), 0) + float(row["students"])
        ranked = sorted(sizes, key=lambda group: -sizes[group])
        shown, left_out = ranked[:MAX_SERIES], ranked[MAX_SERIES:]
    else:
        shown, left_out = [measure.label for measure in _measures(spec)], []
    points = [
        ChartPoint(x=str(row["x"]), series=str(row["series"]), value=_number(row["value"]))
        for row in rows
        if str(row["series"]) in shown
    ]
    return shown, points, left_out


def _fits(kind: ChartKind, spec: ChartSpec) -> bool:
    series_count = MAX_SERIES if is_split(spec) else len(spec.measures)
    first = _measures(spec)[0]
    is_time = GROUPINGS[spec.across].is_time
    match kind:
        case "line":
            return is_time and series_count <= MAX_LINES
        case "columns":  # columns share one 0 to 100 scale
            return unit_of(spec) == "%"
        case "stacked":  # each bar is a whole, split into its groups' shares
            return is_split(spec) and first.kind == "share"
        case "bars":
            return series_count == 1
        case "pie":
            return (
                series_count == 1
                and not is_split(spec)
                and not is_time
                and first.kind in ("share", "count")
            )


def available_kinds(spec: ChartSpec) -> list[ChartKind]:
    """The chart kinds that fit, best first: the intent's own order, or every kind that fits."""
    order: tuple[ChartKind, ...] = INTENTS[spec.intent][2] if spec.intent else tuple(CHART_KINDS)
    return [kind for kind in order if _fits(kind, spec)]


def chart_kind(spec: ChartSpec) -> ChartKind:
    """The kind picked, if it still fits; otherwise the recommended one."""
    kinds = available_kinds(spec)
    if spec.kind in kinds:
        return spec.kind  # type: ignore[return-value]
    return kinds[0] if kinds else "columns"


def chart_title(spec: ChartSpec, college: str) -> str:
    """'Retention and Persistence by cohort year, split by gender, at Example College A'."""
    names = [measure.label for measure in _measures(spec)]
    what = names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"
    across = f" by {GROUPINGS[spec.across].label.lower()}"
    split = f", split by {GROUPINGS[spec.split_by].label.lower()}" if spec.split_by else ""
    return f"{what}{across}{split}, at {COLLEGES[college]}"


async def fetch_rows(engine: AsyncEngine, sql: str) -> list[dict[str, Any]]:
    """Run read-only SQL as the analyst; each row as a dict by column name."""
    result = await run_query(engine, sql)
    names = [column.name for column in result.columns]
    return [dict(zip(names, row, strict=True)) for row in result.rows]


def _notes(spec: ChartSpec) -> list[str]:
    """Grouping notes, then each measure's definition."""
    groupings = [_grouping(spec.across), _grouping(spec.split_by)]
    return [g.note for g in groupings if g and g.note] + [
        f"{m.label}: {m.definition}" for m in _measures(spec)
    ]


def _fields(spec: ChartSpec) -> list[str]:
    groupings = [_grouping(spec.across), _grouping(spec.split_by)]
    return [g.label for g in groupings if g] + [m.label for m in _measures(spec)]


async def run_chart(
    engine: AsyncEngine, spec: ChartSpec, college: str, *, allow_retired: bool = False
) -> ChartResult:
    """Check the spec, write its SQL, run it as the analyst, and shape what comes back."""
    check_spec(spec, allow_retired=allow_retired)
    sql = build_query(spec, college)
    series, points, left_out = shape_rows(spec, await fetch_rows(engine, sql))
    return ChartResult(
        title=chart_title(spec, college),
        kind=chart_kind(spec),
        available_kinds=available_kinds(spec),
        unit="students" if unit_of(spec) == "students" else "%",
        x_label=GROUPINGS[spec.across].label,
        series=series,
        rows=points,
        left_out_groups=left_out,
        hidden_count=sum(point.value is None for point in points),
        sql=sql,
        notes=_notes(spec),
        fields=_fields(spec),
    )
