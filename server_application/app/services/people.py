"""Command Center › People and People Directory: invite people, find them, change their name, email
and roles, give or take each AI feature, send them a link to set their password, deactivate them
and reactivate them.

The server keeps the rules, whatever the page shows:
- Emails are trimmed and lowercased, and no two people share one.
- A college always keeps at least MIN_SUPER_ADMINS active SuperAdmins, so it can't lock itself out:
  demoting or deactivating the one that would go below it is refused.
- Status moves only here: an invite adds a pending person, who becomes active by setting their
  password (services/access_links.py); deactivating needs a reason, kept on the person, and cancels
  their open link and ends their signed-in sessions; reactivating needs one too, kept in the
  activity log, and makes them active (they sign in again).
- Invite links are for pending people, reset links for active ones.
- Askme with AI, the one AI switch (Askme Analyst and Askme What-If), is
  given per person, to anyone. Analysts and SuperAdmins have it by default, and SuperAdmins always
  keep it.
- Every change is logged (services/activity.py) in the same transaction.
"""

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.access import AI_FEATURE_LABELS, AiFeature, Role, ai_features_by_role
from app.core.service_errors import ServiceError
from app.models.access_link import AccessLinkKind
from app.models.activity import ActivityLog
from app.models.session import SessionEndReason
from app.models.user import User, UserStatus
from app.schemas.access_link import AccessLinkCreated, PersonInvite
from app.schemas.people import PeoplePage, PersonRead, PersonUpdate
from app.services import access_links
from app.services.activity import Actor, record_activity
from app.services.user_sessions import end_sessions

MIN_SUPER_ADMINS = 2


class PeopleError(ServiceError):
    """A change People can't make; the message is for the SuperAdmin."""


class NotFound(PeopleError):
    status_code = 404


class Conflict(PeopleError):
    status_code = 409


def new_person(
    name: str,
    email: str,
    roles: list[Role],
    status: UserStatus,
    ai_features: dict[AiFeature, bool | None] | None = None,
) -> User:
    """A person to add. Each AI feature left out (or None) follows their roles: Analysts and
    SuperAdmins have it. SuperAdmins always keep it."""
    person = User(
        name=name.strip(),
        email=normalize_email(email),
        roles=[str(role) for role in Role if role in roles],
        status=status,
    )
    chosen = ai_features or {}
    for feature in AiFeature:
        choice = chosen.get(feature)
        by_role = ai_features_by_role(roles) if choice is None else choice
        person.set_ai_feature(feature, Role.SUPER_ADMIN in roles or by_role)
    return person


def normalize_email(email: str) -> str:
    return email.strip().lower()


async def list_people(
    session: AsyncSession,
    *,
    search: str | None,
    status: UserStatus | None,
    page: int,
    page_size: int,
) -> PeoplePage:
    """One page of people, by name, whose name or email has `search` in it."""
    matching = select(User)
    if search and search.strip():
        words = search.strip().lower()
        matching = matching.where(
            or_(
                func.lower(User.name).contains(words, autoescape=True),
                User.email.contains(words, autoescape=True),
            )
        )
    if status is not None:
        matching = matching.where(User.status == status)
    total = await session.scalar(select(func.count()).select_from(matching.subquery())) or 0
    people = list(
        await session.scalars(
            matching.order_by(func.lower(User.name), User.id)
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    )
    last_logged = await _last_logged(session, [person.id for person in people])
    return PeoplePage(
        people=[
            PersonRead.model_validate(person).model_copy(
                update={
                    "last_active_at": _latest(person.last_signed_in_at, last_logged.get(person.id))
                }
            )
            for person in people
        ],
        total=total,
        page=page,
        page_size=page_size,
        active_super_admins=len(await _active_super_admin_ids(session)),
        min_super_admins=MIN_SUPER_ADMINS,
    )


async def invite_person(
    session: AsyncSession, payload: PersonInvite, actor: Actor
) -> AccessLinkCreated:
    """Add someone, pending, with a link to set their password."""
    await _require_unused_email(session, normalize_email(payload.email))
    person = new_person(
        payload.name,
        payload.email,
        payload.roles,
        UserStatus.PENDING,
        {feature: getattr(payload, feature.value) for feature in AiFeature},
    )
    session.add(person)
    await session.flush()
    _log(session, actor, "invited", person, roles=person.roles)
    created = await access_links.issue_link(session, person, AccessLinkKind.INVITE, actor)
    await session.commit()
    return created


async def send_link(
    session: AsyncSession, person_id: uuid.UUID, kind: AccessLinkKind, actor: Actor
) -> AccessLinkCreated:
    """A new invite link for a pending person, or a reset link for an active one. It replaces
    their open link, if they have one."""
    person = await _person(session, person_id)
    wanted = UserStatus.PENDING if kind == AccessLinkKind.INVITE else UserStatus.ACTIVE
    if person.status != wanted:
        raise Conflict(
            f"{person.name} is {person.status}: "
            + (
                "only people who haven't set a password yet get an invite link."
                if kind == AccessLinkKind.INVITE
                else "only active people get a reset link."
            )
        )
    created = await access_links.issue_link(session, person, kind, actor)
    await session.commit()
    return created


async def update_person(
    session: AsyncSession, person_id: uuid.UUID, payload: PersonUpdate, actor: Actor
) -> PersonRead:
    """Change only what's sent: name, email or roles. Nothing changed, nothing logged."""
    person = await _person(session, person_id)
    changes: dict[str, dict[str, Any]] = {}
    if payload.name is not None and payload.name != person.name:
        changes["name"] = {"from": person.name, "to": payload.name}
        person.name = payload.name
    if payload.email is not None:
        email = normalize_email(payload.email)
        if email != person.email:
            await _require_unused_email(session, email)
            changes["email"] = {"from": person.email, "to": email}
            person.email = email
    if payload.roles is not None:
        roles = [str(role) for role in Role if role in payload.roles]
        if roles != person.roles:
            if Role.SUPER_ADMIN not in roles:
                await _require_super_admins_without(session, person, "no longer be a SuperAdmin")
            changes["roles"] = {"from": person.roles, "to": roles}
            person.roles = roles
            # SuperAdmins always keep every AI feature.
            if Role.SUPER_ADMIN in roles:
                for feature in AiFeature:
                    person.set_ai_feature(feature, True)
    if changes:
        _log(session, actor, "updated", person, changes=changes)
        await _save(session, person)
    return PersonRead.model_validate(person)


async def set_ai_feature(
    session: AsyncSession, person_id: uuid.UUID, feature: AiFeature, on: bool, actor: Actor
) -> PersonRead:
    """Give someone an AI feature, or take it from them. SuperAdmins always keep each one. Nothing
    changed, nothing logged."""
    person = await _person(session, person_id)
    if not on and Role.SUPER_ADMIN in person.roles:
        raise Conflict(
            f"{person.name} is a SuperAdmin, and SuperAdmins always keep "
            f"{AI_FEATURE_LABELS[feature]}."
        )
    if on != getattr(person, feature.value):
        person.set_ai_feature(feature, on)
        _log(session, actor, "ai_feature_changed", person, feature=feature, on=on)
        await _save(session, person)
    return PersonRead.model_validate(person)


async def deactivate_person(
    session: AsyncSession, person_id: uuid.UUID, reason: str, actor: Actor
) -> PersonRead:
    """Take their access away, saying why. Their roles are kept, for if they come back."""
    person = await _person(session, person_id)
    if person.status == UserStatus.DEACTIVATED:
        raise Conflict(f"{person.name} is already deactivated.")
    await _require_super_admins_without(session, person, "be deactivated")
    person.deactivation = {
        "deactivated_by_id": str(actor.id) if actor.id else None,
        "deactivated_by_label": actor.label,
        "reason": reason,
    }
    person.status = UserStatus.DEACTIVATED
    person.deactivated_at = datetime.now(UTC)
    await access_links.cancel_open_links(session, person, actor, why="deactivated")
    await end_sessions(session, person.id, SessionEndReason.DEACTIVATED)
    _log(session, actor, "deactivated", person, reason=reason)
    await _save(session, person)
    return PersonRead.model_validate(person)


async def reactivate_person(
    session: AsyncSession, person_id: uuid.UUID, reason: str, actor: Actor
) -> PersonRead:
    """Give their access back, with the roles they had, saying why."""
    person = await _person(session, person_id)
    if person.status != UserStatus.DEACTIVATED:
        raise Conflict(f"{person.name} isn't deactivated.")
    person.status = UserStatus.ACTIVE
    person.deactivated_at = None
    person.deactivation = None
    _log(session, actor, "reactivated", person, reason=reason)
    await _save(session, person)
    return PersonRead.model_validate(person)


async def _last_logged(
    session: AsyncSession, person_ids: list[uuid.UUID]
) -> dict[uuid.UUID, datetime]:
    """When each person last did something the activity log records. Empty until sign-in: until
    then everything is done by Anonymous."""
    if not person_ids:
        return {}
    rows = await session.execute(
        select(ActivityLog.actor_id, func.max(ActivityLog.occurred_at))
        .where(ActivityLog.actor_id.in_(person_ids))
        .group_by(ActivityLog.actor_id)
    )
    return {actor_id: occurred_at for actor_id, occurred_at in rows}


def _latest(*moments: datetime | None) -> datetime | None:
    known = [moment for moment in moments if moment is not None]
    return max(known, default=None)


async def _person(session: AsyncSession, person_id: uuid.UUID) -> User:
    person = await session.get(User, person_id)
    if person is None:
        raise NotFound("There's no such person.")
    return person


async def _require_unused_email(session: AsyncSession, email: str) -> None:
    if await session.scalar(select(User.id).where(func.lower(User.email) == email)):
        raise Conflict(f"Someone already uses {email}.")


async def _active_super_admin_ids(session: AsyncSession) -> set[uuid.UUID]:
    """Active SuperAdmins, the ones who can run Command Center. Their rows are locked until the
    change commits (PostgreSQL), so two SuperAdmins removed at once can't both pass the check.
    Counted here rather than in SQL: one college's people are few, and it reads the same on
    PostgreSQL and SQLite."""
    rows = await session.execute(
        select(User.id, User.roles).where(User.status == UserStatus.ACTIVE).with_for_update()
    )
    return {row.id for row in rows if Role.SUPER_ADMIN in row.roles}


async def _require_super_admins_without(session: AsyncSession, person: User, change: str) -> None:
    """Refuse a change that would leave fewer than MIN_SUPER_ADMINS active SuperAdmins."""
    super_admins = await _active_super_admin_ids(session)
    if person.id in super_admins and len(super_admins) - 1 < MIN_SUPER_ADMINS:
        raise Conflict(
            f"{person.name} can't {change}: a college keeps at least {MIN_SUPER_ADMINS} active"
            " SuperAdmins, so it can't be locked out of Command Center."
        )


def _log(session: AsyncSession, actor: Actor, verb: str, person: User, **details: Any) -> None:
    record_activity(
        session,
        actor,
        f"person.{verb}",
        "user",
        person.id,
        details={"name": person.name, **details},
    )


async def _save(session: AsyncSession, person: User) -> None:
    """Commit, then read back what the database set (the times)."""
    await session.commit()
    await session.refresh(person)
