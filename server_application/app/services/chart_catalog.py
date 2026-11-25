"""What a chart can be built from, in plain words: the only pieces chart SQL is written from.

Each measure and grouping reads `ar_cohort_records`, the dashboards' records, through the analyst
views. Insights store these ids, never their SQL, so:
- an id never changes and is never removed: a label can be renamed freely, since insights show
  the label of the day; one that's no longer wanted is retired (gone from the menus, still built
  for the insights that use it); one whose meaning changes becomes a new id (`..._v2`) and the old
  one is retired. chart_catalog_ids.txt lists every id there has been, and a test fails if one goes.
"""

from dataclasses import dataclass
from typing import Literal

from app.mock_data.cohort_records import INSTITUTION_IDS
from app.services.dashboard_measures import SMALL_GROUP_SIZE

MeasureKind = Literal["rate", "count", "share"]
ChartKind = Literal["line", "columns", "stacked", "bars", "pie"]
Intent = Literal["trend", "compare", "rank", "parts"]


@dataclass(frozen=True)
class Measure:
    """A number worked out per group: a rate out of 100, a count of students, or each group's share
    of all the students (shares across a chart, or within each point when split, add up to 100)."""

    id: str
    label: str
    definition: str
    kind: MeasureKind
    # SQL for the value. A share's is written by the builder: it depends on the chart's grouping.
    rate: str
    # SQL for how many students the value is out of, so small groups can be left out.
    base: str
    retired: bool = False
    # The yes/no column behind a rate: set on the outcomes Askme What-If can move.
    outcome_column: str | None = None
    # Words a question about that outcome uses, most specific first: the Student Insight a what-if
    # saves as is found by them.
    outcome_keywords: tuple[str, ...] = ()


@dataclass(frozen=True)
class Plan:
    """What Askme Planner turns a lever's students into: the work each student takes, measured in
    the college's own data. `per_cohort` is read-only SQL over the analyst views returning, for each
    cohort year, the students it counts and the work they took ({college} is filled in)."""

    unit: str  # "tutoring sessions"
    each: str  # "sessions each"
    per_cohort: str


@dataclass(frozen=True)
class Lever:
    """What Askme What-If moves students into: the group's name as the grouping writes it, and what
    moving there means in words, finishing "What if more students …?". `versus` is the group it's
    compared with, as the grouping writes it, and `keywords` the words a question about it uses,
    most specific first: both for the Student Insight a what-if saves as. `plan` is what Askme
    Planner counts for it, when the college's data says how much each student takes."""

    group: str
    action: str
    versus: str
    keywords: tuple[str, ...]
    plan: Plan | None = None


@dataclass(frozen=True)
class Grouping:
    """A way to group students: across the chart, or split into series."""

    id: str
    label: str
    # SQL for the group's name.
    value: str
    # Cohort years read best as a line.
    is_time: bool = False
    # Something the reader should know, e.g. which colleges have the data.
    note: str | None = None
    retired: bool = False
    # Set only on what a college can change, never on who students are (gender, race, age, first
    # generation).
    lever: Lever | None = None


def _percent(column: str) -> str:
    return f"round(avg(({column})::int) * 100)"


def _yes_no(column: str, yes: str, no: str) -> str:
    return f"CASE WHEN {column} THEN '{yes}' WHEN NOT {column} THEN '{no}' ELSE 'Unknown' END"


MEASURES: dict[str, Measure] = {
    measure.id: measure
    for measure in (
        Measure(
            "retention",
            "Retention",
            "Students still enrolled at the same college the next fall.",
            "rate",
            _percent("retained_next_year"),
            "count(retained_next_year)",
            outcome_column="retained_next_year",
            outcome_keywords=("retention", "retained", "come back", "came back"),
        ),
        Measure(
            "persistence",
            "Persistence",
            "Students still enrolled anywhere the next fall.",
            "rate",
            _percent("persisted_next_year"),
            "count(persisted_next_year)",
            outcome_column="persisted_next_year",
            outcome_keywords=("persistence", "persist", "still enrolled"),
        ),
        Measure(
            "stopped_out",
            "Stopped out",
            "Students not enrolled anywhere the next fall.",
            "rate",
            _percent("NOT persisted_next_year"),
            "count(persisted_next_year)",
        ),
        Measure(
            "gateway_math",
            "Gateway math, year 1",
            "Students who completed a gateway math course in their first year.",
            "rate",
            _percent("completed_gateway_math_year_1"),
            "count(completed_gateway_math_year_1)",
        ),
        Measure(
            "gateway_english",
            "Gateway English, year 1",
            "Students who completed a gateway English course in their first year.",
            "rate",
            _percent("completed_gateway_english_year_1"),
            "count(completed_gateway_english_year_1)",
        ),
        Measure(
            "credit_completion",
            "Credit completion, year 1",
            "Credits earned out of credits attempted in the first year.",
            "rate",
            "round(sum(credits_earned_year_1) / nullif(sum(credits_attempted_year_1), 0) * 100)",
            "count(credits_attempted_year_1)",
        ),
        Measure(
            "share",
            "Share of students",
            "Each group's share of all the students in the chart, out of 100.",
            "share",
            "",
            "count(*)",
        ),
        Measure(
            "students",
            "Number of students",
            "How many students are in each group.",
            "count",
            "count(*)",
            "count(*)",
        ),
    )
}

GROUPINGS: dict[str, Grouping] = {
    grouping.id: grouping
    for grouping in (
        Grouping("cohort_year", "Cohort year", "cohort_year::text", is_time=True),
        Grouping("cohort_term", "Starting term", "cohort_term"),
        Grouping("enrollment_type", "New or transfer", "enrollment_type"),
        Grouping(
            "enrollment_intensity",
            "Full- or part-time",
            "enrollment_intensity",
            lever=Lever(
                "Full-Time",
                "enrolled full-time in their first term",
                "Part-Time",
                ("full-time", "full time", "part-time", "part time"),
            ),
        ),
        Grouping("gender", "Gender", "gender"),
        Grouping("race_ethnicity", "Race and ethnicity", "race_ethnicity"),
        Grouping("age_group", "Age when starting", "age_group"),
        Grouping(
            "first_generation",
            "First generation",
            _yes_no("first_generation", "First generation", "Not first generation"),
        ),
        Grouping("course_modality", "How they took classes", "course_modality"),
        Grouping(
            "tutored",
            "Tutored in year 1",
            _yes_no("tutored_year_1", "Tutored", "Not tutored"),
            note="From each college's own tutoring upload.",
            lever=Lever(
                "Tutored",
                "were tutored in year 1",
                "Not tutored",
                ("tutoring", "tutored", "tutor"),
                # The same rows that make a student tutored: their sessions in their first year.
                Plan(
                    "tutoring sessions",
                    "sessions each",
                    "SELECT left(cohort, 4)::int AS cohort_year,"
                    " count(DISTINCT student_key) AS students,"
                    " sum(sessions_attended) AS work"
                    " FROM tutoring_participation"
                    " WHERE organization = {college} AND in_year_1"
                    " GROUP BY 1 ORDER BY 1",
                ),
            ),
        ),
        Grouping(
            "gateway_math_year_1",
            "Gateway math in year 1",
            _yes_no("completed_gateway_math_year_1", "Completed", "Not completed"),
            lever=Lever(
                "Completed",
                "completed gateway math in year 1",
                "Not completed",
                ("gateway math", "math"),
            ),
        ),
        Grouping(
            "gateway_english_year_1",
            "Gateway English in year 1",
            _yes_no("completed_gateway_english_year_1", "Completed", "Not completed"),
            lever=Lever(
                "Completed",
                "completed gateway English in year 1",
                "Not completed",
                ("gateway english", "english"),
            ),
        ),
        Grouping(
            "credits_12_year_1",
            "12 or more credits earned in year 1",
            "CASE WHEN credits_earned_year_1 >= 12 THEN '12 or more'"
            " WHEN credits_earned_year_1 < 12 THEN 'Under 12' ELSE 'Unknown' END",
            lever=Lever(
                "12 or more",
                "earned 12 or more credits in year 1",
                "Under 12",
                ("12 or more credits", "12 credits", "credits"),
            ),
        ),
    )
}

# Each college has its own instance, so a chart shows one college: no "All colleges", no College
# group. Three share this proof of concept's database, so a chart or question names its college.
COLLEGES: dict[str, str] = {
    "EXAMPLE_B": "Example College B",
    "EXAMPLE_A": "Example College A",
    "MOCK": "MockCollege",
}
assert set(COLLEGES) == set(INSTITUTION_IDS), "Every college the data has, and only those."

# Groups with fewer students than this are left out, as on the dashboards.
MIN_GROUP_SIZE = SMALL_GROUP_SIZE
# Up to this many measures side by side, or split groups: their colors stay easy to tell apart.
MAX_SERIES = 3
# Lines differ by solid and dashed only, so a line chart holds two.
MAX_LINES = 2
# A pie stays readable up to this many slices.
MAX_PIE_SLICES = 6

CHART_KINDS: dict[ChartKind, tuple[str, str]] = {
    "line": ("Line", "change over time"),
    "columns": ("Columns", "comparing groups side by side"),
    "stacked": ("Stacked bars", "how the parts of a whole change over time"),
    "bars": ("Bars", "ranking many groups"),
    "pie": ("Pie", "the parts of a whole"),
}

# What a chart should show: it picks the recommended chart, and the others offered, in order. No
# "one number": a single figure is an answer, not a chart, and Askme gives it.
INTENTS: dict[Intent, tuple[str, str, tuple[ChartKind, ...]]] = {
    "trend": (
        "Change over time",
        "Has the share of women in our student body changed?",
        ("line", "stacked", "columns"),
    ),
    "compare": (
        "Compare groups",
        "Do part-time students come back less often?",
        ("columns", "bars"),
    ),
    "rank": ("Rank groups", "Which groups complete the fewest credits?", ("bars",)),
    "parts": ("Parts of a whole", "How many female and male students do we have?", ("pie", "bars")),
}
