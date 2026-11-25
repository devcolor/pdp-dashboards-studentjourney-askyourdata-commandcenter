"""The building blocks of every dashboard: measures, formatting, and breakdowns by student group.

A measure takes the matching records and returns a percent (or a number of years), or None when no
students match. Breakdowns flag groups too small to read much into.
"""

from collections.abc import Callable
from dataclasses import dataclass

import polars as pl

from app.schemas.dashboard import BreakdownItem, ProgressItem, StudentGroup

NO_VALUE = "—"
# A full-time year is 24 credits (12 a term), so FTE is credits attempted divided by 24.
FULL_TIME_CREDITS_PER_YEAR = 24
# Groups smaller than this are flagged: a few students can swing a percent a long way. A common
# suppression threshold in institutional research; to confirm with each college.
SMALL_GROUP_SIZE = 10
# Shared pages leave out groups of this many students or fewer: PDP's own rule ("10 or fewer").
# Stricter than SMALL_GROUP_SIZE on purpose: live views stay inside the college, shared pages leave.
SHARED_PAGE_HIDDEN_GROUP_SIZE = 10

ENROLLMENT_TYPES = ["First-Time", "Transfer-In", "Re-Admit"]
ENROLLMENT_INTENSITIES = ["Full-Time", "Part-Time"]
GENDERS = ["Female", "Male", "Non-Binary"]
AGE_GROUPS = ["20 and younger", "21 to 24", "Older than 24"]
COURSE_MODALITIES = ["On campus", "Online", "Hybrid"]
FIRST_GENERATION_LABELS = {True: "First-gen", False: "Not first-gen"}

Measure = Callable[[pl.DataFrame], float | None]
GroupCondition = tuple[str, pl.Expr]


# --- Measures


def percent_true(column: str) -> Measure:
    """The share of students with a known value for which it's true. Unknowns are left out."""

    def measure(frame: pl.DataFrame) -> float | None:
        known = frame[column].drop_nulls()
        return None if known.is_empty() else known.mean() * 100

    return measure


def share_matching(condition: pl.Expr) -> Measure:
    """The share of all the students matching `condition`; a blank value doesn't match."""

    def measure(frame: pl.DataFrame) -> float | None:
        if frame.is_empty():
            return None
        return frame.select(condition.fill_null(False).mean()).item() * 100

    return measure


def credit_completion(frame: pl.DataFrame) -> float | None:
    attempted = frame["credits_attempted_year_1"].sum()
    return frame["credits_earned_year_1"].sum() / attempted * 100 if attempted else None


gateway_math = percent_true("completed_gateway_math_year_1")
gateway_english = percent_true("completed_gateway_english_year_1")
persistence = percent_true("persisted_next_year")
retention = percent_true("retained_next_year")


def gateway_completion(frame: pl.DataFrame) -> float | None:
    """The average of gateway math and gateway English completion."""
    math, english = gateway_math(frame), gateway_english(frame)
    return None if math is None or english is None else (math + english) / 2


def continued_elsewhere(frame: pl.DataFrame) -> float | None:
    """Persisted but not retained: students who went on at another institution."""
    return share_matching(pl.col("persisted_next_year") & ~pl.col("retained_next_year"))(frame)


def average_years_to_credential(frame: pl.DataFrame) -> float | None:
    years = frame["years_to_credential"].drop_nulls()
    return None if years.is_empty() else years.mean()


def only(condition: pl.Expr, measure: Measure) -> Measure:
    """`measure` for just the students matching `condition`, e.g. transfer students."""
    return lambda frame: measure(frame.filter(condition))


# --- Formatting


def format_percent(value: float | None) -> str:
    if value is None:
        return NO_VALUE
    # A handful of students shouldn't read as nobody.
    return "<1%" if 0 < value < 0.5 else f"{round(value)}%"


def format_years(value: float | None) -> str:
    return NO_VALUE if value is None else f"{value:.1f} yrs"


def format_count(value: float) -> str:
    return f"{round(value):,}"


def format_target_detail(detail: str, target: float | None) -> str:
    """ "credits completed of attempted · target 65%", or the detail alone without a target."""
    return detail if target is None else f"{detail} · target {format_percent(target)}"


# --- Student groups


@dataclass(frozen=True)
class GroupDimension:
    label: str
    column: str
    order: list
    value_labels: dict


COURSE_MODALITY = GroupDimension("Course modality", "course_modality", COURSE_MODALITIES, {})
GENDER = GroupDimension("Gender", "gender", GENDERS, {})
FIRST_GENERATION = GroupDimension(
    "First-gen status", "first_generation", [True, False], FIRST_GENERATION_LABELS
)
ENROLLMENT_TYPE = GroupDimension("Enrollment type", "enrollment_type", ENROLLMENT_TYPES, {})
AGE_GROUP = GroupDimension("Age group", "age_group", AGE_GROUPS, {})
# The cuts Example College B confirmed for both dashboards that the AR files can give.
STUDENT_GROUPS = [ENROLLMENT_TYPE, GENDER, FIRST_GENERATION, COURSE_MODALITY]


def _ordered_values(frame: pl.DataFrame, column: str, order: list) -> list:
    """`order` first, present or not, then the other values (such as unknowns), largest first."""
    counts = dict(frame[column].value_counts().iter_rows())
    others = sorted((value for value in counts if value not in order), key=counts.get, reverse=True)
    return [*order, *others]


def _label_value(value: object, value_labels: dict) -> str:
    return "Unknown" if value is None else value_labels.get(value, str(value))


def group_conditions(frame: pl.DataFrame, dimension: GroupDimension) -> list[GroupCondition]:
    """One (label, condition) per group, e.g. ("Online", modality == "Online"), absent ones too."""
    return [
        (
            _label_value(value, dimension.value_labels),
            pl.col(dimension.column).is_null()
            if value is None
            else pl.col(dimension.column) == value,
        )
        for value in _ordered_values(frame, dimension.column, dimension.order)
    ]


def _breakdown_item(
    label: str, value: float, display: str, student_count: int, slot: int = 0
) -> BreakdownItem:
    return BreakdownItem(
        label=label,
        value=round(value, 1),
        display=display,
        student_count=student_count,
        small_group=student_count < SMALL_GROUP_SIZE,
        slot=slot,
    )


def count_within(frame: pl.DataFrame, within: pl.Expr | None) -> int:
    """The students a measure's value rests on: those matching `within`, or all of `frame`."""
    return frame.height if within is None else frame.filter(within).height


def measure_by_group(
    frame: pl.DataFrame,
    measure: Measure,
    groups: list[GroupCondition],
    format_value: Callable[[float | None], str] = format_percent,
    within: pl.Expr | None = None,
) -> list[BreakdownItem]:
    """`measure` within each group, leaving out groups with no students. `within`: the students
    `measure` counts, when it leaves some out (e.g. unknowns); each item's count is those."""
    items = []
    for label, condition in groups:
        group = frame.filter(condition.fill_null(False))
        value = measure(group)
        if value is not None:
            counted = count_within(group, within)
            items.append(_breakdown_item(label, value, format_value(value), counted))
    return items


def measure_by_student_group(
    frame: pl.DataFrame,
    measure: Measure,
    format_value: Callable[[float | None], str] = format_percent,
    within: pl.Expr | None = None,
) -> list[StudentGroup]:
    """`measure` within each kind of student group, leaving out kinds with no students."""
    groups = [
        StudentGroup(
            label=dimension.label,
            items=measure_by_group(
                frame, measure, group_conditions(frame, dimension), format_value, within
            ),
        )
        for dimension in STUDENT_GROUPS
    ]
    return [group for group in groups if group.items]


def shares_by_condition(frame: pl.DataFrame, groups: list[GroupCondition]) -> list[BreakdownItem]:
    """Each group's share of all the students, leaving out groups no one is in.

    A group's slot is its place in `groups`, so it keeps its colour when a filter empties another.
    """
    items = []
    for slot, (label, condition) in enumerate(groups):
        group_size = frame.filter(condition.fill_null(False)).height
        if group_size:
            share = group_size / frame.height * 100
            items.append(_breakdown_item(label, share, format_percent(share), group_size, slot))
    return items


def shares_of_known_values(
    frame: pl.DataFrame, column: str, values: list, value_labels: dict | None = None
) -> list[BreakdownItem]:
    """Each of `values`' share of the students whose `column` is known, e.g. Female 64%, Male 36%.

    Blanks and "Unknown" are left out of the total, so the known groups add up to 100%.
    """
    known = frame.filter(
        pl.col(column).is_not_null() & (pl.col(column).cast(pl.String) != "Unknown")
    )
    labels = value_labels or {}
    return shares_by_condition(
        known, [(labels.get(value, str(value)), pl.col(column) == value) for value in values]
    )


def trend_by_cohort(
    frame: pl.DataFrame, measures: dict[str, Measure], within: dict[str, pl.Expr] | None = None
) -> tuple[list[dict], list[dict[str, int]]]:
    """One row per cohort year, one rounded value per measure; and, row by row, how many students
    each value rests on: the cohort's, or just those matching `within`'s condition for that
    measure, e.g. the first-time students with credits attempted."""
    rows, counts = [], []
    for cohort_year in sorted(frame["cohort_year"].unique()):
        cohort = frame.filter(pl.col("cohort_year") == cohort_year)
        row: dict[str, str | float | None] = {"cohort": str(cohort_year)}
        for key, measure in measures.items():
            value = measure(cohort)
            row[key] = None if value is None else round(value)
        rows.append(row)
        counts.append(_counts_within(cohort, measures, within))
    return rows, counts


def trend_points(
    frame: pl.DataFrame, measures: dict[str, Measure], within: dict[str, pl.Expr] | None = None
) -> dict:
    """A trend panel's `rows` and `student_counts`, as trend_by_cohort makes them."""
    rows, counts = trend_by_cohort(frame, measures, within)
    return {"rows": rows, "student_counts": counts}


def _counts_within(
    group: pl.DataFrame, measures: dict[str, Measure], within: dict[str, pl.Expr] | None
) -> dict[str, int]:
    return {
        name: group.filter(within[name].fill_null(False)).height
        if within and name in within
        else group.height
        for name in measures
    }


def share_of_known(frame: pl.DataFrame, column: str, first: str, second: str) -> str:
    """Two groups as shares of just those two, e.g. "64 / 36". "—" when neither has students."""
    first_count = frame.filter(pl.col(column) == first).height
    second_count = frame.filter(pl.col(column) == second).height
    total = first_count + second_count
    if not total:
        return NO_VALUE
    share = round(first_count / total * 100)
    return f"{share} / {100 - share}"


def rows_by_group(
    frame: pl.DataFrame,
    groups: list[GroupCondition],
    key: str,
    measures: dict[str, Measure],
    within: dict[str, pl.Expr] | None = None,
) -> tuple[list[dict], list[dict[str, int]]]:
    """One row per group with students, one rounded value per measure; and, row by row, how many
    students each value counts: the group's, or just those matching `within`'s condition for that
    measure, e.g. the tutored students in an age group."""
    rows, counts = [], []
    for label, condition in groups:
        group = frame.filter(condition.fill_null(False))
        if group.is_empty():
            continue
        values = {name: measure(group) for name, measure in measures.items()}
        rows.append(
            {
                key: label,
                **{name: None if v is None else round(v) for name, v in values.items()},
            }
        )
        counts.append(_counts_within(group, measures, within))
    return rows, counts


def progress_item(
    label: str,
    measure: Measure,
    frame: pl.DataFrame,
    benchmark_frame: pl.DataFrame | None,
    target: float | None,
    counted: pl.Expr,
) -> ProgressItem | None:
    """A measure against its target and, when a benchmark is given, all organizations together.
    `counted` picks the students the measure's value rests on, e.g. those with a known retention."""
    value = measure(frame)
    if value is None:
        return None
    benchmark = measure(benchmark_frame) if benchmark_frame is not None else None
    return ProgressItem(
        label=label,
        value=round(value, 1),
        display=format_percent(value),
        student_count=frame.filter(counted.fill_null(False)).height,
        target=target,
        target_display=None if target is None else format_percent(target),
        benchmark=None if benchmark is None else round(benchmark, 1),
        benchmark_display=None if benchmark is None else format_percent(benchmark),
    )
