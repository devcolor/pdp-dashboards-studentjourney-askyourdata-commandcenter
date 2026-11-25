"""Askme with AI: one switch, given per person in AI Settings, opens Askme Analyst and
Askme What-If. It is checked here once, for every endpoint under /askme-with-ai."""

from fastapi import APIRouter, Depends

from app.api.dependencies import SessionDep, require_ai_feature
from app.api.v1.routes import askme_analyst, what_if
from app.core.access import AiFeature
from app.schemas.ai_settings import AskmeWithAiStatus
from app.services import ai_settings, question_rules

router = APIRouter(
    prefix="/askme-with-ai",
    tags=["Askme with AI"],
    dependencies=[Depends(require_ai_feature(AiFeature.ASKME_WITH_AI))],
)


@router.get("/status")
async def askme_with_ai_status(session: SessionDep) -> AskmeWithAiStatus:
    """Whether each tab can use AI right now, and if not why (`server_off`, `ai_off`,
    `models_not_allowed` or `api_key`), so its page can say so before anyone asks; and the
    identifier check every question box runs before sending."""
    return AskmeWithAiStatus(
        analyst=await ai_settings.readiness(session, ai_settings.ASKME_ANALYST),
        what_if=await ai_settings.readiness(session, ai_settings.ASKME_WHAT_IF),
        identifier_pattern=question_rules.IDENTIFIER_PATTERN,
        identifier_warning=question_rules.IDENTIFIER_WARNING,
    )


router.include_router(askme_analyst.router)
router.include_router(what_if.router)
