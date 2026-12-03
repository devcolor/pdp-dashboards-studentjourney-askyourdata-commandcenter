"""Every dashboard has one shape: stat tiles, then panels, each saying how to draw itself.

The client draws any dashboard from this, so a new one needs no new client code.
"""

from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BaseModel, Field

from app.core.access import Permission


class DashboardName(StrEnum):
    """One per dashboard tab, named "<section>" for a section's overview or "<section>-<tab>"."""

    STUDENT_SUPPORT = "student-support"
    STUDENT_SUPPORT_CREDIT_COMPLETION = "student-support-credit-completion"
    STUDENT_SUPPORT_GATEWAY_COURSES = "student-support-gateway-courses"
    LEADERSHIP = "leadership"
    LEADERSHIP_PERSISTENCE_RETENTION = "leadership-persistence-retention"
    LEADERSHIP_TIME_TO_COMPLETION = "leadership-time-to-completion"
    STUDENT_PROFILE = "student-profile"
    MOMENTUM_METRICS = "momentum-metrics"
    STUDENT_JOURNEY_TUTORING = "student-journey-tutoring"
    STUDENT_JOURNEY_ORIENTATION = "student-journey-orientation"
    STUDENT_JOURNEY_ATTENDANCE = "student-journey-attendance"
    STUDENT_JOURNEY_ACTIVITIES = "student-journey-activities"


# Each page of the app and its tabs' dashboards, in sidebar and tab order. The API docs group the
# dashboards this way, so they read like the app. Mirrors the client's content/sections.ts.
DASHBOARD_PAGES: dict[str, list[tuple[str, DashboardName]]] = {
    "Student Overview": [
        ("Overview", DashboardName.STUDENT_PROFILE),
        ("Momentum metrics", DashboardName.MOMENTUM_METRICS),
    ],
    "Student Support": [
        ("Overview", DashboardName.STUDENT_SUPPORT),
        ("Credit completion", DashboardName.STUDENT_SUPPORT_CREDIT_COMPLETION),
        ("Gateway courses", DashboardName.STUDENT_SUPPORT_GATEWAY_COURSES),
    ],
    "Leadership": [
        ("Overview", DashboardName.LEADERSHIP),
        ("Persistence and retention", DashboardName.LEADERSHIP_PERSISTENCE_RETENTION),
        ("Time to completion", DashboardName.LEADERSHIP_TIME_TO_COMPLETION),
    ],
    "Student Journey": [
        ("Tutoring", DashboardName.STUDENT_JOURNEY_TUTORING),
        ("Orientation experience", DashboardName.STUDENT_JOURNEY_ORIENTATION),
        ("Class attendance and grades", DashboardName.STUDENT_JOURNEY_ATTENDANCE),
        ("Activities", DashboardName.STUDENT_JOURNEY_ACTIVITIES),
    ],
}

# What opening a page's dashboards needs (app/core/access.py): every tab of a page needs the same.
DASHBOARD_PAGE_PERMISSIONS: dict[str, Permission] = {
    "Student Overview": Permission.STUDENT_DASHBOARDS,
    "Student Support": Permission.STUDENT_SUPPORT_DASHBOARDS,
    "Leadership": Permission.LEADERSHIP_DASHBOARDS,
    "Student Journey": Permission.STUDENT_DASHBOARDS,
}

# The same, by dashboard.
DASHBOARD_PERMISSIONS: dict[DashboardName, Permission] = {
    name: DASHBOARD_PAGE_PERMISSIONS[page]
    for page, tabs in DASHBOARD_PAGES.items()
    for _, name in tabs
}


class DashboardFilters(BaseModel):
    """Which students a dashboard counts. Each left out means "all"."""

    organization: str | None = Field(default=None, description='Short code, e.g. "EXAMPLE_B".')
    cohort_year: int | None = Field(default=None, description="Fall of the cohort's first year.")
    cohort_term: str | None = None
    enrollment_type: str | None = None
    enrollment_intensity: str | None = None
    gender: str | None = None
    race_ethnicity: str | None = None
    age_group: str | None = None
    first_generation: bool | Literal["unknown"] | None = Field(
        default=None, description='"unknown" means the file leaves it blank.'
    )
    course_modality: str | None = None


# What each filter can be set to for one college, keyed by filter, e.g. {"gender": ["Female"]}.
FilterOptions = dict[str, list[str]]


class DashboardStat(BaseModel):
    value: str = Field(description='As shown, e.g. "76%" or "64 / 36". "—" when no students match.')
    label: str
    detail: str
    student_count: int | None = Field(
        default=None,
        description="The students the value rests on, e.g. the completers an average is over.",
    )
    hidden: bool = Field(
        default=False,
        description="Left out of a shared page: 10 or fewer students, so no value or count.",
    )


class ChartSeries(BaseModel):
    key: str
    label: str
    dashed: bool = False


class PanelBase(BaseModel):
    title: str
    caption: str | None = None
    wide: bool = Field(default=False, description="Takes the full width instead of half.")
    empty_message: str | None = Field(
        default=None,
        description='What to say when there\'s nothing to draw, instead of "No students match".',
    )


class HiddenColumn(BaseModel):
    """A column, or a trend point, left out of a shared page."""

    category: str = Field(description="The row's x_key value, e.g. an age group or a cohort.")
    series: str = Field(description="The series key.")


class TrendPanel(PanelBase):
    """A line per series across cohort years. It ignores the cohort year filter, to show a trend."""

    kind: Literal["trend"] = "trend"
    x_key: str
    series: list[ChartSeries]
    rows: list[dict[str, str | float | None]]
    student_counts: list[dict[str, int]] = Field(
        default_factory=list,
        description="Students behind each point: one per row, by series key.",
    )
    hidden: list[HiddenColumn] = Field(
        default_factory=list,
        description="Points left out of a shared page: too few students, so no value, no count.",
    )
    target: float | None = Field(
        default=None, description="A strategic-plan target, drawn as a line."
    )


class BreakdownItem(BaseModel):
    label: str
    value: float | None = Field(description="None only when hidden.")
    display: str = Field(description='As shown, e.g. "64%", or "10 or fewer students" when hidden.')
    student_count: int | None = None
    small_group: bool = Field(default=False, description="Too few students to read much into.")
    hidden: bool = Field(
        default=False,
        description="Left out of a shared page: too few students, so no value and no count.",
    )
    slot: int = Field(
        default=0, description="A pie's colour: stays with the group when filters drop others."
    )


class BarsPanel(PanelBase):
    kind: Literal["bars"] = "bars"
    items: list[BreakdownItem]
    max_value: float = Field(description="The value of a full-length bar, e.g. 100 for percents.")


class StudentGroup(BaseModel):
    label: str
    items: list[BreakdownItem]


class GroupedBarsPanel(PanelBase):
    """One measure across every student group at once, each against all students together."""

    kind: Literal["grouped_bars"] = "grouped_bars"
    groups: list[StudentGroup]
    max_value: float = Field(description="The value of a full-length bar, e.g. 100 for percents.")
    reference: float | None = Field(default=None, description="All students in this view.")
    reference_display: str | None = None
    reference_student_count: int | None = Field(
        default=None, description="The students the reference rests on."
    )


class ColumnsPanel(PanelBase):
    """Columns side by side per category, one per series, all on one percent scale."""

    kind: Literal["columns"] = "columns"
    x_key: str
    series: list[ChartSeries]
    rows: list[dict[str, str | float | None]]
    student_counts: list[dict[str, int]] = Field(
        default_factory=list,
        description="Students behind each column: one per row, by series key.",
    )
    hidden: list[HiddenColumn] = Field(
        default_factory=list,
        description="Columns left out of a shared page: too few students, so no value, no count.",
    )
    detail_key: str | None = Field(
        default=None,
        description="A key in each row whose words its tooltip adds, e.g. how many it counts.",
    )


class PiePanel(PanelBase):
    """One whole split into a few clearly different parts, adding up to 100%."""

    kind: Literal["pie"] = "pie"
    items: list[BreakdownItem]


class ProgressItem(BaseModel):
    label: str
    value: float | None = Field(description="None only when hidden.")
    display: str = Field(description='As shown, e.g. "64%", or "10 or fewer students" when hidden.')
    student_count: int | None = Field(default=None, description="Students behind the value.")
    hidden: bool = Field(
        default=False,
        description="Left out of a shared page: too few students, so no value and no count.",
    )
    target: float | None = None
    target_display: str | None = None
    benchmark: float | None = Field(default=None, description="All organizations together.")
    benchmark_display: str | None = None


class ProgressPanel(PanelBase):
    """Each measure against its target and a benchmark, like a fuel gauge."""

    kind: Literal["progress"] = "progress"
    items: list[ProgressItem]
    show_target_line: bool = Field(
        default=True, description="Whether each gauge names its target, benchmark and gap below it."
    )


DashboardPanel = Annotated[
    TrendPanel | BarsPanel | GroupedBarsPanel | ColumnsPanel | PiePanel | ProgressPanel,
    Field(discriminator="kind"),
]


class Dashboard(BaseModel):
    name: DashboardName
    student_count: int = Field(description="Students matching the filters.")
    notes: list[str] = Field(default_factory=list, description="Cautions, e.g. a small group.")
    stats: list[DashboardStat]
    panels: list[DashboardPanel]
