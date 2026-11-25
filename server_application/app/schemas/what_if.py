"""Askme What-If and Askme Planner: what to measure, the measured gap with its estimate and the work
it takes, a question read by AI, and the Student Insight a what-if saves as."""

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.chart import CollegeCode
from app.schemas.insight import AskRequest, InsightDraft, InsightRef


class WhatIfOutcome(BaseModel):
    id: str
    label: str
    definition: str


class WhatIfLever(BaseModel):
    id: str
    label: str
    group: str = Field(description="The group students move into, e.g. Completed.")
    action: str = Field(
        description="Finishes 'What if more students …?', e.g. completed gateway math."
    )
    note: str | None = Field(description="e.g. that it comes from the college's own upload.")
    plans: str | None = Field(
        description='What Askme Planner counts for it, e.g. "tutoring sessions"; empty for none.'
    )


class WhatIfOptions(BaseModel):
    outcomes: list[WhatIfOutcome]
    levers: list[WhatIfLever]
    min_group_size: int


class WhatIfRequest(BaseModel):
    college: CollegeCode
    outcome: str = Field(description="A measure id with an outcome column, e.g. retention.")
    lever: str = Field(description="A grouping id with a lever, e.g. gateway_math_year_1.")
    cohort_year: int | None = Field(
        default=None, description="The last cohort measured. Empty: the latest with an outcome."
    )
    cohorts: int = Field(
        default=1, ge=1, le=10, description="How many cohorts, up to `cohort_year`, to combine."
    )
    students: int = Field(default=0, ge=0, description="How many more move into the lever's group.")
    target: float | None = Field(
        default=None, gt=0, le=1, description="A rate to reach, 0 to 1: how many students it takes."
    )


class WhatIfGroup(BaseModel):
    label: str
    students: int
    reached: int
    rate: float = Field(description="0 to 1.")


class WhatIfRange(BaseModel):
    value: float
    low: float
    high: float


class WhatIfPlan(BaseModel):
    """Askme Planner: the work each student in the lever's group took, in the same cohorts. Moving k
    students takes about k × per_student, so the page works it out as the slider moves."""

    unit: str = Field(description='What the work is counted in, e.g. "tutoring sessions".')
    each: str = Field(description='e.g. "sessions each".')
    students: int = Field(description="The students it's measured from.")
    per_student: float | None = Field(
        description="Empty when fewer than the minimum group size are measured."
    )
    sql: str = Field(description="The read-only query the server ran.")


class WhatIfAnswer(BaseModel):
    """One cohort's measured gap, and the estimate for `students`. Rates are 0 to 1. Moving
    k students changes the rate by k × per_student (and its range), so the page can redo the
    estimate as the slider moves without asking again."""

    college: CollegeCode
    outcome: WhatIfOutcome
    lever: WhatIfLever
    cohort_year: int
    first_cohort_year: int = Field(description="The first cohort combined; cohort_year if one.")
    cohort_years: list[int] = Field(description="Every cohort with a known outcome.")
    did: WhatIfGroup
    didnt: WhatIfGroup
    unknown_students: int = Field(description="Left out: the data doesn't say which group.")
    rate: float = Field(description="Everyone's rate today.")
    gap: WhatIfRange
    clear_gap: bool = Field(
        description="The gap's whole range is above or below 0. If not, it could go either way."
    )
    per_student: WhatIfRange = Field(description="The change in rate for each student moved.")
    students: int
    estimate: WhatIfRange
    target: float | None
    students_needed: int | None = Field(
        description="For `target`: 0 if already there, empty if this lever can't get there."
    )
    plan: WhatIfPlan | None = Field(description="Empty for a lever Askme Planner doesn't count.")
    sql: str = Field(description="The read-only query the server ran.")
    measured_ms: int = Field(description="How long the query took.")


class WhatIfQuestion(AskRequest):
    """A what-if in plain English, e.g. "What if 20 more students passed gateway math?"."""


class WhatIfChoice(BaseModel):
    """A what-if as Askme What-If's choices: an outcome ("" when none is named), a lever, and how
    many more students when the question names a number."""

    model_config = ConfigDict(extra="forbid")

    outcome: str = Field(
        description="An outcome id from the What-If options; empty when none is named."
    )
    lever: str = Field(description="A lever id from the What-If options.")
    students: int | None = Field(
        description="How many more students, only when the question names a number of students."
    )


class WhatIfReading(BaseModel):
    """How the AI reads a question: ids from the options, never a result. What it sends back."""

    model_config = ConfigDict(extra="forbid")

    about_one_person: bool = Field(
        description="True when the question is about one person: then everything else is empty."
    )
    can_answer: bool = Field(description="False when no outcome and lever fit the question.")
    outcome: str = Field(
        description="An outcome id from the options; empty when the question names none or it "
        "can't answer."
    )
    lever: str = Field(description="A lever id from the options; empty when it can't answer.")
    students: int | None = Field(
        description="How many more students, only when the question names a number of students."
    )
    goal: float | None = Field(
        description="The rate the question aims for, as a percent from 1 to 100, only when it "
        "names one; otherwise null."
    )
    work: int | None = Field(
        description="An amount of the lever's planned work (its `plans`), only when the question "
        "names one, e.g. 300 for 300 tutoring sessions; otherwise null."
    )
    reason: str = Field(
        description="Why it can't answer, in one plain sentence; empty when it can."
    )


class WhatIfUnderstood(BaseModel):
    """The question read into the page's choices, for the page to measure as if they were picked:
    the numbers come from the database, never from the AI. `not_answerable` says why when no
    lever fits."""

    question: str
    outcome: str | None = Field(
        description="Empty when the question named none: the page keeps the one already chosen."
    )
    lever: str | None
    students: int | None = Field(description="Empty unless the question named how many.")
    goal: float | None = Field(
        description="0 to 1. Empty unless the question named a rate to reach."
    )
    work: int | None = Field(
        description="Empty unless the question named an amount of the lever's planned work."
    )
    not_answerable: str | None
    model: str = Field(description="The model that read it.")
    model_label: str
    skipped_models: list[str] = Field(
        description="Labels of the models tried first that AI Settings doesn't allow."
    )


class WhatIfDraftRequest(BaseModel):
    outcome: str = Field(description="A measure id with an outcome column, e.g. retention.")
    lever: str = Field(description="A grouping id with a lever, e.g. gateway_math_year_1.")


class WhatIfDraft(BaseModel):
    """The gap behind a what-if as a Student Insight: the outcome across cohort years, split by
    the lever, for every college. Ready for POST /insights; the estimate isn't kept, only the
    measured gap is."""

    insight_draft: InsightDraft
    same_query_as: InsightRef | None = Field(
        description="The published insight that already shows this gap: it couldn't be "
        "published, so open that one instead."
    )
