"""Command Center: where SuperAdmins decide who can do what at their college."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from pydantic import AwareDatetime

from app.api.dependencies import ActorDep, SessionDep, require
from app.core.access import ACCESS_AREAS, ROLE_DESCRIPTIONS, AiFeature, Permission, Role
from app.models.access_link import AccessLinkKind
from app.models.user import UserStatus
from app.schemas.access_link import AccessLinkCreated, AccessLinkRead, PersonInvite
from app.schemas.ai_settings import AiFeatureRequest, AiSettingsRead, AiSettingsUpdate
from app.schemas.command_center import AccessAreaRead, AccessRead, RoleRead
from app.schemas.people import PeoplePage, PersonRead, PersonUpdate, ReasonRequest
from app.schemas.usage import ActiveSharedPages, ActivityGroup, ActivityPage, QuestionsPage
from app.services import access_links, ai_settings, people, usage

router = APIRouter(
    prefix="/command-center",
    tags=["Command Center"],
    # SuperAdmins only: 401 signed out, 403 for the other roles.
    dependencies=[Depends(require(Permission.COMMAND_CENTER))],
)


@router.get("/access")
async def read_access() -> AccessRead:
    """The roles, and what each can use. A person can use whatever any of their roles allows."""
    return AccessRead(
        roles=[RoleRead(name=role, description=ROLE_DESCRIPTIONS[role]) for role in Role],
        areas=[AccessAreaRead.model_validate(area) for area in ACCESS_AREAS],
    )


@router.get("/people")
async def list_people(
    session: SessionDep,
    q: Annotated[str | None, Query(max_length=120, description="In their name or email.")] = None,
    status_filter: Annotated[UserStatus | None, Query(alias="status")] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
) -> PeoplePage:
    """One page of the college's people, by name."""
    return await people.list_people(
        session, search=q, status=status_filter, page=page, page_size=page_size
    )


@router.post("/people", status_code=status.HTTP_201_CREATED)
async def invite_person(
    payload: PersonInvite, session: SessionDep, actor: ActorDep
) -> AccessLinkCreated:
    """Add someone, pending, with an invite link (`409` if the email is taken). The token is in
    this answer only: send them the link yourself."""
    return await people.invite_person(session, payload, actor)


@router.post("/people/{person_id}/invite", status_code=status.HTTP_201_CREATED)
async def send_invite_link(
    person_id: uuid.UUID, session: SessionDep, actor: ActorDep
) -> AccessLinkCreated:
    """A new invite link for someone who hasn't set a password yet, replacing their last one
    (`409` unless they're pending)."""
    return await people.send_link(session, person_id, AccessLinkKind.INVITE, actor)


@router.post("/people/{person_id}/reset", status_code=status.HTTP_201_CREATED)
async def send_reset_link(
    person_id: uuid.UUID, session: SessionDep, actor: ActorDep
) -> AccessLinkCreated:
    """A link to set a new password, replacing their last one (`409` unless they're active).
    Their current password keeps working until they set the new one."""
    return await people.send_link(session, person_id, AccessLinkKind.RESET, actor)


@router.patch("/people/{person_id}")
async def update_person(
    person_id: uuid.UUID, payload: PersonUpdate, session: SessionDep, actor: ActorDep
) -> PersonRead:
    """Change a person's name, email or roles (`409` if the email is taken, or if it would leave
    fewer than two active SuperAdmins)."""
    return await people.update_person(session, person_id, payload, actor)


@router.post("/people/{person_id}/ai-features/{feature}")
async def set_ai_feature(
    person_id: uuid.UUID,
    feature: AiFeature,
    payload: AiFeatureRequest,
    session: SessionDep,
    actor: ActorDep,
) -> PersonRead:
    """Give a person an AI feature, or take it from them (`409` when taking it from a SuperAdmin,
    who always keeps it)."""
    return await people.set_ai_feature(session, person_id, feature, payload.on, actor)


@router.post("/people/{person_id}/deactivate")
async def deactivate_person(
    person_id: uuid.UUID, payload: ReasonRequest, session: SessionDep, actor: ActorDep
) -> PersonRead:
    """Take a person's access away, saying why (`409` if they already are deactivated, or if it
    would leave fewer than two active SuperAdmins)."""
    return await people.deactivate_person(session, person_id, payload.reason, actor)


@router.post("/people/{person_id}/reactivate")
async def reactivate_person(
    person_id: uuid.UUID, payload: ReasonRequest, session: SessionDep, actor: ActorDep
) -> PersonRead:
    """Give a deactivated person their access back, with their roles, saying why (`409` if they
    aren't deactivated)."""
    return await people.reactivate_person(session, person_id, payload.reason, actor)


@router.get("/links")
async def list_open_links(session: SessionDep) -> list[AccessLinkRead]:
    """Invite and reset links that still work, newest first. Never their tokens."""
    return await access_links.list_open_links(session)


@router.post("/links/{link_id}/cancel", status_code=status.HTTP_204_NO_CONTENT)
async def cancel_link(link_id: uuid.UUID, session: SessionDep, actor: ActorDep) -> None:
    """Stop a link working at once. Cancelling one that already doesn't work changes nothing."""
    await access_links.cancel_link(session, link_id, actor)


@router.get("/ai-settings")
async def read_ai_settings(session: SessionDep) -> AiSettingsRead:
    """The college's AI switch, its allowed models, and who has each AI feature."""
    return await ai_settings.read_settings(session)


@router.patch("/ai-settings")
async def update_ai_settings(
    payload: AiSettingsUpdate, session: SessionDep, actor: ActorDep
) -> AiSettingsRead:
    """Turn AI on or off for the whole college, or choose its allowed models (`422` for a model
    that isn't in the list)."""
    return await ai_settings.update_settings(session, payload, actor)


@router.get("/activity")
async def list_activity(
    session: SessionDep,
    group: ActivityGroup | None = None,
    since: Annotated[
        AwareDatetime | None, Query(description="From this moment on, with its time zone.")
    ] = None,
    before: Annotated[
        AwareDatetime | None, Query(description="Up to this moment, not including it.")
    ] = None,
    reference: Annotated[
        uuid.UUID | None,
        Query(description="The Reference an error message gave: the rows about it."),
    ] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
) -> ActivityPage:
    """One page of the activity log, newest first: who did what, and when. Never student rows."""
    return await usage.list_activity(
        session,
        group=group,
        since=since,
        before=before,
        reference=reference,
        page=page,
        page_size=page_size,
    )


@router.get("/shared-pages")
async def list_active_shared_pages(session: SessionDep) -> ActiveSharedPages:
    """Share links that still open, newest first, with how often each was opened. Never their
    tokens. Revoke one with `POST /shared-pages/{id}/revoke`."""
    return await usage.list_active_shared_pages(session)


@router.get("/questions")
async def list_questions(
    session: SessionDep,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 10,
) -> QuestionsPage:
    """Questions no Top Insight answered, most asked first: for Insight Builder to answer."""
    return await usage.list_questions(session, page=page, page_size=page_size)
