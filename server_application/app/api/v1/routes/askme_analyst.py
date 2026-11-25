"""Askme Analyst: a question answered as an insight draft, for analysts."""

import asyncio
import json
import logging
from collections.abc import AsyncIterator
from typing import Any

from fastapi import APIRouter, HTTPException, Request, status
from fastapi.responses import StreamingResponse

from app.api.dependencies import ActorDep, SessionDep
from app.core.config import settings
from app.core.service_errors import ServiceError
from app.db.session import SessionLocal, engine
from app.schemas.askme_analyst import AskmeAnalystRequest, SimilarAnswer, SimilarRequest
from app.services import ai_settings
from app.services import askme_analyst as service

logger = logging.getLogger(__name__)

# Under /askme-with-ai, which checks the switch. Saving its draft (POST /insights) still needs
# insights.edit.
router = APIRouter(prefix="/analyst")


@router.post("/similar")
async def similar_insight(payload: SimilarRequest, session: SessionDep) -> SimilarAnswer:
    """The published Student Insight the question sounds like, by its keywords, before
    AI is asked: no AI, no cost. Asking anyway is logged with it."""
    return SimilarAnswer(similar=await service.find_similar(session, payload.question))


@router.post("/stream")
async def askme_analyst_stream(
    payload: AskmeAnalystRequest, request: Request, actor: ActorDep
) -> StreamingResponse:
    """The question's answer for the college (chart and bullets), the exact query that ran, and an
    insight draft ready for POST /insights: AI writes the recipe, the server runs it. As NDJSON, one
    line per step as it starts:
    `{"type": "step", "step": "writing" | "running" | "checking", "attempt": 1}`, then
    `{"type": "complete", "result": …}` (an AskmeAnalystAnswer), or
    `{"type": "error", "status": 503, "message": "…", "reason": "ai_off"}`, `reason` only when
    AI can't be used. No draft, with the reason, when the question can't become an insight.
    Cache-Control: no-store."""
    if settings.database_engine != "postgresql":
        raise HTTPException(status.HTTP_501_NOT_IMPLEMENTED, "Askme Analyst needs PostgreSQL.")

    async def events() -> AsyncIterator[str]:
        lines: asyncio.Queue[dict[str, Any] | None] = asyncio.Queue()

        async def step(name: service.Step, attempt: int) -> None:
            await lines.put({"type": "step", "step": name, "attempt": attempt})

        async def answer() -> None:
            try:
                # Its own session: the request's closes once the response starts.
                async with SessionLocal() as session:
                    result = await service.ask(
                        session, engine, payload.question, payload.college, actor, on_step=step
                    )
                await lines.put({"type": "complete", "result": result.model_dump(mode="json")})
            except ai_settings.AiUnavailable as error:
                await lines.put(_error_line(error) | {"reason": error.reason})
            except ServiceError as error:
                await lines.put(_error_line(error))
            except Exception:
                logger.exception("Askme Analyst's stream failed")
                message = "Askme Analyst ran into a problem. Try again."
                await lines.put({"type": "error", "status": 500, "message": message})
            finally:
                await lines.put(None)

        work = asyncio.create_task(answer())
        try:
            while (line := await lines.get()) is not None:
                if await request.is_disconnected():
                    break
                yield json.dumps(line) + "\n"
        finally:
            work.cancel()

    return StreamingResponse(
        events(), media_type="application/x-ndjson", headers={"Cache-Control": "no-store"}
    )


def _error_line(error: ServiceError) -> dict[str, Any]:
    return {"type": "error", "status": error.status_code, "message": str(error)}
