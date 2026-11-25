"""The Insight Builder: every insight and category, written, previewed, published and retired."""

import uuid

from fastapi import APIRouter, Depends, status

from app.api.dependencies import ActorDep, SessionDep, require
from app.core.access import Permission
from app.db.session import engine
from app.schemas.insight import (
    InsightCategoryCreate,
    InsightCategoryRead,
    InsightCategoryUpdate,
    InsightCreate,
    InsightPreview,
    InsightPreviewRequest,
    InsightRead,
    InsightUpdate,
)
from app.schemas.insight_review import InsightReview, ReviewRequest, ReviewStatus
from app.services import insight_library as service
from app.services import insight_review

# Insight Builder's: for those who edit insights (Analysts and SuperAdmins); reading the published
# ones (GET /insights) stays open, in routes/insights.py.
router = APIRouter(
    tags=["Ask Your Data"], dependencies=[Depends(require(Permission.EDIT_INSIGHTS))]
)


@router.get("/insights/review-status")
async def review_status(session: SessionDep) -> ReviewStatus:
    return await insight_review.status(session)


@router.post("/insights/review")
async def review_insights(
    payload: ReviewRequest, session: SessionDep, actor: ActorDep
) -> InsightReview:
    """Review saved FAQ definitions only; never deletes, merges or rewrites insights."""
    return await insight_review.review(session, payload, actor)


@router.get("/insights/library")
async def list_library(session: SessionDep) -> list[InsightRead]:
    """Every insight, drafts and retired ones too, by category and place."""
    return await service.list_library(session)


@router.post("/insights", status_code=status.HTTP_201_CREATED)
async def create_insight(
    payload: InsightCreate, session: SessionDep, actor: ActorDep
) -> InsightRead:
    """Save a new insight as a draft, last in its category."""
    return await service.create_insight(session, payload, actor)


@router.patch("/insights/{insight_id}")
async def update_insight(
    insight_id: uuid.UUID, payload: InsightUpdate, session: SessionDep, actor: ActorDep
) -> InsightRead:
    """Change, move, publish or retire an insight. Publishing runs it for every college first
    (`422` naming the college that can't answer it)."""
    return await service.update_insight(session, engine, insight_id, payload, actor)


@router.post("/insights/preview")
async def preview_insight(payload: InsightPreviewRequest, session: SessionDep) -> InsightPreview:
    """A recipe's answer for one college, as Askme would show it, saved nowhere, with the
    numbers its chart offers and how each bullet reads."""
    return await service.preview(session, engine, payload)


@router.get("/insight-categories")
async def list_categories(session: SessionDep) -> list[InsightCategoryRead]:
    """Every category in its place, with how many insights are in it."""
    return await service.list_categories(session)


@router.post("/insight-categories", status_code=status.HTTP_201_CREATED)
async def create_category(
    payload: InsightCategoryCreate, session: SessionDep, actor: ActorDep
) -> InsightCategoryRead:
    """Add a category, listed last (`409` if the name is taken)."""
    return await service.create_category(session, payload, actor)


@router.patch("/insight-categories/{category_id}")
async def update_category(
    category_id: uuid.UUID, payload: InsightCategoryUpdate, session: SessionDep, actor: ActorDep
) -> InsightCategoryRead:
    """Rename or move a category."""
    return await service.update_category(session, category_id, payload, actor)


@router.delete("/insight-categories/{category_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_category(category_id: uuid.UUID, session: SessionDep, actor: ActorDep) -> None:
    """Delete a category with nothing in it (`409` while it holds insights, retired ones too)."""
    await service.delete_category(session, category_id, actor)
