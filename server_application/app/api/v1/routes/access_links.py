"""Public: open an invite or reset link, and set a password with it. The token is the only key."""

from fastapi import APIRouter, status

from app.api.dependencies import SessionDep
from app.schemas.access_link import AccessLinkPreview, PasswordSet
from app.services import access_links

router = APIRouter(prefix="/access-links", tags=["Access links"])


@router.get("/{token}")
async def preview_link(token: str, session: SessionDep) -> AccessLinkPreview:
    """Who the link is for (`404` if it was used, cancelled or has expired)."""
    return await access_links.preview_link(session, token)


@router.post("/{token}", status_code=status.HTTP_204_NO_CONTENT)
async def set_password(token: str, payload: PasswordSet, session: SessionDep) -> None:
    """Set the password and use up the link (`422` if the password breaks a rule, `404` if the
    link doesn't work). A pending person becomes active."""
    await access_links.set_password(session, token, payload.password)
