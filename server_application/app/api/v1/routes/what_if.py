"""Askme What-If: an outcome's measured gap across a lever, and what moving students could mean.
Part of Askme with AI: the switch opens all of it, and its AI only reads a question into the page's
choices."""

from fastapi import APIRouter, Depends, HTTPException, status

from app.api.dependencies import ActorDep, SessionDep, require
from app.core.access import Permission
from app.core.config import settings
from app.db.session import engine
from app.schemas.what_if import (
    WhatIfAnswer,
    WhatIfDraft,
    WhatIfDraftRequest,
    WhatIfOptions,
    WhatIfQuestion,
    WhatIfRequest,
    WhatIfUnderstood,
)
from app.services import what_if as service
from app.services import what_if_ai

# Under /askme-with-ai, which checks the switch; for those who see Student Overview too: the same
# students' outcomes, compared across a lever.
router = APIRouter(
    prefix="/what-if", dependencies=[Depends(require(Permission.STUDENT_DASHBOARDS))]
)


@router.get("/options")
async def what_if_options() -> WhatIfOptions:
    """The outcomes and levers a what-if can use, from the chart catalog."""
    return service.options()


@router.post("/measure", responses={400: {"description": "An unknown id, or too few students"}})
async def measure(payload: WhatIfRequest, session: SessionDep, actor: ActorDep) -> WhatIfAnswer:
    """One cohort's gap in the outcome between the lever's groups, from the college's latest
    data, and the estimate for `students` moved. No AI. Logged as `what_if.measured`."""
    if settings.database_engine != "postgresql":
        raise HTTPException(status.HTTP_501_NOT_IMPLEMENTED, "Askme What-If needs PostgreSQL.")
    return await service.measure(engine, session, actor, payload)


@router.post(
    "/insight-draft",
    responses={400: {"description": "An unknown id, or no category for a draft yet"}},
)
async def insight_draft(payload: WhatIfDraftRequest, session: SessionDep) -> WhatIfDraft:
    """The what-if's gap as a Student Insight draft (the outcome across cohort years, split by the
    lever), ready for POST /insights. Nothing is saved or run here, and no AI."""
    return await service.insight_draft(session, payload)


@router.post(
    "/understand",
    responses={
        400: {"description": "The question names a student"},
        502: {"description": "The AI service failed (`ai_failed`); the message says what to do"},
        503: {"description": "AI can't be used: `code` says why, e.g. server_off or ai_off"},
    },
)
async def understand(
    payload: WhatIfQuestion, session: SessionDep, actor: ActorDep
) -> WhatIfUnderstood:
    """The question read into an outcome, a lever and maybe a number of students, for the page to
    measure with POST …/what-if/measure. Only the question and the options' names are sent to the
    AI. Logged as `what_if.asked`, or `what_if.ai_failed`."""
    return await what_if_ai.understand(session, payload, actor)
