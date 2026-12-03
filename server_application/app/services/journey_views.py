"""What Student Journey's college-data views share: Activities (activities_view.py), Class
attendance and grades (attendance_view.py) and Orientation experience (orientation_view.py). Each
joins one college's own upload to PDP and reads it as a polars frame of students, filtered as the
records view is."""

import polars as pl

from app.schemas.dashboard import DashboardFilters, ProgressItem
from app.services.dashboard_measures import NO_VALUE, format_percent

# The records view's filter columns, as each view's frame holds them.
FILTER_SCHEMA = {
    "cohort_year": pl.Int64,
    "cohort_term": pl.String,
    "enrollment_type": pl.String,
    "enrollment_intensity": pl.String,
    "gender": pl.String,
    "race_ethnicity": pl.String,
    "age_group": pl.String,
    "first_generation": pl.Boolean,
    "course_modality": pl.String,
}
FILTER_COLUMNS = tuple(FILTER_SCHEMA)


def in_cohort_year(frame: pl.DataFrame, filters: DashboardFilters) -> pl.DataFrame:
    """The frame's students in the chosen cohort year, or all of them when none is chosen."""
    if filters.cohort_year is None:
        return frame
    return frame.filter(pl.col("cohort_year") == filters.cohort_year)


def matches(filters: DashboardFilters) -> list[pl.Expr]:
    """The page's filters on the frame, as the records view applies them: "unknown" is blank. The
    cohort year is left to `in_cohort_year`."""
    return [
        pl.col(field).is_null() if value == "unknown" else pl.col(field) == value
        for field, value in filters.model_dump(exclude_none=True).items()
        if field not in ("organization", "cohort_year")
    ]


def share(count: int, of: int) -> float | None:
    return count / of * 100 if of else None


def rounded(value: float | None) -> float | None:
    return None if value is None else round(value)


def retention(group: pl.DataFrame) -> float | None:
    """Retention among the students whose retention is known: blank while none is."""
    known = group["retained"].drop_nulls()
    return share(int(known.sum()), known.len())


def retention_known(group: pl.DataFrame) -> int:
    """The students retention() counts: those whose retention is known."""
    return group["retained"].drop_nulls().len()


def plural(count: int, one: str, many: str) -> str:
    return f"{count:,} {one if count == 1 else many}"


def meter(label: str, value: float | None, student_count: int) -> ProgressItem:
    return ProgressItem(
        label=label,
        value=0 if value is None else round(value, 1),
        display=NO_VALUE if value is None else format_percent(value),
        student_count=student_count,
    )


# Why a group's retention column doesn't show, for the note above a chart with no captions.
NOBODY = "nobody"
UNKNOWN = "unknown"
NONE = "none"
WHY_NO_COLUMN = {
    NOBODY: "no student in these filters is in that group",
    UNKNOWN: "whether those students came back is not known yet",
    NONE: "none of those students came back (0%)",
}


def why_no_column(group: pl.DataFrame) -> str | None:
    """Why a group's retention column doesn't show, or None when it does."""
    if group.is_empty():
        return NOBODY
    rate = retention(group)
    if rate is None:
        return UNKNOWN
    return NONE if round(rate) == 0 else None


def no_column_note(title: str, names: list[str], why: str) -> str:
    """The note that a chart has no column for these groups, and why (`WHY_NO_COLUMN`)."""
    return f'"{title}" has no column for {"; ".join(names)}: {WHY_NO_COLUMN[why]}.'
