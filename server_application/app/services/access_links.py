"""One-time links to set a password: invites for someone new, resets for someone with access.

The server keeps the rules, whatever the page shows:
- A link's token is shown once, when it's made; only its SHA-256 hash is stored.
- A link works once, for LINK_LIFETIME. A person has at most one open link: a new one cancels the
  last, and deactivating them cancels theirs.
- The password must meet the rules (services/passwords.py); it's kept only as an Argon2 hash.
- During a reset the old password keeps working until the new one is set, so starting a reset
  can't lock anyone out. Setting it ends every session signed in with the old one.
- Every change is logged (services/activity.py) in the same transaction, by the link's id, never
  its token.
"""

import asyncio
import hashlib
import secrets
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.service_errors import ServiceError
from app.models.access_link import AccessLink, AccessLinkKind
from app.models.session import SessionEndReason
from app.models.user import User, UserStatus
from app.schemas.access_link import AccessLinkCreated, AccessLinkPreview, AccessLinkRead
from app.services.activity import Actor, record_activity
from app.services.passwords import hash_password, unmet_password_rules
from app.services.user_sessions import end_sessions

LINK_LIFETIME = timedelta(hours=48)


class AccessLinkError(ServiceError):
    """A link that can't be used as asked; the message is for whoever is using it."""


class LinkNotFound(AccessLinkError):
    """Unknown, used, cancelled or expired: all answer alike, so a link says nothing about why."""

    status_code = 404


async def issue_link(
    session: AsyncSession, person: User, kind: AccessLinkKind, actor: Actor
) -> AccessLinkCreated:
    """A new link for the person, cancelling any open one. The caller commits."""
    await cancel_open_links(session, person, actor, why="replaced")
    token = secrets.token_urlsafe(32)
    link = AccessLink(
        user_id=person.id,
        kind=kind,
        token_hash=_hash(token),
        expires_at=datetime.now(UTC) + LINK_LIFETIME,
        created_by_id=actor.id,
        created_by_label=actor.label,
    )
    session.add(link)
    await session.flush()
    await session.refresh(link)
    _log(session, actor, "created", link, person)
    return AccessLinkCreated(link=_read(link, person), token=token)


async def cancel_open_links(session: AsyncSession, person: User, actor: Actor, why: str) -> None:
    """Stop the person's open links working. The caller commits."""
    links = await session.scalars(
        select(AccessLink).where(
            AccessLink.user_id == person.id,
            AccessLink.used_at.is_(None),
            AccessLink.cancelled_at.is_(None),
        )
    )
    for link in links:
        if _is_open(link):
            link.cancelled_at = datetime.now(UTC)
            _log(session, actor, "cancelled", link, person, why=why)


async def list_open_links(session: AsyncSession) -> list[AccessLinkRead]:
    """Every link that still works, newest first."""
    rows = await session.execute(
        select(AccessLink, User)
        .join(User, AccessLink.user_id == User.id)
        .where(AccessLink.used_at.is_(None), AccessLink.cancelled_at.is_(None))
        .order_by(AccessLink.created_at.desc(), AccessLink.id.desc())
    )
    return [_read(link, person) for link, person in rows if _is_open(link)]


async def cancel_link(session: AsyncSession, link_id: uuid.UUID, actor: Actor) -> None:
    """Stop one link working. Cancelling a link that already doesn't work changes nothing."""
    link = await session.get(AccessLink, link_id)
    if link is None:
        raise LinkNotFound("There's no such link.")
    if not _is_open(link):
        return
    person = await session.get_one(User, link.user_id)
    link.cancelled_at = datetime.now(UTC)
    _log(session, actor, "cancelled", link, person, why="cancelled")
    await session.commit()


async def preview_link(session: AsyncSession, token: str) -> AccessLinkPreview:
    """Who the link is for, so the page can greet them."""
    link, person = await _open_link(session, token)
    return AccessLinkPreview(
        kind=AccessLinkKind(link.kind),
        name=person.name,
        email=person.email,
        roles=person.roles,
        expires_at=link.expires_at,
    )


async def set_password(session: AsyncSession, token: str, password: str) -> None:
    """Use the link: keep the password's hash, and give a pending person access. Once only."""
    link, person = await _open_link(session, token, lock=True)
    if unmet := unmet_password_rules(password):
        raise AccessLinkError(f"The password needs: {', '.join(unmet).lower()}.")
    now = datetime.now(UTC)
    # Argon2 is slow on purpose; hash off the event loop so other requests aren't held up.
    person.password_hash = await asyncio.to_thread(hash_password, password)
    person.password_set_at = now
    if person.status == UserStatus.PENDING:
        person.status = UserStatus.ACTIVE
    # Whoever signed in with the old password is signed out.
    await end_sessions(session, person.id, SessionEndReason.PASSWORD_CHANGED)
    link.used_at = now
    # The person with the link is the one acting, whoever is signed in.
    _log(session, Actor(id=person.id, label=person.name), "used", link, person)
    await session.commit()


async def _open_link(
    session: AsyncSession, token: str, *, lock: bool = False
) -> tuple[AccessLink, User]:
    """The link and its person, if it still works. `lock` holds the link's row until the commit
    (PostgreSQL), so the same link used twice at once can only succeed once."""
    query = select(AccessLink).where(AccessLink.token_hash == _hash(token))
    link = await session.scalar(query.with_for_update() if lock else query)
    person = link and await session.get(User, link.user_id)
    if (
        link is None
        or person is None
        or not _is_open(link)
        or person.status == UserStatus.DEACTIVATED
    ):
        raise LinkNotFound("This link doesn't work: it was used, cancelled or has expired.")
    return link, person


def _is_open(link: AccessLink) -> bool:
    return (
        link.used_at is None and link.cancelled_at is None and link.expires_at > datetime.now(UTC)
    )


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _read(link: AccessLink, person: User) -> AccessLinkRead:
    return AccessLinkRead(
        id=link.id,
        kind=AccessLinkKind(link.kind),
        person_id=person.id,
        person_name=person.name,
        person_email=person.email,
        created_at=link.created_at,
        expires_at=link.expires_at,
        created_by_label=link.created_by_label,
    )


def _log(
    session: AsyncSession, actor: Actor, verb: str, link: AccessLink, person: User, **details: str
) -> None:
    record_activity(
        session,
        actor,
        f"access_link.{verb}",
        "access_link",
        link.id,
        details={"kind": link.kind, "person_id": str(person.id), "name": person.name, **details},
    )
