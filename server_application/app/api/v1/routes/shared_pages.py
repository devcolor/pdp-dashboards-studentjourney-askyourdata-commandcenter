"""Share a dashboard page by link, open what a link holds, and revoke one."""

import uuid

from fastapi import APIRouter, Depends, HTTPException, status

from app.api.dependencies import ActorDep, SessionDep, require
from app.core.access import Permission
from app.schemas.shared_page import SharedPageCreate, SharedPageCreated, SharedPageRead
from app.services import shared_pages as service

router = APIRouter(prefix="/shared-pages", tags=["Shared pages"])


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require(Permission.SHARE))],
    responses={403: {"description": "A tab the person's roles don't open"}},
)
async def create_shared_page(
    payload: SharedPageCreate, session: SessionDep, actor: ActorDep
) -> SharedPageCreated:
    """Freeze a page's tabs as they are now, with its filters, and return the link's token. Only
    tabs the person can open themselves."""
    return await service.create_shared_page(session, payload, actor)


@router.get("/{token}")
async def read_shared_page(token: str, session: SessionDep, actor: ActorDep) -> SharedPageRead:
    """What a link holds. Anyone with the token can read it until it expires, signed in or not."""
    shared = await service.read_shared_page(session, token, actor)
    if shared is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "This link isn't here, or it has expired.")
    return shared


@router.post(
    "/{shared_page_id}/revoke",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require(Permission.SHARE))],
    responses={403: {"description": "Neither the person who made it nor a SuperAdmin"}},
)
async def revoke_shared_page(
    shared_page_id: uuid.UUID, session: SessionDep, actor: ActorDep
) -> None:
    """Stop a link working at once: it then answers as if it had expired. By the link's id (as
    Usage & Activity lists it), never its token. The person who made it, or a SuperAdmin."""
    if not await service.revoke_shared_page(session, shared_page_id, actor):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "There's no such link.")
