"""Askme Analyst: a question in plain English, answered as an insight to save.

The AI writes only a recipe (InsightDefinition), never an answer: the server runs the recipe for
the college the way the Insight Builder previews one, so the chart, its query and the filled-in
bullets are exactly what the saved insight will show.
"""

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.insight import (
    AskRequest,
    InsightDefinition,
    InsightDraft,
    InsightPreview,
    InsightRef,
    QuestionText,
)
from app.schemas.what_if import WhatIfChoice


class AskmeAnalystRequest(AskRequest):
    """A question about the college's students, in plain English."""


class SimilarRequest(BaseModel):
    """A question, checked against the Student Insights there are before AI is asked."""

    question: QuestionText


class SimilarAnswer(BaseModel):
    similar: InsightRef | None = Field(
        description="The insight the question sounds like, or empty when it sounds like none."
    )


class DraftReply(BaseModel):
    """What the AI sends back: a recipe for the question, or why it can't be charted."""

    model_config = ConfigDict(extra="forbid")

    about_one_person: bool = Field(
        description="True when the question is about one person: then everything else is empty."
    )
    can_chart: bool = Field(description="False when no chart from the catalog or SQL fits.")
    reason: str = Field(description="Why it can't be charted; empty when it can.")
    category: str = Field(description="One of the existing category names, exactly as given.")
    insight: InsightDefinition | None = Field(description="The recipe; empty when it can't chart.")
    what_if: WhatIfChoice | None = Field(
        description="Set when the question is a what-if: Askme What-If answers it, not a recipe."
    )


class AskmeAnalystAnswer(BaseModel):
    """The answer (chart and bullets), the exact query that ran, and the insight to save."""

    question: str
    college: str
    answer: InsightPreview | None = Field(
        description="The recipe run for the college: its chart (with the SQL that ran) and bullets."
    )
    insight_draft: InsightDraft | None = Field(
        description="Empty when the question can't become an insight; `not_an_insight` says why."
    )
    not_an_insight: str | None = None
    same_query_as: InsightRef | None = Field(
        default=None,
        description="The published insight that already runs the draft's query: it couldn't be "
        "published, so open that one instead.",
    )
    what_if: WhatIfChoice | None = Field(
        default=None,
        description="The question is a what-if: open Askme What-If with these choices.",
    )
    model: str = Field(description="The model that wrote the recipe, by its id.")
    model_label: str = Field(description="Its name, for showing it: 'Claude Sonnet 5.5'.")
