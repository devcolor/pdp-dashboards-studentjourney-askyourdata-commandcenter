"""Each dashboard tab, built from the AR cohort records that match the filters.

Tabs follow the colleges' briefs: Student Support (Example College B's first brief, which calls it
Faculty) leads with first-year credit completion, then gateway courses; Leadership (its second
brief) with persistence and retention against targets; the Student Journey (Example College A's
second brief) follows its data pools; Student Profile follows a college's Power BI deck.

The form follows the question: a line for change over time, bars to compare groups, and a pie only
for one whole split into a few clearly different parts.

Trend panels ignore the cohort year filter, so they still show every year. Benchmarks are all
organizations together, and appear when the dashboard is filtered to one organization.
"""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass

import polars as pl
from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas.dashboard import (
    BarsPanel,
    ChartSeries,
    ColumnsPanel,
    Dashboard,
    DashboardFilters,
    DashboardName,
    DashboardPanel,
    DashboardStat,
    GroupedBarsPanel,
    PiePanel,
    ProgressPanel,
    TrendPanel,
)
from app.services.activities_view import (
    activities_notes,
    activities_panels,
    load_activities_frame,
)
from app.services.activity_settings import activity_settings
from app.services.attendance_settings import attendance_settings
from app.services.attendance_view import (
    attendance_notes,
    attendance_panels,
    load_attendance_frame,
)
from app.services.cohort_frames import load_dashboard_frames
from app.services.dashboard_measures import (
    AGE_GROUP,
    AGE_GROUPS,
    COURSE_MODALITIES,
    ENROLLMENT_INTENSITIES,
    ENROLLMENT_TYPES,
    FIRST_GENERATION_LABELS,
    FULL_TIME_CREDITS_PER_YEAR,
    GENDERS,
    NO_VALUE,
    SMALL_GROUP_SIZE,
    GroupCondition,
    Measure,
    average_years_to_credential,
    continued_elsewhere,
    count_within,
    credit_completion,
    format_count,
    format_percent,
    format_target_detail,
    format_years,
    gateway_completion,
    gateway_english,
    gateway_math,
    group_conditions,
    measure_by_student_group,
    only,
    percent_true,
    persistence,
    progress_item,
    retention,
    rows_by_group,
    share_matching,
    share_of_known,
    shares_by_condition,
    shares_of_known_values,
    trend_points,
)
from app.services.institution_settings import get_targets, get_terms
from app.services.journey_views import in_cohort_year
from app.services.orientation_settings import orientation_settings
from app.services.orientation_view import (
    load_orientation_frame,
    orientation_notes,
    orientation_panels,
    orientation_stats,
)


@dataclass(frozen=True)
class DashboardContext:
    frame: pl.DataFrame
    # The same students across every cohort year, for trends.
    trend_frame: pl.DataFrame
    # All organizations, for benchmarks; None unless the dashboard is filtered to one organization.
    benchmark_frame: pl.DataFrame | None
    terms: dict[str, str]
    targets: dict[str, float]
    # The college chosen, if one is.
    organization: str | None = None


DashboardParts = tuple[list[DashboardStat], list[DashboardPanel]]

is_first_time = pl.col("enrollment_type") == "First-Time"
is_transfer_in = pl.col("enrollment_type") == "Transfer-In"
has_credential = pl.col("years_to_credential").is_not_null()

# Credits earned of attempted in year 1, in bands. No credits attempted, or blanks: excluded.
credit_completion_ratio = (
    pl.when(pl.col("credits_attempted_year_1") > 0)
    .then(pl.col("credits_earned_year_1") / pl.col("credits_attempted_year_1"))
    .otherwise(None)
)
CREDIT_COMPLETION_BANDS: list[GroupCondition] = [
    ("Completed 100%", credit_completion_ratio >= 1),
    ("Completed 75%–99%", (credit_completion_ratio >= 0.75) & (credit_completion_ratio < 1)),
    ("Completed under 75%", credit_completion_ratio < 0.75),
]
# Credits attempted in year 1, per student. A full-time year is 24, and on-pace for a degree is 30.
_credits_attempted = pl.col("credits_attempted_year_1")
CREDITS_ATTEMPTED_BANDS: list[GroupCondition] = [
    ("Under 12 credits", _credits_attempted < 12),
    ("12 to 23 credits", (_credits_attempted >= 12) & (_credits_attempted < 24)),
    ("24 to 29 credits", (_credits_attempted >= 24) & (_credits_attempted < 30)),
    ("30 credits or more", _credits_attempted >= 30),
]
YEARS_TO_COMPLETE_BANDS: list[GroupCondition] = [
    ("2 years or less", pl.col("years_to_credential") <= 2),
    ("2 to 3 years", (pl.col("years_to_credential") > 2) & (pl.col("years_to_credential") <= 3)),
    ("3 to 4 years", (pl.col("years_to_credential") > 3) & (pl.col("years_to_credential") <= 4)),
    ("Over 4 years", pl.col("years_to_credential") > 4),
]
CREDIT_BANDS_TITLE = "First-year Matriculation – Earned Credits"
MOMENTUM_REACHED_TITLE = "Momentum metrics reached"

# The largest groups at tribal colleges by name. A pie stays readable at six parts: the rest fold.
NAMED_RACE_GROUPS = [
    "American Indian or Alaska Native",
    "White",
    "Black or African American",
    "Hispanic or Latino",
    "Two or More Races",
]
RACE_GROUPS: list[GroupCondition] = [
    *((label, pl.col("race_ethnicity") == label) for label in NAMED_RACE_GROUPS),
    ("Other or unknown", ~pl.col("race_ethnicity").is_in(NAMED_RACE_GROUPS)),
]
MODALITY_GROUPS: list[GroupCondition] = [
    *((label, pl.col("course_modality") == label) for label in COURSE_MODALITIES),
    ("Unknown", ~pl.col("course_modality").is_in(COURSE_MODALITIES)),
]


def _outcome_groups(column: str) -> list[GroupCondition]:
    """A year-1 result, where a blank means the file doesn't say."""
    return [
        ("Completed", pl.col(column).eq(True)),
        ("Did not complete", pl.col(column).eq(False)),
        ("Unknown", pl.col(column).is_null()),
    ]


def _next_fall_groups(terms: dict[str, str]) -> list[GroupCondition]:
    """Where each student went: every student is in exactly one, so the three add up to 100%."""
    return [
        (f"Stayed here ({terms['retention'].lower()})", pl.col("retained_next_year")),
        (
            terms["continued_elsewhere"],
            pl.col("persisted_next_year") & ~pl.col("retained_next_year"),
        ),
        ("Did not continue", ~pl.col("persisted_next_year")),
    ]


def known(column: str) -> pl.Expr:
    """The students whose `column` is known: those a percent_true measure counts."""
    return pl.col(column).is_not_null()


# The students gateway completion counts: it needs both math and English.
gateway_known = known("completed_gateway_math_year_1") & known("completed_gateway_english_year_1")
# The students credit completion counts: those whose credits attempted are known.
attempted_credits = known("credits_attempted_year_1")


def _percent_stat(
    label: str, measure: Measure, frame: pl.DataFrame, detail: str, within: pl.Expr | None = None
) -> DashboardStat:
    """`within`: the students `measure` counts, when it leaves some of `frame` out (e.g. unknowns).
    They're the tile's student count, which a shared page hides it by."""
    return DashboardStat(
        value=format_percent(measure(frame)),
        label=label,
        detail=detail,
        student_count=count_within(frame, within),
    )


def _students_stat(frame: pl.DataFrame) -> DashboardStat:
    return DashboardStat(
        value=format_count(frame.height),
        label="Students",
        detail="in this view",
        student_count=frame.height,
    )


def _years_stat(label: str, frame: pl.DataFrame) -> DashboardStat:
    return DashboardStat(
        value=format_years(average_years_to_credential(frame)),
        label=label,
        detail="average, for completers",
        student_count=frame["years_to_credential"].drop_nulls().len(),
    )


def _female_male_stat(frame: pl.DataFrame) -> DashboardStat:
    return DashboardStat(
        value=share_of_known(frame, "gender", "Female", "Male"),
        label="Female / Male",
        detail="% of female and male students",
        student_count=frame.filter(pl.col("gender").is_in(["Female", "Male"])).height,
    )


def _new_transfer_stat(frame: pl.DataFrame) -> DashboardStat:
    return DashboardStat(
        value=share_of_known(frame, "enrollment_type", "First-Time", "Transfer-In"),
        label="New / Transfer",
        detail="% of new and transfer students",
        student_count=frame.filter(
            pl.col("enrollment_type").is_in(["First-Time", "Transfer-In"])
        ).height,
    )


def _first_generation_stat(frame: pl.DataFrame) -> DashboardStat:
    return _percent_stat(
        "First-gen students",
        percent_true("first_generation"),
        frame,
        "of students with a known status",
        within=known("first_generation"),
    )


def _first_year_credit_completion_label(terms: dict[str, str]) -> str:
    return f"First-year {terms['credit_completion'].lower()}"


def _student_groups_panel(
    context: DashboardContext,
    title: str,
    measure: Measure,
    within: pl.Expr | None,
    format_value: Callable[[float | None], str] = format_percent,
    max_value: float = 100,
) -> GroupedBarsPanel:
    """One measure across every student group, marked against all students in this view.
    `within`: the students `measure` counts, or None for all of them."""
    frame = context.frame
    reference = measure(frame)
    return GroupedBarsPanel(
        title=f"{title} by student group",
        groups=measure_by_student_group(frame, measure, format_value, within),
        max_value=max_value,
        reference=None if reference is None else round(reference, 1),
        reference_display=None if reference is None else format_value(reference),
        reference_student_count=count_within(frame, within),
        wide=True,
    )


def _credit_completion_trend(context: DashboardContext) -> TrendPanel:
    return TrendPanel(
        title=f"{_first_year_credit_completion_label(context.terms)}, first-time and transfer-in",
        x_key="cohort",
        series=[
            ChartSeries(key="first_time", label="First-time"),
            ChartSeries(key="transfer_in", label="Transfer-in", dashed=True),
        ],
        **trend_points(
            context.trend_frame,
            {
                "first_time": only(is_first_time, credit_completion),
                "transfer_in": only(is_transfer_in, credit_completion),
            },
            within={
                "first_time": is_first_time & attempted_credits,
                "transfer_in": is_transfer_in & attempted_credits,
            },
        ),
        target=context.targets.get("credit_completion"),
    )


def _gateway_trend(context: DashboardContext, wide: bool = False) -> TrendPanel:
    return TrendPanel(
        title=f"{context.terms['gateway_completion']} in year 1",
        x_key="cohort",
        series=[
            ChartSeries(key="english", label="English"),
            ChartSeries(key="math", label="Math", dashed=True),
        ],
        **trend_points(
            context.trend_frame,
            {"english": gateway_english, "math": gateway_math},
            within={
                "english": known("completed_gateway_english_year_1"),
                "math": known("completed_gateway_math_year_1"),
            },
        ),
        target=context.targets.get("gateway_completion"),
        wide=wide,
    )


def _persistence_retention_trend(context: DashboardContext) -> TrendPanel:
    terms = context.terms
    return TrendPanel(
        title=f"{terms['persistence']} and {terms['retention'].lower()} by cohort",
        x_key="cohort",
        series=[
            ChartSeries(key="persistence", label=terms["persistence"]),
            ChartSeries(key="retention", label=terms["retention"], dashed=True),
        ],
        **trend_points(
            context.trend_frame,
            {"persistence": persistence, "retention": retention},
            within={
                "persistence": known("persisted_next_year"),
                "retention": known("retained_next_year"),
            },
        ),
        caption="The gap is students who continued elsewhere.",
    )


def _next_fall_pie(context: DashboardContext) -> PiePanel:
    return PiePanel(
        title="Where students went the next fall",
        items=shares_by_condition(context.frame, _next_fall_groups(context.terms)),
    )


def _credit_bands_pie(context: DashboardContext) -> PiePanel:
    return PiePanel(
        title=CREDIT_BANDS_TITLE,
        items=shares_by_condition(context.frame, CREDIT_COMPLETION_BANDS),
        caption="Credits completed of credits attempted, per student.",
    )


def _gateway_stats(context: DashboardContext) -> list[DashboardStat]:
    frame = context.frame
    return [
        _percent_stat(
            context.terms["gateway_completion"],
            gateway_completion,
            frame,
            format_target_detail(
                "math and English, year 1", context.targets.get("gateway_completion")
            ),
            within=gateway_known,
        ),
        *_gateway_subject_stats(frame),
    ]


def _gateway_subject_stats(frame: pl.DataFrame) -> list[DashboardStat]:
    return [
        _percent_stat(
            "Gateway math",
            gateway_math,
            frame,
            "completed in year 1",
            within=known("completed_gateway_math_year_1"),
        ),
        _percent_stat(
            "Gateway English",
            gateway_english,
            frame,
            "completed in year 1",
            within=known("completed_gateway_english_year_1"),
        ),
    ]


def _credit_completion_stat(context: DashboardContext, detail: str) -> DashboardStat:
    return _percent_stat(
        _first_year_credit_completion_label(context.terms),
        credit_completion,
        context.frame,
        format_target_detail(detail, context.targets.get("credit_completion")),
        within=attempted_credits,
    )


# --- Student Support (Example College B's first brief: Faculty): first-year credit completion,
# then gateway courses


def build_student_support(context: DashboardContext) -> DashboardParts:
    frame = context.frame
    stats = [
        _credit_completion_stat(context, "credits completed of attempted"),
        _gateway_stats(context)[0],
        _female_male_stat(frame),
        _first_generation_stat(frame),
    ]
    panels: list[DashboardPanel] = [
        _credit_completion_trend(context),
        _gateway_trend(context),
        _credit_bands_pie(context),
        PiePanel(
            title="Course Location",
            items=shares_by_condition(frame, MODALITY_GROUPS),
            caption="Where Student took the course",
        ),
        _student_groups_panel(
            context,
            _first_year_credit_completion_label(context.terms),
            credit_completion,
            attempted_credits,
        ),
    ]
    return stats, panels


def build_student_support_credit_completion(context: DashboardContext) -> DashboardParts:
    frame, label = context.frame, _first_year_credit_completion_label(context.terms)
    earned = frame["credits_earned_year_1"].drop_nulls()
    stats = [
        _credit_completion_stat(context, "all students"),
        DashboardStat(
            value="—" if earned.is_empty() else f"{earned.mean():.0f}",
            label="Credits completed, year 1",
            detail="average per student",
            student_count=earned.len(),
        ),
        _percent_stat(
            "First-time students",
            only(is_first_time, credit_completion),
            frame,
            "credits completed of attempted",
            within=is_first_time & attempted_credits,
        ),
        _percent_stat(
            "Transfer-in students",
            only(is_transfer_in, credit_completion),
            frame,
            "credits completed of attempted",
            within=is_transfer_in & attempted_credits,
        ),
    ]
    panels: list[DashboardPanel] = [
        _credit_completion_trend(context),
        _credit_bands_pie(context),
        _student_groups_panel(context, label, credit_completion, attempted_credits),
    ]
    return stats, panels


def build_student_support_gateway_courses(context: DashboardContext) -> DashboardParts:
    frame = context.frame
    stats = [*_gateway_stats(context), _students_stat(frame)]
    panels: list[DashboardPanel] = [
        _gateway_trend(context, wide=True),
        _student_groups_panel(
            context, "Gateway math", gateway_math, known("completed_gateway_math_year_1")
        ),
        _student_groups_panel(
            context, "Gateway English", gateway_english, known("completed_gateway_english_year_1")
        ),
        PiePanel(
            title="Gateway math in year 1",
            items=shares_by_condition(frame, _outcome_groups("completed_gateway_math_year_1")),
        ),
        PiePanel(
            title="Gateway English in year 1",
            items=shares_by_condition(frame, _outcome_groups("completed_gateway_english_year_1")),
        ),
    ]
    return stats, panels


# --- Leadership (Example College B's second brief): progress to target and benchmarks, then
# persistence and retention


def _next_fall_stats(frame: pl.DataFrame, terms: dict[str, str]) -> list[DashboardStat]:
    return [
        _percent_stat(
            terms["persistence"],
            persistence,
            frame,
            "continuing anywhere next fall",
            within=known("persisted_next_year"),
        ),
        _percent_stat(
            terms["retention"],
            retention,
            frame,
            "staying here next fall",
            within=known("retained_next_year"),
        ),
    ]


def build_leadership(context: DashboardContext) -> DashboardParts:
    frame, terms = context.frame, context.terms
    # Each measure, and the students its value rests on: unknowns are left out of it.
    measures: list[tuple[str, Measure, str, pl.Expr]] = [
        (
            _first_year_credit_completion_label(terms),
            credit_completion,
            "credit_completion",
            pl.col("credits_attempted_year_1").is_not_null(),
        ),
        (terms["gateway_completion"], gateway_completion, "gateway_completion", gateway_known),
        (terms["persistence"], persistence, "persistence", known("persisted_next_year")),
        (terms["retention"], retention, "retention", known("retained_next_year")),
    ]
    progress_items = [
        progress_item(
            label,
            measure,
            frame,
            context.benchmark_frame,
            context.targets.get(target_key),
            counted,
        )
        for label, measure, target_key, counted in measures
    ]
    stats = [
        *_next_fall_stats(frame, terms),
        _female_male_stat(frame),
        _new_transfer_stat(frame),
    ]
    panels: list[DashboardPanel] = [
        ProgressPanel(
            title="Progress to target",
            items=[item for item in progress_items if item is not None],
            caption="Targets come from a college's strategic plan, where it has set one. "
            "The hollow marker is all organizations together.",
            wide=True,
        ),
        _persistence_retention_trend(context),
        _next_fall_pie(context),
        _student_groups_panel(context, terms["retention"], retention, known("retained_next_year")),
    ]
    return stats, panels


def build_leadership_persistence_retention(context: DashboardContext) -> DashboardParts:
    frame, terms = context.frame, context.terms
    stats = [
        *_next_fall_stats(frame, terms),
        _percent_stat(
            terms["continued_elsewhere"], continued_elsewhere, frame, "persisted, not retained"
        ),
        _students_stat(frame),
    ]
    panels: list[DashboardPanel] = [
        _persistence_retention_trend(context),
        _next_fall_pie(context),
        _student_groups_panel(context, terms["retention"], retention, known("retained_next_year")),
        _student_groups_panel(
            context, terms["persistence"], persistence, known("persisted_next_year")
        ),
    ]
    return stats, panels


def build_leadership_time_to_completion(context: DashboardContext) -> DashboardParts:
    frame, terms = context.frame, context.terms
    completers = frame.filter(has_credential)
    stats = [
        _years_stat(terms["time_to_credential"], frame),
        _percent_stat(
            "Within 3 years",
            share_matching(pl.col("years_to_credential") <= 3),
            completers,
            "of completers",
        ),
        _percent_stat("Earned a credential", share_matching(has_credential), frame, "of students"),
        _students_stat(frame),
    ]
    panels: list[DashboardPanel] = [
        BarsPanel(
            title="Completers by years to complete",
            items=shares_by_condition(completers, YEARS_TO_COMPLETE_BANDS),
            max_value=100,
        ),
        PiePanel(
            title="Students who have earned a credential",
            items=shares_by_condition(
                frame, [("Earned a credential", has_credential), ("Not yet", ~has_credential)]
            ),
            caption="Recent cohorts have had less time to finish.",
        ),
        _student_groups_panel(
            context,
            terms["time_to_credential"],
            average_years_to_credential,
            known("years_to_credential"),
            format_years,
            max_value=6,
        ),
    ]
    return stats, panels


# --- Student Profile (from a college's Power BI deck): who the students are, then momentum


def _average_credits_stat(frame: pl.DataFrame) -> DashboardStat:
    attempted = frame["credits_attempted_year_1"].drop_nulls()
    completed = frame["credits_earned_year_1"].drop_nulls()
    return DashboardStat(
        value="—" if attempted.is_empty() else f"{completed.mean():.1f} / {attempted.mean():.1f}",
        label="Average credits completed / attempted",
        detail=f"{format_percent(credit_completion(frame))} completed, per student, year 1",
        student_count=attempted.len(),
    )


def build_student_profile(context: DashboardContext) -> DashboardParts:
    frame = context.frame
    credits_attempted = frame["credits_attempted_year_1"].sum()
    stats = [
        DashboardStat(
            value=format_count(frame.height),
            label="Student Enrollment",
            detail="students in this view",
            student_count=frame.height,
        ),
        DashboardStat(
            value=format_count(credits_attempted / FULL_TIME_CREDITS_PER_YEAR),
            label="FTE",
            detail="full-time equivalent, year 1",
            student_count=frame["credits_attempted_year_1"].drop_nulls().len(),
        ),
        _average_credits_stat(frame),
        _first_generation_stat(frame),
    ]
    panels: list[DashboardPanel] = [
        PiePanel(
            title="Students by enrollment type",
            items=shares_of_known_values(frame, "enrollment_type", ENROLLMENT_TYPES),
        ),
        PiePanel(
            title="Students by gender",
            items=shares_of_known_values(
                frame, "gender", GENDERS, {"Non-Binary": "Non-Binary / Unspecified"}
            ),
        ),
        PiePanel(
            title="Students by race and ethnicity",
            items=shares_by_condition(frame, RACE_GROUPS),
        ),
        PiePanel(
            title="Students by enrollment intensity",
            items=shares_of_known_values(frame, "enrollment_intensity", ENROLLMENT_INTENSITIES),
        ),
        BarsPanel(
            title="Students by first generation status",
            items=shares_of_known_values(
                frame, "first_generation", [True, False], FIRST_GENERATION_LABELS
            ),
            max_value=100,
        ),
        BarsPanel(
            title="Students by age group",
            items=shares_of_known_values(frame, "age_group", AGE_GROUPS),
            max_value=100,
        ),
        BarsPanel(
            title="Students by credits attempted",
            items=shares_by_condition(frame, CREDITS_ATTEMPTED_BANDS),
            max_value=100,
            caption="Credits each student attempted in year 1. A full-time year is 24.",
            wide=True,
        ),
    ]
    return stats, panels


# Credits to earn in year 1 to count as building momentum: a common definition, to confirm with
# each institution. Students with an unknown intensity are held to the part-time number.
CREDIT_ACCUMULATION_FULL_TIME = 24
CREDIT_ACCUMULATION_PART_TIME = 12

reached_credit_accumulation = pl.col("credits_earned_year_1").fill_null(0) >= (
    pl.when(pl.col("enrollment_intensity") == "Full-Time")
    .then(CREDIT_ACCUMULATION_FULL_TIME)
    .otherwise(CREDIT_ACCUMULATION_PART_TIME)
)
# The four momentum metrics each student can reach. An unknown counts as not reached.
MOMENTUM_METRICS: dict[str, pl.Expr] = {
    "Credit accumulation": reached_credit_accumulation,
    "Gateway math": pl.col("completed_gateway_math_year_1").fill_null(False),
    "Gateway English": pl.col("completed_gateway_english_year_1").fill_null(False),
    "Persistence": pl.col("persisted_next_year"),
}
momentum_metrics_reached = pl.sum_horizontal(
    [metric.cast(pl.Int8) for metric in MOMENTUM_METRICS.values()]
)
credit_accumulation = share_matching(reached_credit_accumulation)


def build_momentum_metrics(context: DashboardContext) -> DashboardParts:
    frame, terms = context.frame, context.terms
    stats = [
        _percent_stat(
            "Credit accumulation",
            credit_accumulation,
            frame,
            f"{CREDIT_ACCUMULATION_FULL_TIME}+ credits full-time, "
            f"{CREDIT_ACCUMULATION_PART_TIME}+ part-time",
        ),
        *_gateway_subject_stats(frame),
        _percent_stat(
            terms["persistence"],
            persistence,
            frame,
            "next fall",
            within=known("persisted_next_year"),
        ),
    ]
    panels: list[DashboardPanel] = [
        TrendPanel(
            title=f"Credit accumulation and {terms['persistence'].lower()} by cohort",
            x_key="cohort",
            series=[
                ChartSeries(key="credit_accumulation", label="Credit accumulation"),
                ChartSeries(key="persistence", label=terms["persistence"], dashed=True),
            ],
            **trend_points(
                context.trend_frame,
                {"credit_accumulation": credit_accumulation, "persistence": persistence},
                within={"persistence": known("persisted_next_year")},
            ),
        ),
        _credit_bands_pie(context),
        BarsPanel(
            title=MOMENTUM_REACHED_TITLE,
            items=shares_by_condition(
                frame,
                [
                    (f"{count} of {len(MOMENTUM_METRICS)}", momentum_metrics_reached == count)
                    for count in range(len(MOMENTUM_METRICS), -1, -1)
                ],
            ),
            max_value=100,
            caption="Credit accumulation, gateway math, gateway English and persistence. "
            "Unknown counts as not reached.",
            wide=True,
        ),
        _student_groups_panel(context, "Credit accumulation", credit_accumulation, None),
    ]
    return stats, panels


# --- Student Journey › Tutoring: the college's tutoring upload, joined to its PDP students

tutored = pl.col("tutored_year_1")
# Unknown (no tutoring upload yet) is neither tutored nor not.
TUTORING_GROUPS: list[GroupCondition] = [("Tutored", tutored), ("Not tutored", ~tutored)]
NO_TUTORING_DATA = (
    "No tutoring data for these students yet. Upload it in Analyst Workspace › Data Uploads, and "
    "these charts fill in."
)


# Student Journey shows every group however small, each with its count: the college reads its own
# students here, and the less-than-10 rule the other dashboards follow doesn't apply.
def _tutoring_split(measure: Measure) -> dict[str, Measure]:
    return {"tutored": only(tutored, measure), "not_tutored": only(~tutored, measure)}


def _no_tutoring_caption(frame: pl.DataFrame) -> str | None:
    """Says how to fill the charts in when no student here has tutoring data; otherwise nothing."""
    return None if frame["tutored_year_1"].drop_nulls().len() else NO_TUTORING_DATA


def _gap_stat(frame: pl.DataFrame) -> DashboardStat:
    split = _tutoring_split(gateway_completion)
    with_tutoring, without = split["tutored"](frame), split["not_tutored"](frame)
    gap = None if with_tutoring is None or without is None else with_tutoring - without
    return DashboardStat(
        value=NO_VALUE if gap is None else f"{gap:+.0f} pts",
        label="Difference",
        detail="tutored minus not tutored",
        # It says as much about the smaller side as about the larger.
        student_count=min(
            frame.filter(tutored & gateway_known).height,
            frame.filter(~tutored & gateway_known).height,
        ),
    )


def build_student_journey_tutoring(context: DashboardContext) -> DashboardParts:
    frame, trend_frame = context.frame, context.trend_frame
    gateway = context.terms["gateway_completion"]
    split = _tutoring_split(gateway_completion)
    # The students each side of the split counts: those with both gateway results known.
    split_counted = {"tutored": tutored & gateway_known, "not_tutored": ~tutored & gateway_known}
    caption = _no_tutoring_caption(frame)
    by_tutoring, by_tutoring_counts = rows_by_group(
        frame,
        TUTORING_GROUPS,
        "group",
        {"math": gateway_math, "english": gateway_english},
        within={
            "math": known("completed_gateway_math_year_1"),
            "english": known("completed_gateway_english_year_1"),
        },
    )
    by_age, by_age_counts = rows_by_group(
        frame,
        group_conditions(frame, AGE_GROUP),
        "age_group",
        split,
        within=split_counted,
    )
    # Titles ask how the groups compare, never whether tutoring caused it: tutored students may
    # differ in ways the data can't see.
    gateway_lower = f"{gateway[:1].lower()}{gateway[1:]}"
    stats = [
        _percent_stat(
            "Tutored in year 1",
            percent_true("tutored_year_1"),
            frame,
            "of students",
            within=known("tutored_year_1"),
        ),
        _percent_stat(
            f"{gateway}, tutored",
            split["tutored"],
            frame,
            "math and English, year 1",
            within=split_counted["tutored"],
        ),
        _percent_stat(
            f"{gateway}, not tutored",
            split["not_tutored"],
            frame,
            "the rest",
            within=split_counted["not_tutored"],
        ),
        _gap_stat(frame),
    ]
    panels: list[DashboardPanel] = [
        # The comparisons first, then the share tutored, then how the comparison moved by cohort.
        ColumnsPanel(
            title="How did gateway math and English completion compare for tutored and non-tutored"
            " students?",
            x_key="group",
            series=[
                ChartSeries(key="math", label="Math"),
                ChartSeries(key="english", label="English"),
            ],
            rows=by_tutoring,
            student_counts=by_tutoring_counts,
            caption=caption,
        ),
        ColumnsPanel(
            title=f"How did {gateway_lower} compare for tutored and non-tutored students,"
            " by age group?",
            x_key="age_group",
            series=[
                ChartSeries(key="tutored", label="Tutored"),
                ChartSeries(key="not_tutored", label="Not tutored"),
            ],
            rows=by_age,
            student_counts=by_age_counts,
            caption=caption,
        ),
        TrendPanel(
            title="What share of students participated in our tutoring program during their"
            " first year?",
            x_key="cohort",
            series=[ChartSeries(key="tutored", label="Tutored in year 1")],
            **trend_points(
                trend_frame,
                {"tutored": percent_true("tutored_year_1")},
                within={"tutored": known("tutored_year_1")},
            ),
            caption="The share of each cohort the college's tutoring data shows tutored.",
            wide=True,
        ),
        TrendPanel(
            title=f"How has {gateway_lower} compared for tutored and non-tutored students"
            " over time?",
            x_key="cohort",
            series=[
                ChartSeries(key="tutored", label="Tutored in year 1"),
                ChartSeries(key="not_tutored", label="Not tutored", dashed=True),
            ],
            **trend_points(
                trend_frame,
                split,
                within=split_counted,
            ),
            caption=_no_tutoring_caption(trend_frame),
            wide=True,
        ),
    ]
    return stats, panels


def build_student_journey_orientation(context: DashboardContext) -> DashboardParts:
    settings = orientation_settings()
    return (
        orientation_stats(context.frame, settings, context.organization),
        orientation_panels(context.frame, context.trend_frame, settings, context.organization),
    )


def build_student_journey_attendance(context: DashboardContext) -> DashboardParts:
    """No stat tiles: the meters at the top tell the story."""
    return [], attendance_panels(context.frame, attendance_settings(), context.organization)


def build_student_journey_activities(context: DashboardContext) -> DashboardParts:
    """No stat tiles: the meters at the top tell the story."""
    return [], activities_panels(
        context.frame, context.trend_frame, activity_settings(), context.organization
    )


DASHBOARD_BUILDERS: dict[DashboardName, Callable[[DashboardContext], DashboardParts]] = {
    DashboardName.STUDENT_SUPPORT: build_student_support,
    DashboardName.STUDENT_SUPPORT_CREDIT_COMPLETION: build_student_support_credit_completion,
    DashboardName.STUDENT_SUPPORT_GATEWAY_COURSES: build_student_support_gateway_courses,
    DashboardName.LEADERSHIP: build_leadership,
    DashboardName.LEADERSHIP_PERSISTENCE_RETENTION: build_leadership_persistence_retention,
    DashboardName.LEADERSHIP_TIME_TO_COMPLETION: build_leadership_time_to_completion,
    DashboardName.STUDENT_PROFILE: build_student_profile,
    DashboardName.MOMENTUM_METRICS: build_momentum_metrics,
    DashboardName.STUDENT_JOURNEY_TUTORING: build_student_journey_tutoring,
    DashboardName.STUDENT_JOURNEY_ORIENTATION: build_student_journey_orientation,
    DashboardName.STUDENT_JOURNEY_ATTENDANCE: build_student_journey_attendance,
    DashboardName.STUDENT_JOURNEY_ACTIVITIES: build_student_journey_activities,
}
# Dashboards that read a frame of their own instead of the AR cohort records: a college's own data
# joined to PDP by student, on the server. The frame read holds every cohort year, as the trend; the
# chosen year is cut from it. There's no benchmark.
# Dashboards with notes of their own above the charts, besides the small-group caution.
EXTRA_NOTES: dict[DashboardName, Callable[[DashboardContext], list[str]]] = {
    DashboardName.STUDENT_JOURNEY_ORIENTATION: lambda context: orientation_notes(
        context.frame, orientation_settings(), context.organization
    ),
    DashboardName.STUDENT_JOURNEY_ATTENDANCE: lambda context: attendance_notes(
        context.frame, context.organization
    ),
    DashboardName.STUDENT_JOURNEY_ACTIVITIES: lambda context: activities_notes(
        context.frame, context.trend_frame, activity_settings(), context.organization
    ),
}
FrameLoader = Callable[[AsyncSession, DashboardFilters], Awaitable[pl.DataFrame]]
OWN_FRAMES: dict[DashboardName, FrameLoader] = {
    DashboardName.STUDENT_JOURNEY_ORIENTATION: load_orientation_frame,
    DashboardName.STUDENT_JOURNEY_ATTENDANCE: load_attendance_frame,
    DashboardName.STUDENT_JOURNEY_ACTIVITIES: load_activities_frame,
}
# The column numbering each student for one request, in a frame with a row per class, not student.
STUDENT_NUMBER = "student_number"


def count_students(frame: pl.DataFrame) -> int:
    """Students, not rows: a frame with a row per class counts each student once."""
    if STUDENT_NUMBER in frame.columns:
        return frame[STUDENT_NUMBER].n_unique()
    return frame.height


def build_small_group_notes(student_count: int) -> list[str]:
    """A caution when so few students match that one or two of them can swing a percent."""
    if 0 < student_count < SMALL_GROUP_SIZE * 3:
        return [
            f"Only {student_count} students match. In a group this small, one or two students "
            "can move a percent a long way, so read these numbers with care."
        ]
    return []


async def build_dashboard(
    session: AsyncSession, name: DashboardName, filters: DashboardFilters
) -> Dashboard:
    if name in OWN_FRAMES:
        trend_frame = await OWN_FRAMES[name](session, filters)
        frame, benchmark_frame = in_cohort_year(trend_frame, filters), None
    else:
        frame, trend_frame, benchmark_frame = await load_dashboard_frames(session, filters)
    context = DashboardContext(
        frame=frame,
        trend_frame=trend_frame,
        benchmark_frame=benchmark_frame,
        terms=get_terms(filters.organization),
        targets=get_targets(filters.organization),
        organization=filters.organization,
    )
    stats, panels = DASHBOARD_BUILDERS[name](context)
    student_count = count_students(frame)
    return Dashboard(
        name=name,
        student_count=student_count,
        notes=build_small_group_notes(student_count) + EXTRA_NOTES.get(name, lambda _: [])(context),
        stats=stats,
        panels=panels,
    )
