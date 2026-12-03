"""Student Journey's "Activities": Example College B's activities and clubs, joined to PDP.

What's counted is a student: every one of the college's students in the chosen cohorts, whatever
term they entered in and however they enrolled, once each, with activities or with none. A student's
activities are their rows in the event attendance upload with the category ACTIVITY (career
activities among them; career prep is another view's) held in the cohort's first academic year, so
they come before the fall that retention looks at. Retention is PDP's, blank while not yet known.
The page's filters narrow who is counted; no chart splits by any of them.

The join happens here, on the server, and only counts and shares leave it: no student ID, event
name or date. Every group shows however small: Student Journey has no less-than-10 rule.
"""

import polars as pl
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.service_errors import BadRequest
from app.mock_data.cohort_records import INSTITUTION_IDS, cohort_records_view_sql
from app.schemas.dashboard import (
    ChartSeries,
    ColumnsPanel,
    DashboardFilters,
    DashboardPanel,
    ProgressPanel,
    TrendPanel,
)
from app.services import journey_views as journey
from app.services.activity_settings import ActivitySettings, CountBand, activity_settings

TABLE = "example_b_event_attendance"
COLLEGE = "EXAMPLE_B"
CATEGORY = "ACTIVITY"

MEASURE_TITLE = "First-year activity participation and retention"
BANDS_TITLE = (
    "How did retention compare by the number of activities students attended in their first year?"
)
TYPES_TITLE = "Which types of activities did first-year students attend?"
TYPE_RETENTION_TITLE = "How did retention compare for students who attended each type of activity?"
TREND_TITLE = "How has first-year activity participation changed across cohorts?"

NO_ACTIVITY_DATA = (
    "No activities for these students yet. Upload example_b_event_attendance in Analyst "
    "Workspace › Data Uploads, and these charts fill in."
)
NOT_THIS_COLLEGE = (
    "This view is Example College B's activities. Choose Example College B to see it."
)


def type_column(activity_type: str) -> str:
    """The frame's yes or no for one activity type: "at_club" for CLUB."""
    return f"at_{activity_type.lower()}"


def _type_schema(settings: ActivitySettings) -> dict[str, type[pl.DataType]]:
    return {type_column(kind): pl.Int64 for kind in settings.type_labels}


def _query_schema(settings: ActivitySettings) -> dict[str, type[pl.DataType]]:
    """What the query gives, one row per student in a cohort. The last two columns are the same on
    every row: the college's activity rows in the upload, and those for students PDP doesn't have,
    for the note above the charts. The type columns become yes or no in the frame."""
    return {
        **journey.FILTER_SCHEMA,
        "retained": pl.Boolean,
        "activities": pl.Int64,
        **_type_schema(settings),
        "activity_rows": pl.Int64,
        "rows_not_in_pdp": pl.Int64,
    }


def _query(settings: ActivitySettings) -> str:
    """Every student of the college in every cohort, with their first-year activities rolled up:
    who they are, the events and the dates stay in here."""
    types = ",\n    ".join(
        f"max(CASE WHEN e.event_type = '{kind}' THEN 1 ELSE 0 END) AS {type_column(kind)}"
        for kind in settings.type_labels
    )
    type_columns = ", ".join(
        f"COALESCE(a.{type_column(kind)}, 0) AS {type_column(kind)}"
        for kind in settings.type_labels
    )
    return f"""
WITH r AS ({cohort_records_view_sql(has_tutoring=False, with_student=True)}),
chosen AS (SELECT * FROM r WHERE r.organization = :organization),
held AS (
  SELECT * FROM {TABLE} e
  WHERE e.institution_id = :institution_id AND e.event_category = '{CATEGORY}'
),
per_year AS (
  -- "2023-24" is the first academic year of the cohort that started in fall 2023.
  SELECT e.student_id, e.institution_id,
    CAST(substr(e.academic_year, 1, 4) AS INTEGER) AS year_started,
    count(*) AS activities,
    {types}
  FROM held e
  GROUP BY e.student_id, e.institution_id, e.academic_year
)
SELECT {", ".join(f"c.{column}" for column in journey.FILTER_COLUMNS)},
  c.retention_reported AS retained,
  COALESCE(a.activities, 0) AS activities,
  {type_columns},
  (SELECT count(*) FROM held) AS activity_rows,
  (SELECT count(*) FROM held h
    WHERE NOT EXISTS (SELECT 1 FROM chosen o WHERE o.student_id = h.student_id))
    AS rows_not_in_pdp
FROM chosen c
LEFT JOIN per_year a
  ON a.student_id = c.student_id AND a.institution_id = c.institution_id
  AND a.year_started = c.cohort_year"""


async def load_activities_frame(session: AsyncSession, filters: DashboardFilters) -> pl.DataFrame:
    """One row per student matching the filters, in every cohort year, so the lines can show each:
    their details, retention, first-year activity count and a yes or no per activity type.
    `in_cohort_year` narrows it to the chosen year."""
    if not filters.organization:
        raise BadRequest("Choose a college: Student Journey shows one college's data at a time.")
    settings = activity_settings()
    result = await session.execute(
        text(_query(settings)),
        {
            "organization": filters.organization,
            "institution_id": INSTITUTION_IDS.get(filters.organization, -1),
        },
    )
    found = pl.DataFrame(
        [dict(row) for row in result.mappings()], schema=_query_schema(settings), strict=False
    )
    return found.filter(*journey.matches(filters)).with_columns(
        pl.col(column) > 0 for column in _type_schema(settings)
    )


# --- What the meters and charts show


def _students(count: int) -> str:
    return journey.plural(count, "student", "students")


def _in_band(band: CountBand) -> pl.Expr:
    within = pl.col("activities") >= band.lowest
    return within if band.highest is None else within & (pl.col("activities") <= band.highest)


def enough_band(settings: ActivitySettings) -> CountBand:
    """The band "enough" activities starts at: the second band of students with any, or the last
    band if there are fewer. With the shipped bands, 3–5."""
    with_any = [band for band in settings.bands if band.lowest > 0]
    return with_any[1] if len(with_any) > 1 else settings.bands[-1]


def _took_part(frame: pl.DataFrame) -> pl.DataFrame:
    return frame.filter(pl.col("activities") > 0)


def _at_enough(frame: pl.DataFrame, settings: ActivitySettings) -> pl.DataFrame:
    return frame.filter(pl.col("activities") >= enough_band(settings).lowest)


def _enough_label(settings: ActivitySettings) -> str:
    return f"Attended {enough_band(settings).lowest} or more activities"


def _meters(frame: pl.DataFrame, settings: ActivitySettings) -> ProgressPanel:
    """Four meters: how far activities reach, how many reach enough, and retention with and
    without any. No targets, by choice."""
    attended, did_not_attend = _took_part(frame), frame.filter(pl.col("activities") == 0)
    return ProgressPanel(
        title=MEASURE_TITLE,
        items=[
            journey.meter(
                "Attended at least one activity",
                journey.share(_took_part(frame).height, frame.height),
                frame.height,
            ),
            journey.meter(
                _enough_label(settings),
                journey.share(_at_enough(frame, settings).height, frame.height),
                frame.height,
            ),
            journey.meter(
                "Retention, students who attended",
                journey.retention(attended),
                journey.retention_known(attended),
            ),
            journey.meter(
                "Retention, students who did not attend",
                journey.retention(did_not_attend),
                journey.retention_known(did_not_attend),
            ),
        ],
        wide=True,
        show_target_line=False,
    )


def _by_band(frame: pl.DataFrame, settings: ActivitySettings) -> ColumnsPanel:
    """Retention for each band of first-year activity counts, in the settings file's order."""
    rows: list[dict[str, str | float | None]] = []
    counts: list[dict[str, int]] = []
    for band in settings.bands:
        group = frame.filter(_in_band(band))
        counts.append({"retained": journey.retention_known(group)})
        rows.append(
            {
                "band": band.label,
                "retained": journey.rounded(journey.retention(group)),
                "students": group.height,
                "detail": _students(group.height),
            }
        )
    return ColumnsPanel(
        title=BANDS_TITLE,
        x_key="band",
        series=[ChartSeries(key="retained", label="Retained to the following fall")],
        rows=rows,
        student_counts=counts,
        detail_key="detail",
        wide=True,
    )


def _by_type(frame: pl.DataFrame, settings: ActivitySettings) -> ColumnsPanel:
    """For each type, the share of students at one or more of it: a student at two types counts
    in both, so the shares can add up past 100%."""
    rows: list[dict[str, str | float | None]] = []
    for kind, label in settings.type_labels.items():
        at = frame.filter(pl.col(type_column(kind))).height
        rows.append(
            {
                "type": label,
                "attended": journey.rounded(journey.share(at, frame.height)),
                "students": at,
                "detail": _students(at),
            }
        )
    return ColumnsPanel(
        title=TYPES_TITLE,
        x_key="type",
        series=[ChartSeries(key="attended", label="Attended at least one")],
        rows=rows,
        student_counts=[{"attended": int(row["students"] or 0)} for row in rows],
        detail_key="detail",
    )


def _retention_by_type(frame: pl.DataFrame, settings: ActivitySettings) -> ColumnsPanel:
    """For each type, retention of students at one or more of it, beside students at none of it."""
    rows: list[dict[str, str | float | None]] = []
    counts: list[dict[str, int]] = []
    for kind, label in settings.type_labels.items():
        at = frame.filter(pl.col(type_column(kind)))
        not_at = frame.filter(~pl.col(type_column(kind)))
        counts.append(
            {"at": journey.retention_known(at), "not_at": journey.retention_known(not_at)}
        )
        rows.append(
            {
                "type": label,
                "at": journey.rounded(journey.retention(at)),
                "not_at": journey.rounded(journey.retention(not_at)),
                "students_at": at.height,
                "students_not_at": not_at.height,
                "detail": f"{_students(at.height)} attended, {not_at.height:,} did not",
            }
        )
    return ColumnsPanel(
        title=TYPE_RETENTION_TITLE,
        x_key="type",
        series=[
            ChartSeries(key="at", label="Attended this type"),
            ChartSeries(key="not_at", label="Did not attend this type"),
        ],
        rows=rows,
        student_counts=counts,
        detail_key="detail",
    )


def _trend(trend: pl.DataFrame, settings: ActivitySettings) -> TrendPanel:
    """Every cohort, whichever cohort year is chosen."""
    rows: list[dict[str, str | float | None]] = []
    counts: list[dict[str, int]] = []
    for year in sorted(trend["cohort_year"].unique()):
        cohort = trend.filter(pl.col("cohort_year") == year)
        # Both are shares of the whole cohort.
        counts.append({"took_part": cohort.height, "enough": cohort.height})
        rows.append(
            {
                "cohort": str(year),
                "took_part": journey.rounded(
                    journey.share(_took_part(cohort).height, cohort.height)
                ),
                "enough": journey.rounded(
                    journey.share(_at_enough(cohort, settings).height, cohort.height)
                ),
            }
        )
    return TrendPanel(
        title=TREND_TITLE,
        x_key="cohort",
        series=[
            ChartSeries(key="took_part", label="Attended at least one activity"),
            ChartSeries(key="enough", label=_enough_label(settings), dashed=True),
        ],
        rows=rows,
        student_counts=counts,
        wide=True,
    )


def _has_activities(frame: pl.DataFrame) -> bool:
    """Whether the college has uploaded any activity rows, counted or not."""
    return not frame.is_empty() and int(frame["activity_rows"][0]) > 0


def activities_panels(
    frame: pl.DataFrame,
    trend: pl.DataFrame,
    settings: ActivitySettings,
    organization: str | None,
) -> list[DashboardPanel]:
    """The meters, then the four charts, with no captions. The lines show every cohort (`trend`);
    the rest, the chosen ones (`frame`). With no activities uploaded, or another college chosen,
    they hold no numbers and say why."""
    panels: list[ProgressPanel | ColumnsPanel | TrendPanel] = [
        _meters(frame, settings),
        _by_band(frame, settings),
        _by_type(frame, settings),
        _retention_by_type(frame, settings),
        _trend(trend, settings),
    ]
    if organization != COLLEGE:
        lead = NOT_THIS_COLLEGE
    elif not _has_activities(trend):
        lead = NO_ACTIVITY_DATA
    else:
        lead = None
    for panel in panels if lead else []:
        if isinstance(panel, ProgressPanel):
            panel.items = []
        else:
            panel.rows = []
            if isinstance(panel, ColumnsPanel | TrendPanel):
                panel.student_counts = []
        panel.empty_message = lead  # no numbers
    return list(panels)


def activities_notes(
    frame: pl.DataFrame, trend: pl.DataFrame, settings: ActivitySettings, organization: str | None
) -> list[str]:
    """Activity rows for students PDP doesn't have, and why a column doesn't show: nobody in the
    group, retention not known yet, or a share of 0%, which draws no column. Shown above the
    charts, which have no captions."""
    if organization != COLLEGE or not _has_activities(trend):
        return []
    notes = []
    if not_in_pdp := int(trend["rows_not_in_pdp"][0]):
        notes.append(
            f"{journey.plural(not_in_pdp, 'activity row is', 'activity rows are')} for students "
            "not in Example College B's PDP records, so not counted."
        )
    missing: dict[str, list[str]] = {why: [] for why in journey.WHY_NO_COLUMN}
    for band in settings.bands:
        if why := journey.why_no_column(frame.filter(_in_band(band))):
            missing[why].append(band.label)
    for why, names in missing.items():
        if names:
            notes.append(journey.no_column_note(BANDS_TITLE, names, why))
    unattended = [
        label
        for kind, label in settings.type_labels.items()
        if not frame.is_empty() and not frame[type_column(kind)].any()
    ]
    if unattended:
        notes.append(
            f'"{TYPES_TITLE}" has no column for {"; ".join(unattended)}: no student in these '
            "filters attended one (0%)."
        )
    by_type: dict[str, list[str]] = {why: [] for why in journey.WHY_NO_COLUMN}
    for kind, label in settings.type_labels.items():
        at = frame.filter(pl.col(type_column(kind)))
        not_at = frame.filter(~pl.col(type_column(kind)))
        for group, name in ((at, f"{label}, attended"), (not_at, f"{label}, did not attend")):
            if why := journey.why_no_column(group):
                by_type[why].append(name)
    for why, names in by_type.items():
        if names:
            notes.append(journey.no_column_note(TYPE_RETENTION_TITLE, names, why))
    return notes
