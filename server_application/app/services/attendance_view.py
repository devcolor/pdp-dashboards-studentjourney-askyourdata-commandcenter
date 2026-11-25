"""Student Journey's "Class attendance and grades": Example College A's class attendance,
joined to PDP.

What's counted is a class: one student in one course in one term. Its attendance comes from the
college's upload, its grade from PDP's course records. The two meet on the student, the course's
prefix and number, the academic year and the term, with the term compared ignoring case. The
section never takes part: the college's sections and PDP's needn't agree. A student is taken to take
a course at most once a term; two sections of one course in one term would count as two classes.

A class's attendance rate is its meetings Present out of its meetings Present or Absent; any other
status is ignored. Two stretches of the term, from the settings file, are measured the same way: a
meeting's place in the term is its date's share of the way from the class's first meeting to its
last.

The meters and charts need both a grade and attendance, so these classes are left out of them and
named in a note instead: attendance with no PDP course record, a PDP course record with no
attendance, a class with no pass or fail grade, and every class in the latest term in the
attendance upload, which is still running.

The join happens here, on the server, and only counts and shares leave it: no student ID, course,
section, instructor or date. Every group shows however small: Student Journey has no less-than-10
rule.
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
)
from app.services import journey_views as journey
from app.services.attendance_settings import AttendanceSettings, TermWindow, attendance_settings

TABLE = "example_a_class_attendance"
COLLEGE = "EXAMPLE_A"

PASSED = "passed"
DID_NOT_PASS = "did not pass"
NO_GRADE = "no grade"
# Grades that are neither a number nor P: F fails; W (withdrew) and I (incomplete) didn't pass.
NOT_PASSING_LETTERS = frozenset({"F", "W", "I"})

# Why a class is left out of the meters and charts, in the order a class is checked for them.
STILL_RUNNING = "still running"
NO_COURSE_RECORD = "no course record"
NO_ATTENDANCE = "no attendance"
UNGRADED = "no grade"

MEASURE_TITLE = "Attendance and pass rates"
WHOLE_TERM_TITLE = "How do pass rates go with attendance over the whole term?"
FIRST_WINDOW_TITLE = "How do pass rates go with attendance in the first third of the term?"
RECOVERY_TITLE = (
    "After a poor start, do students who attend well in the middle of the term pass more?"
)
GOOD_GOOD = "Good start, good middle"
GOOD_POOR = "Good start, poor middle"
POOR_GOOD = "Poor start, good middle"
POOR_POOR = "Poor start, poor middle"

NO_ATTENDANCE_DATA = (
    "No class attendance for these students yet. Upload example_a_class_attendance in Analyst "
    "Workspace › Data Uploads, and these charts fill in."
)
NOT_THIS_COLLEGE = (
    "This view is Example College A's class attendance. Choose Example College A to see it."
)

_RATES_SCHEMA = {
    "whole_term": pl.Float64,
    "first_window": pl.Float64,
    "middle_window": pl.Float64,
}
# What the query gives: the grade and how the class matched are turned into the frame's outcome and
# left_out columns, then dropped.
_QUERY_SCHEMA = {
    "student_number": pl.Int64,
    **journey.FILTER_SCHEMA,
    "grade": pl.String,
    "has_course_record": pl.Boolean,
    "has_attendance": pl.Boolean,
    "still_running": pl.Boolean,
    **_RATES_SCHEMA,
}
FRAME_SCHEMA = {
    "student_number": pl.Int64,
    **journey.FILTER_SCHEMA,
    "outcome": pl.String,
    "left_out": pl.String,
    **_RATES_SCHEMA,
}

_CLASS = ("student_id", "course_prefix", "course_number", "academic_year", "academic_term")
# The terms of a year in the order they're taught, so the latest term is found as text.
_TERM_ORDER = (
    "CASE upper({0}) WHEN 'FALL' THEN '1' WHEN 'WINTER' THEN '2' WHEN 'SPRING' THEN '3' "
    "WHEN 'SUMMER' THEN '4' ELSE '0' END"
)


def _term_key(year: str, term: str) -> str:
    """A text that sorts terms in time order: "2024-25:3" is spring 2025."""
    return f"({year} || ':' || {_TERM_ORDER.format(term)})"


def _day_number(column: str, dialect: str) -> str:
    """A date as a count of days, so two can be subtracted on PostgreSQL and on SQLite alike."""
    if dialect == "postgresql":
        return f"({column} - DATE '2000-01-01')"
    return f"julianday({column})"


def _in_window(name: str, window: TermWindow) -> str:
    """Whether a meeting falls in a stretch of the term: from its start up to its end, the end
    included only when it's the term's last day."""
    if window.end >= 100:
        return f"place >= :{name}_start"
    return f"place >= :{name}_start AND place < :{name}_end"


def _window_rate(name: str, window: TermWindow) -> str:
    inside = _in_window(name, window)
    return (
        f"CAST(1.0 * sum(CASE WHEN {inside} THEN present ELSE 0 END) "
        f"/ NULLIF(sum(CASE WHEN {inside} THEN 1 ELSE 0 END), 0) AS FLOAT) AS {name}"
    )


def _query(dialect: str, settings: AttendanceSettings) -> str:
    """Every class of the college's students, matched or not, one row each. Who the student is,
    the course and the dates stay in here; the student leaves as a number for this request only."""
    keys = ", ".join(_CLASS)
    same_class = " AND ".join(f"k.{key} = a.{key}" for key in _CLASS)
    student_columns = ", ".join(f"c.{column}" for column in journey.FILTER_COLUMNS)
    year_started = "CAST(substr(a.academic_year, 1, 4) AS INTEGER)"
    return f"""
WITH r AS ({cohort_records_view_sql(has_tutoring=False, with_student=True)}),
chosen AS (SELECT * FROM r WHERE r.organization = :organization),
meetings AS (
  SELECT m.student_id, m.course_prefix, m.course_number, m.academic_year,
    upper(m.academic_term) AS academic_term,
    {_day_number("m.class_date", dialect)} AS day,
    CASE WHEN m.attendance_status = 'Present' THEN 1 ELSE 0 END AS present
  FROM {TABLE} m
  WHERE m.institution_id = :institution_id AND m.attendance_status IN ('Present', 'Absent')
),
spans AS (
  SELECT {keys}, min(day) AS first_day, max(day) AS last_day FROM meetings GROUP BY {keys}
),
placed AS (
  SELECT m.*,
    COALESCE(100.0 * (m.day - s.first_day) / NULLIF(s.last_day - s.first_day, 0), 0) AS place
  FROM meetings m
  JOIN spans s ON {" AND ".join(f"s.{key} = m.{key}" for key in _CLASS)}
),
attended AS (
  SELECT {keys},
    CAST(1.0 * sum(present) / count(*) AS FLOAT) AS whole_term,
    {_window_rate("first_window", settings.first_window)},
    {_window_rate("middle_window", settings.middle_window)}
  FROM placed GROUP BY {keys}
),
latest AS (SELECT max({_term_key("academic_year", "academic_term")}) AS term FROM meetings),
taken AS (
  SELECT {student_columns}, c.student_id, e.grade, co.course_prefix, co.course_number,
    t.academic_year, upper(t.academic_term) AS academic_term
  FROM chosen c
  JOIN course_enrollment e
    ON e.student_id = c.student_id AND CAST(substr(e.cohort, 1, 4) AS INTEGER) = c.cohort_year
  JOIN course co ON co.course_id = e.course_id
  JOIN term t ON t.term_id = e.term_id
),
classes AS (
  SELECT {", ".join(f"k.{column}" for column in journey.FILTER_COLUMNS)}, k.student_id, k.grade,
    k.academic_year, k.academic_term, 1 AS has_course_record,
    CASE WHEN a.student_id IS NULL THEN 0 ELSE 1 END AS has_attendance,
    a.whole_term, a.first_window, a.middle_window
  FROM taken k LEFT JOIN attended a ON {same_class}
  UNION ALL
  -- Attendance with no course record counts in the student's cohort that began most recently
  -- before the class, or their first if none did.
  SELECT {student_columns}, a.student_id, NULL, a.academic_year, a.academic_term, 0, 1,
    a.whole_term, a.first_window, a.middle_window
  FROM attended a
  JOIN chosen c ON c.student_id = a.student_id AND c.cohort_year = COALESCE(
    (SELECT max(o.cohort_year) FROM chosen o
      WHERE o.student_id = a.student_id AND o.cohort_year <= {year_started}),
    (SELECT min(o.cohort_year) FROM chosen o WHERE o.student_id = a.student_id))
  WHERE NOT EXISTS (SELECT 1 FROM taken k WHERE {same_class})
)
SELECT DENSE_RANK() OVER (ORDER BY student_id) AS student_number,
  {", ".join(journey.FILTER_COLUMNS)}, grade, has_course_record, has_attendance,
  CASE WHEN {_term_key("academic_year", "academic_term")} = (SELECT term FROM latest)
    THEN 1 ELSE 0 END AS still_running,
  whole_term, first_window, middle_window
FROM classes"""


def outcome_of(grade: str | None, pass_mark: float) -> str:
    """Passed, didn't pass, or no grade, from a PDP grade: a number at or above the pass mark, or
    P, passes; a number below it, F, W or I doesn't; anything else (A for audit, M, O, a blank)
    is no grade."""
    value = (grade or "").strip().upper()
    if value == "P":
        return PASSED
    if value in NOT_PASSING_LETTERS:
        return DID_NOT_PASS
    try:
        number = float(value)
    except ValueError:
        return NO_GRADE
    return PASSED if number >= pass_mark else DID_NOT_PASS


def _left_out() -> pl.Expr:
    """Why a class is out of the meters and charts, or blank when it's in them."""
    return (
        pl.when(pl.col("still_running"))
        .then(pl.lit(STILL_RUNNING))
        .when(~pl.col("has_course_record"))
        .then(pl.lit(NO_COURSE_RECORD))
        .when(~pl.col("has_attendance"))
        .then(pl.lit(NO_ATTENDANCE))
        .when(pl.col("outcome") == NO_GRADE)
        .then(pl.lit(UNGRADED))
        .otherwise(pl.lit(None, dtype=pl.String))
    )


async def load_attendance_frame(session: AsyncSession, filters: DashboardFilters) -> pl.DataFrame:
    """One row per class of the students matching the filters, in every cohort year: the student's
    number for this request, their details, the class's outcome, why it's left out if it is, and
    its attendance rates (0 to 1) over the whole term and the two stretches of it."""
    if not filters.organization:
        raise BadRequest("Choose a college: Student Journey shows one college's data at a time.")
    settings = attendance_settings()
    windows = {"first_window": settings.first_window, "middle_window": settings.middle_window}
    result = await session.execute(
        text(_query(session.get_bind().dialect.name, settings)),
        {
            "organization": filters.organization,
            "institution_id": INSTITUTION_IDS.get(filters.organization, -1),
            **{f"{name}_start": window.start for name, window in windows.items()},
            **{f"{name}_end": window.end for name, window in windows.items()},
        },
    )
    rows = [dict(row) for row in result.mappings()]
    found = pl.DataFrame(rows, schema=_QUERY_SCHEMA, strict=False)
    outcomes = {
        grade: outcome_of(grade, settings.pass_mark)
        for grade in found["grade"].drop_nulls().unique()
    }
    return (
        found.filter(*journey.matches(filters))
        .with_columns(
            pl.col("grade")
            .replace_strict(outcomes, default=NO_GRADE, return_dtype=pl.String)
            .alias("outcome"),
            pl.col("still_running").fill_null(False),
        )
        .with_columns(_left_out().alias("left_out"))
        .select(list(FRAME_SCHEMA))
    )


# --- What the meters and charts show


def _counted(frame: pl.DataFrame) -> pl.DataFrame:
    return frame.filter(pl.col("left_out").is_null())


def _good(column: str, settings: AttendanceSettings) -> pl.Expr:
    """A stretch of the term with good attendance; rounded first, so 0.8 * 100 is 80."""
    return (pl.col(column) * 100).round(9) >= settings.good_attendance


def _pass_rate(classes: pl.DataFrame) -> float | None:
    return journey.share(classes.filter(pl.col("outcome") == PASSED).height, classes.height)


def _mean_percent(classes: pl.DataFrame, column: str) -> float | None:
    rates = classes[column].drop_nulls()
    return None if rates.is_empty() else float(rates.mean()) * 100  # type: ignore[arg-type]


def _starts(classes: pl.DataFrame, settings: AttendanceSettings) -> dict[str, pl.DataFrame]:
    """The classes with both stretches measured, in four groups by how each stretch went."""
    both = classes.filter(
        pl.col("first_window").is_not_null() & pl.col("middle_window").is_not_null()
    )
    start, middle = _good("first_window", settings), _good("middle_window", settings)
    return {
        GOOD_GOOD: both.filter(start & middle),
        GOOD_POOR: both.filter(start & ~middle),
        POOR_GOOD: both.filter(~start & middle),
        POOR_POOR: both.filter(~start & ~middle),
    }


def _meters(classes: pl.DataFrame, settings: AttendanceSettings) -> ProgressPanel:
    """Six meters read as a story: how much students attend and pass, how they start, and whether
    coming back after a poor start goes with passing. No targets, by choice."""
    started = classes.filter(pl.col("first_window").is_not_null())
    starts = _starts(classes, settings)
    poor_starts = starts[POOR_GOOD].height + starts[POOR_POOR].height
    poor_start_students = pl.concat([starts[POOR_GOOD], starts[POOR_POOR]])
    return ProgressPanel(
        title=MEASURE_TITLE,
        items=[
            journey.meter(
                "Average attendance",
                _mean_percent(classes, "whole_term"),
                _students_in(classes.filter(pl.col("whole_term").is_not_null())),
            ),
            journey.meter("Classes passed", _pass_rate(classes), _students_in(classes)),
            journey.meter(
                "Attendance in the first third",
                _mean_percent(classes, "first_window"),
                _students_in(started),
            ),
            journey.meter(
                "Classes off to a poor start",
                journey.share(
                    started.filter(~_good("first_window", settings)).height, started.height
                ),
                _students_in(started),
            ),
            journey.meter(
                "Poor starts that recovered",
                journey.share(starts[POOR_GOOD].height, poor_starts),
                _students_in(poor_start_students),
            ),
            journey.meter(
                "Passed after recovering",
                _pass_rate(starts[POOR_GOOD]),
                _students_in(starts[POOR_GOOD]),
            ),
        ],
        wide=True,
        show_target_line=False,
    )


def _students_in(classes: pl.DataFrame) -> int:
    """Students, not classes: a meter or a column counts each student once."""
    return classes["student_number"].n_unique()


def _column(label: str, classes: pl.DataFrame) -> dict[str, str | float | None]:
    """A column's pass rate, with how many classes and students it counts for its tooltip."""
    rate = _pass_rate(classes)
    students = _students_in(classes)
    return {
        "group": label,
        "pass_rate": None if rate is None else round(rate),
        "classes": classes.height,
        "students": students,
        "detail": (
            f"{journey.plural(classes.height, 'class', 'classes')}, "
            f"{journey.plural(students, 'student', 'students')}"
        ),
    }


def _pass_rates(title: str, rows: list[dict[str, str | float | None]], wide: bool) -> ColumnsPanel:
    return ColumnsPanel(
        title=title,
        x_key="group",
        series=[ChartSeries(key="pass_rate", label="Classes passed")],
        rows=rows,
        student_counts=[{"pass_rate": int(row["students"] or 0)} for row in rows],
        detail_key="detail",
        wide=wide,
    )


def _by_band(classes: pl.DataFrame, column: str, settings: AttendanceSettings) -> list[dict]:
    """A column per attendance band from the settings file, in its order, empty ones included."""
    measured = classes.filter(pl.col(column).is_not_null())
    bands = pl.Series([settings.band_of(rate) for rate in measured[column]], dtype=pl.String)
    return [_column(band, measured.filter(bands == band)) for band in settings.band_labels]


def attendance_panels(
    frame: pl.DataFrame, settings: AttendanceSettings, organization: str | None
) -> list[DashboardPanel]:
    """The meters, then the three charts, with no captions. With no attendance for these students,
    or another college chosen, they hold no numbers and say why."""
    classes = _counted(frame)
    panels: list[ProgressPanel | ColumnsPanel] = [
        _meters(classes, settings),
        _pass_rates(WHOLE_TERM_TITLE, _by_band(classes, "whole_term", settings), wide=False),
        _pass_rates(FIRST_WINDOW_TITLE, _by_band(classes, "first_window", settings), wide=False),
        _pass_rates(
            RECOVERY_TITLE,
            [_column(label, group) for label, group in _starts(classes, settings).items()],
            wide=True,
        ),
    ]
    if organization != COLLEGE:
        lead = NOT_THIS_COLLEGE
    elif not _has_attendance(frame):
        lead = NO_ATTENDANCE_DATA
    else:
        lead = None
    for panel in panels if lead else []:
        if isinstance(panel, ProgressPanel):
            panel.items = []
        else:
            panel.rows = []
            panel.student_counts = []
        panel.empty_message = lead  # no numbers
    return list(panels)


def _has_attendance(frame: pl.DataFrame) -> bool:
    """Whether any class of these students has attendance, counted or not."""
    return (
        frame.filter(pl.col("left_out").is_null() | (pl.col("left_out") != NO_ATTENDANCE)).height
        > 0
    )


def attendance_notes(frame: pl.DataFrame, organization: str | None) -> list[str]:
    """Which classes the meters and charts leave out, and why, when any are. Shown above the
    charts, which have no captions."""
    if organization != COLLEGE or not _has_attendance(frame):
        return []
    counts = dict(frame["left_out"].drop_nulls().value_counts().iter_rows())
    reasons = [
        (STILL_RUNNING, "in the latest term of the attendance upload, still running"),
        (NO_COURSE_RECORD, "with attendance but no PDP course record"),
        (NO_ATTENDANCE, "with a PDP course record but no attendance"),
        (UNGRADED, "with no pass or fail grade, such as an audit or a blank"),
    ]
    parts = [
        f"{journey.plural(counts[reason], 'class', 'classes')} {why}"
        for reason, why in reasons
        if counts.get(reason)
    ]
    if not parts:
        return []
    return [
        "Left out of the meters and charts, which need both attendance and a grade: "
        f"{'; '.join(parts)}."
    ]
