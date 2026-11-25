"""Metadata-only semantic review. Model confidence is a suggestion, not a probability."""

import uuid
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.insight import InsightDefinition


class ReviewStatus(BaseModel):
    available: bool
    publication_review_required: bool
    reason: str | None
    model: str


class ReviewRequest(BaseModel):
    definition: InsightDefinition | None = None
    insight_id: uuid.UUID | None = None

    @model_validator(mode="after")
    def _candidate_has_definition(self):
        if self.insight_id is not None and self.definition is None:
            raise ValueError("A candidate id requires its definition.")
        return self


class DuplicatePair(BaseModel):
    model_config = ConfigDict(extra="forbid")

    first_id: str
    second_id: str
    classification: Literal["duplicate", "related"]
    reason: str = Field(min_length=1, max_length=1500)
    confidence: Literal["high", "medium", "low"]


class ModelReview(BaseModel):
    model_config = ConfigDict(extra="forbid")

    pairs: list[DuplicatePair] = Field(max_length=500)


class ReviewItem(BaseModel):
    id: str
    question: str
    category: str
    status: str


class InsightReview(BaseModel):
    items: list[ReviewItem]
    pairs: list[DuplicatePair]
    reviewed_count: int
    model: str
    review_token: str | None
    notice: str = (
        "AI suggestions require human review. Confidence is model-reported, not a probability. "
        "No insights were changed; no suggestions does not guarantee there are no duplicates."
    )
