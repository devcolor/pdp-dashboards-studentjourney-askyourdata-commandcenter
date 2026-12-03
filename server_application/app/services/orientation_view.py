"""Student Journey's "Orientation experience": Example College A's orientation survey,
joined to PDP.

The survey is given once, when a new cohort comes in, and new cohorts are taken to come in only in
fall. So the students counted are the college's fall entrants in the chosen cohorts: each answered
or didn't ("no survey"), and none is counted twice. Their cohort, gender and other details come from
PDP through the student ID, never from the survey; retention is PDP's, blank while not yet known.
The page's filters, gender among them, narrow who is counted; no chart splits by any of them.

The join happens here, on the server, and only counts and shares leave it: no student ID, no free
text. Every group shows however small: Student Journey has no less-than-10 rule.
"""

import polars as pl
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.service_errors import BadRequest
from app.mock_data.cohort_records import cohort_records_view_sql
from app.schemas.dashboard import (
    BarsPanel,
    BreakdownItem,
    ChartSeries,
    ColumnsPanel,
    DashboardFilters,
    DashboardPanel,
    DashboardStat,
    TrendPanel,
)
from app.services import journey_views as journey
from app.services.dashboard_measures import NO_VALUE, Measure, format_percent, trend_points
from app.services.orientation_settings import OrientationSettings

TABLE = "example_a_orientation_survey"
COLLEGE = "EXAMPLE_A"
RATINGS = {
    "orientation_experience": "Orientation experience",
    "information_valuable": "Information valuable",
}
NO_SURVEY = "No survey"
RATINGS_TITLE = "How do students rate orientation?"
RATING_RETENTION_TITLE = "Do students who rate orientation higher come back more?"
NO_SURVEY_DATA = (
    "No orientation survey for these students yet. Upload example_a_orientation_survey in Analyst "
    "Workspace › Data Uploads, and these charts fill in."
)
NOT_THIS_COLLEGE = (
    "This view is Example College A's orientation survey. Choose Example College A to see it."
)
FRAME_SCHEMA = {
    **journey.FILTER_SCHEMA,
    "retained": pl.Boolean,
    "answered": pl.Boolean,
    "orientation_experience": pl.Int64,
    "information_valuable": pl.Int64,
    "resources_used": pl.String,
    "met_faculty_advisor": pl.String,
}


def _query() -> str:
    """Every student of the college with their survey row, if any: who they are stays in here."""
    return (
        f"WITH r AS ({cohort_records_view_sql(has_tutoring=False, with_student=True)}) "
        f"SELECT {', '.join(f'r.{column}' for column in journey.FILTER_COLUMNS)}, "
        "r.retention_reported AS retained, (o.student_id IS NOT NULL) AS answered, "
        "o.orientation_experience, o.information_valuable, o.resources_used, "
        "o.met_faculty_advisor "
        f"FROM r LEFT JOIN {TABLE} o "
        "ON o.student_id = r.student_id AND o.institution_id = r.institution_id "
        "WHERE r.organization = :organization"
    )


async def load_orientation_frame(session: AsyncSession, filters: DashboardFilters) -> pl.DataFrame:
    """One row per fall entrant matching the filters, in every cohort year, so the lines can show
    each: their details, retention, and answers. `in_cohort_year` narrows it to the chosen year."""
    if not filters.organization:
        raise BadRequest("Choose a college: Student Journey shows one college's data at a time.")
    result = await session.execute(text(_query()), {"organization": filters.organization})
    frame = pl.DataFrame([dict(row) for row in result.mappings()], schema=FRAME_SCHEMA)
    return frame.filter(pl.col("cohort_term") == "Fall", *journey.matches(filters))


# --- What the charts show


def _answered(frame: pl.DataFrame, column: str) -> pl.DataFrame:
    return frame.filter(pl.col("answered") & pl.col(column).is_not_null())


def _said_advisor(answer: str) -> pl.Expr:
    return pl.col("answered") & (pl.col("met_faculty_advisor") == answer)


def _advisor_answer(answer: str) -> Measure:
    return lambda cohort: journey.retention(cohort.filter(_said_advisor(answer)))


def _retention_by_advisor(trend: pl.DataFrame) -> TrendPanel:
    return TrendPanel(
        title="Do students who say they've met their advisor come back the next fall?",
        x_key="cohort",
        series=[
            ChartSeries(key="say_yes", label="Say yes"),
            ChartSeries(key="say_no", label="Say no", dashed=True),
        ],
        **trend_points(
            trend,
            {
                "say_yes": _advisor_answer("Y"),
                "say_no": _advisor_answer("N"),
            },
            # Retention counts the students whose next fall is known.
            within={
                "say_yes": _said_advisor("Y") & pl.col("retained").is_not_null(),
                "say_no": _said_advisor("N") & pl.col("retained").is_not_null(),
            },
        ),
        wide=True,
    )


def _ratings(frame: pl.DataFrame, settings: OrientationSettings) -> ColumnsPanel:
    """The share of the students who gave each rating that fall in each band."""
    rows, counts = [], []
    for band in settings.bands:
        row: dict[str, str | float | None] = {"band": band.label}
        count: dict[str, int] = {}
        for rating in RATINGS:
            answers = _answered(frame, rating)
            in_band = answers.filter(pl.col(rating).is_between(band.lowest, band.highest))
            row[rating] = journey.rounded(journey.share(in_band.height, answers.height))
            count[rating] = in_band.height
        rows.append(row)
        counts.append(count)
    return ColumnsPanel(
        title=RATINGS_TITLE,
        x_key="band",
        series=[ChartSeries(key=key, label=label) for key, label in RATINGS.items()],
        rows=rows,
        student_counts=counts,
    )


def _retention_by_rating(frame: pl.DataFrame, settings: OrientationSettings) -> ColumnsPanel:
    """Retention in each band of each rating, then for the students with no survey."""
    rows, counts = [], []
    for band in settings.bands:
        row: dict[str, str | float | None] = {"band": band.label}
        count: dict[str, int] = {}
        for rating in RATINGS:
            in_band = _answered(frame, rating).filter(
                pl.col(rating).is_between(band.lowest, band.highest)
            )
            row[rating] = journey.rounded(journey.retention(in_band))
            count[rating] = journey.retention_known(in_band)
        rows.append(row)
        counts.append(count)
    no_survey_students = frame.filter(~pl.col("answered"))
    no_survey = journey.rounded(journey.retention(no_survey_students))
    rows.append({"band": NO_SURVEY, **{rating: no_survey for rating in RATINGS}})
    counts.append({rating: journey.retention_known(no_survey_students) for rating in RATINGS})
    return ColumnsPanel(
        title=RATING_RETENTION_TITLE,
        x_key="band",
        series=[ChartSeries(key=key, label=label) for key, label in RATINGS.items()],
        rows=rows,
        student_counts=counts,
    )


def _resources(frame: pl.DataFrame, settings: OrientationSettings) -> BarsPanel:
    """Bars, largest first: eleven names are too long to sit side by side as columns. The longest
    bar fills the width, so small shares still read apart; each bar shows its percent."""
    answers = _answered(frame, "resources_used")
    chosen = answers["resources_used"].str.split(";").explode()
    counts = dict(chosen.value_counts().iter_rows()) if answers.height else {}
    values = [*settings.resource_labels, *sorted(set(counts) - set(settings.resource_labels))]
    items = [
        BreakdownItem(
            label=settings.resource_label(value),
            value=share or 0,
            display=format_percent(share),
            # The students who chose it: a resource two of them chose is a group of two.
            student_count=counts.get(value, 0),
        )
        for value in values
        for share in [journey.share(counts.get(value, 0), answers.height)]
    ]
    items.sort(key=lambda item: -item.value)  # a stable sort keeps ties in the settings' order
    return BarsPanel(
        title="Which resources do students say they would use?",
        items=items,
        max_value=(items[0].value if items else 0) or 100,
        wide=True,
    )


def _answering(trend: pl.DataFrame) -> TrendPanel:
    def said_yes(cohort: pl.DataFrame) -> float | None:
        advisor = _answered(cohort, "met_faculty_advisor")
        return journey.share(
            advisor.filter(pl.col("met_faculty_advisor") == "Y").height, advisor.height
        )

    return TrendPanel(
        title="How many fall entrants answer the survey, and say they've met their advisor?",
        x_key="cohort",
        series=[
            ChartSeries(key="answered", label="Answered the survey"),
            ChartSeries(key="met_advisor", label="Say they've met their advisor", dashed=True),
        ],
        **trend_points(
            trend,
            {
                "answered": lambda cohort: journey.share(
                    cohort.filter(pl.col("answered")).height, cohort.height
                ),
                "met_advisor": said_yes,
            },
            within={
                "met_advisor": pl.col("answered") & pl.col("met_faculty_advisor").is_not_null(),
            },
        ),
        wide=True,
    )


def _stat(label: str, count: int, of: int, detail: str) -> DashboardStat:
    """A share, or a dash when nobody answered, so an empty survey shows no numbers."""
    share = journey.share(count, of)
    return DashboardStat(
        value=NO_VALUE if share is None else format_percent(share),
        label=label,
        detail=f"{count} of {of} {detail}",
        # The detail names both numbers, so the smaller is the group it says most about.
        student_count=min(count, of),
    )


def orientation_stats(
    frame: pl.DataFrame, settings: OrientationSettings, organization: str | None
) -> list[DashboardStat]:
    """The four tiles. Another college's students aren't this survey's: every tile is a dash."""
    answered = frame.filter(pl.col("answered"))
    top = settings.bands[-1]
    rated = _answered(frame, "orientation_experience")
    rated_top = rated.filter(pl.col("orientation_experience").is_between(top.lowest, top.highest))
    advisor = _answered(frame, "met_faculty_advisor")
    entrants = DashboardStat(
        value=f"{frame.height:,}",
        label="Fall entrants",
        detail="in these cohorts",
        student_count=frame.height,
    )
    if organization != COLLEGE:
        entrants = DashboardStat(
            value=NO_VALUE, label="Fall entrants", detail="Example College A only"
        )
    if organization != COLLEGE or not answered.height:
        labels = (
            "Answered the survey",
            f"Rated orientation {top.label}",
            "Say they've met their advisor",
        )
        return [
            entrants,
            *(
                DashboardStat(
                    value=NO_VALUE,
                    label=label,
                    detail="Example College A only" if organization != COLLEGE else "no survey yet",
                )
                for label in labels
            ),
        ]
    return [
        entrants,
        _stat("Answered the survey", answered.height, frame.height, "fall entrants"),
        _stat(f"Rated orientation {top.label}", rated_top.height, rated.height, "who rated it"),
        _stat(
            "Say they've met their advisor",
            advisor.filter(pl.col("met_faculty_advisor") == "Y").height,
            advisor.height,
            "who answered",
        ),
    ]


def orientation_panels(
    frame: pl.DataFrame,
    trend: pl.DataFrame,
    settings: OrientationSettings,
    organization: str | None,
) -> list[DashboardPanel]:
    """The five charts, in reading order, with no captions. The lines show every cohort (`trend`);
    the others, the chosen ones (`frame`). With no survey rows, or another college chosen, they hold
    no numbers and say why."""
    panels: list[TrendPanel | ColumnsPanel | BarsPanel] = [
        _retention_by_advisor(trend),
        _ratings(frame, settings),
        _retention_by_rating(frame, settings),
        _resources(frame, settings),
        _answering(trend),
    ]
    if organization != COLLEGE:
        lead = NOT_THIS_COLLEGE
    elif not trend["answered"].any():
        lead = NO_SURVEY_DATA
    else:
        lead = None
    for panel in panels if lead else []:
        if isinstance(panel, BarsPanel):
            panel.items = []
        else:
            panel.rows = []
            if isinstance(panel, ColumnsPanel | TrendPanel):
                panel.student_counts = []
        panel.empty_message = lead  # no numbers
    return list(panels)


def orientation_notes(
    frame: pl.DataFrame, settings: OrientationSettings, organization: str | None
) -> list[str]:
    """Why a column doesn't show in the two rating charts: nobody in that group, retention not
    known yet, or a share of 0%, which draws no column. Shown above the charts, which have no
    captions."""
    if organization != COLLEGE or not frame["answered"].any():
        return []
    chosen, came_back = [], {why: [] for why in journey.WHY_NO_COLUMN}
    for band in settings.bands:
        for rating, label in RATINGS.items():
            answers = _answered(frame, rating)
            in_band = answers.filter(pl.col(rating).is_between(band.lowest, band.highest))
            name = f"{label}, {band.label}"
            if answers.height and in_band.is_empty():
                chosen.append(name)
            if why := journey.why_no_column(in_band):
                came_back[why].append(name)
    no_survey = frame.filter(~pl.col("answered"))
    if why := journey.why_no_column(no_survey):
        came_back[why].append(NO_SURVEY)
    notes = []
    if chosen:
        notes.append(
            f'"{RATINGS_TITLE}" has no column for {"; ".join(chosen)}: no student in these '
            "filters gave that rating."
        )
    for why, names in came_back.items():
        if names:
            notes.append(journey.no_column_note(RATING_RETENTION_TITLE, names, why))
    return notes
