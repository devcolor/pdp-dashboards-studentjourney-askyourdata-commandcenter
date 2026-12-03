"""Whether AI answers at this college right now, for every page. Open to all: it says nothing
private, and pages hide their AI parts when it's off. Command Center › AI Settings decides it."""

from fastapi import APIRouter

from app.api.dependencies import SessionDep
from app.schemas.ai_settings import AiStatusRead
from app.services import ai_settings

router = APIRouter(tags=["AI"])


@router.get("/ai-status")
async def read_ai_status(session: SessionDep) -> AiStatusRead:
    """On only when both the server (`ASK_AI_ENABLED`) and the college have AI on."""
    return await ai_settings.read_status(session)
