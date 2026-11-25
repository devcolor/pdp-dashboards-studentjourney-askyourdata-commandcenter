"""Insights: an answered question's recipe, Top Insights' list, what Askme gets back, and what the
Insight Builder reads and writes."""

import re
import uuid
from datetime import datetime
from typing import Annotated, Any, Literal, Self

from pydantic import BaseModel, Field, StringConstraints, model_validator

from app.schemas.chart import ChartResult, ChartSpec, CollegeCode
from app.services.chart_catalog import ChartKind

COLLEGE_PLACEHOLDER = "{college}"

# What SQL doesn't run: a line comment, a block comment, quoted text or a quoted name, and
# $tag$ text $tag$.
_NOT_RUN = re.compile(
    r"--[^\n]*|/\*.*?\*/|'(?:[^']|'')*'|\"(?:[^\"]|\"\")*\"|(\$[A-Za-z_]*\$).*?\1", re.DOTALL
)


def names_the_college(sql: str) -> bool:
    """Whether {college} stands in the SQL itself, not in a comment or quoted text, where it would
    be filled in but filter nothing. It checks the placeholder is live, not what it's used for:
    the query still has to compare it. The Insight Builder's client mirrors it
    (lib/insight-builder.ts)."""
    return COLLEGE_PLACEHOLDER in _NOT_RUN.sub(" ", sql)


class SqlChart(BaseModel):
    """A handwritten query and how to draw it, for what the chart catalog can't build."""

    sql_query: str = Field(
        description="Read-only SQL over the analyst views returning x, value and optionally "
        "series. {college} stands for the college's code, filled in when it runs."
    )
    kind: ChartKind
    x_label: str
    value_label: str = Field(description="The line's name when the SQL returns no series.")
    unit: Literal["%", "students"]
    fields: list[str] = Field(description="The data it reads, in plain words: 'Fields used'.")
    notes: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _names_the_college(self) -> Self:
        if not names_the_college(self.sql_query):
            raise ValueError(
                "The SQL must filter by {college} in the query itself, not in a comment or in "
                "quotes, so each college sees only its own."
            )
        return self


class InsightDefinition(BaseModel):
    """An insight's recipe, stored in `insights.definition`: one strategy or one query."""

    question: str = Field(min_length=1, description="The question as Top Insights lists it.")
    title: str = Field(min_length=1, description="The chart's title, without the college.")
    keywords: list[str] = Field(
        min_length=1, description="Words that pick this insight when they appear in a question."
    )
    bullets: list[str] = Field(
        min_length=1,
        max_length=3,
        description="Sentences with {placeholders} filled from its rows (services/insights.py).",
    )
    chart: ChartSpec | None = Field(
        default=None, description="The strategy: catalog ids the server writes the SQL from."
    )
    sql: SqlChart | None = Field(
        default=None, description="Handwritten SQL, for what no strategy can show."
    )

    @model_validator(mode="after")
    def _one_way_to_answer(self) -> Self:
        if (self.chart is None) == (self.sql is None):
            raise ValueError("An insight has a strategy (chart) or a query (sql): exactly one.")
        return self


class InsightSummary(BaseModel):
    """One published insight, as Top Insights lists it."""

    id: uuid.UUID
    category: str
    question: str
    title: str


# A question as people type it: trimmed, and not empty or overlong.
QuestionText = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)
]


class AskRequest(BaseModel):
    question: QuestionText
    college: CollegeCode


class InsightAnswer(BaseModel):
    """An insight's answer for one college: from a published insight in Askme, or Askme
    Analyst's."""

    insight_id: uuid.UUID | None = Field(description="Empty for a preview.")
    question: str
    college: CollegeCode
    chart: ChartResult | None = Field(description="Empty when it needs an analyst's attention.")
    bullets: list[str]
    needs_attention: str | None = Field(
        default=None, description="Why it couldn't be answered as written, for an analyst."
    )
    computed_at: datetime | None
    data_updated_at: datetime | None
    source: Literal["insight", "ai"] = Field(
        default="insight", description="A published insight, or Askme Analyst's answer."
    )


class InsightMatch(BaseModel):
    """AI finds a saved recipe; it never writes its answer."""

    status: Literal["matched", "unmatched", "ambiguous", "unavailable", "disabled"]
    method: Literal["exact", "keywords", "ai", "none"]
    message: str
    candidates: list[InsightSummary] = Field(default_factory=list, max_length=3)


class AskResponse(BaseModel):
    answer: InsightAnswer | None = Field(
        description="The published insight's answer; empty when none answers the question."
    )
    match: InsightMatch | None = None


# The Insight Builder

InsightStatus = Literal["draft", "published", "retired"]
CategoryName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
Position = Annotated[int, Field(ge=1, description="Its place in the list, from 1.")]


class InsightRead(BaseModel):
    """One insight, whatever its status, as the Insight Builder lists it."""

    id: uuid.UUID
    category_id: uuid.UUID
    category: str
    status: InsightStatus
    source: Literal["analyst", "ai"]
    sort_order: int
    definition: dict[str, Any] = Field(
        description="As stored: an old recipe the schema no longer accepts is still shown."
    )
    needs_attention: str | None = Field(
        description="Why it can't be published as it is, or empty when it can be."
    )
    created_by: str
    updated_by: str
    created_at: datetime
    updated_at: datetime


class InsightCreate(BaseModel):
    """A new insight, saved as a draft."""

    category_id: uuid.UUID
    definition: InsightDefinition
    source: Literal["analyst", "ai"] = Field(
        default="analyst", description="Who wrote the recipe: an analyst, or AI (Askme Analyst)."
    )


class InsightDraft(InsightCreate):
    """Ready for POST /insights as it is, saved as a draft: from Askme Analyst (written by AI),
    or from Askme What-If (built from the chart catalog)."""

    category: str = Field(description="The category's name, for showing it.")


class InsightRef(BaseModel):
    """A published Student Insight, by its question: one a question sounds like, or one a draft's
    query repeats."""

    id: uuid.UUID
    question: str


class InsightUpdate(BaseModel):
    """What changes: only the fields sent. Publishing runs it for every college first."""

    category_id: uuid.UUID | None = None
    definition: InsightDefinition | None = None
    status: InsightStatus | None = None
    position: Position | None = Field(default=None, description="Its place in its category.")
    review_token: str | None = Field(default=None, max_length=20000)
    acknowledge_duplicates: bool = False


class PreviewDefinition(InsightDefinition):
    """A recipe being written, previewed from its chart alone: the data comes first, and its words
    and bullets are written from what it shows."""

    question: str = ""
    title: str = Field(default="", description="Empty: the chart's own title.")
    keywords: list[str] = Field(default_factory=list)
    bullets: list[str] = Field(default_factory=list, max_length=3)


class InsightPreviewRequest(BaseModel):
    definition: PreviewDefinition
    college: CollegeCode


class ChartNumber(BaseModel):
    """One number a bullet can use, with what it says for the college now."""

    group: str = Field(description="What it's about: the chart, a line, or two lines compared.")
    label: str = Field(description="Which number, in plain words: 'Latest value'.")
    token: str = Field(description="What a bullet holds for it, without braces: 'latest:English'.")
    text: str = Field(description="What it reads as now: '62%', 'up 8 points', '2024'.")


class WrittenBullet(BaseModel):
    """One bullet as written, and how it reads for the college now."""

    template: str
    text: str | None = Field(description="Filled in; empty when it can't be, or is left out.")
    problem: str | None = Field(default=None, description="Why it can't be filled: to fix.")
    note: str | None = Field(
        default=None, description="Why this college's answer leaves it out: too few students."
    )


class InsightPreview(InsightAnswer):
    """A recipe's answer as Askme would show it, with what writing its bullets needs: the numbers
    the chart offers, and how each bullet reads. A bullet that can't be filled keeps the chart."""

    numbers: list[ChartNumber] = Field(default_factory=list)
    written_bullets: list[WrittenBullet] = Field(default_factory=list)


class InsightCategoryRead(BaseModel):
    id: uuid.UUID
    name: str
    sort_order: int
    insight_count: int = Field(description="Insights in it, retired ones too: 0 can be deleted.")


class InsightCategoryCreate(BaseModel):
    name: CategoryName


class InsightCategoryUpdate(BaseModel):
    name: CategoryName | None = None
    position: Position | None = None
