"""Askme: the published Student Insights, and a question answered from the one it asks. No AI
writes an analysis here."""

from fastapi import APIRouter, HTTPException, status

from app.api.dependencies import ActorDep, SessionDep
from app.core.config import settings
from app.db.session import engine
from app.schemas.insight import AskRequest, AskResponse, InsightMatch, InsightSummary
from app.services import insights as service

router = APIRouter(prefix="/askme", tags=["Askme"])


@router.get("/insights")
async def list_insights(session: SessionDep) -> list[InsightSummary]:
    """Published insights, by category: Askme › Top Insights."""
    return await service.list_published(session)


@router.post("/ask")
async def ask(payload: AskRequest, session: SessionDep, actor: ActorDep) -> AskResponse:
    """AI may match a question to a published insight; it never generates an analysis here."""
    if settings.database_engine != "postgresql":
        raise HTTPException(status.HTTP_501_NOT_IMPLEMENTED, "Saved insights need PostgreSQL.")
    matches: list[InsightMatch] = []
    answer = await service.ask(
        session, engine, payload.question, payload.college, actor=actor, match_out=matches
    )
    matching = matches[0] if matches else None
    if answer is None:
        reason = (
            f"matching_{matching.status}"
            if matching and matching.status in ("ambiguous", "unavailable", "disabled")
            else "no_saved_insight"
        )
        await service.record_unanswered(
            session, payload.question, payload.college, actor, reason=reason
        )
    return AskResponse(answer=answer, match=matching)
