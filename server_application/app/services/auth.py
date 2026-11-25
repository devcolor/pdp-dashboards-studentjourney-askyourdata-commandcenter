"""Sign-in: check an email and password, start a session, end it, and say whose session a cookie is.

The server keeps the rules, whatever the page shows:
- A wrong email and a wrong password get the same answer and take as long: an unknown email still
  checks a password (services/passwords.py), so neither says whether someone has an account.
- Only active people sign in. Pending people haven't set a password yet; deactivated people have no
  access, and get the same answer as a wrong password.
- After SIGN_IN_FAILURES_ALLOWED failures for one email within SIGN_IN_FAILURE_WINDOW_MINUTES,
  sign-in for that email waits (429) until the oldest failure is out of the window. A pause, not a
  lock: the account itself never locks. It counts by email whether or not anyone has it, so a
  429 doesn't reveal an account either.
- The cookie holds the session's token; the server keeps only its SHA-256 hash, as for access links.
- A session works until it's signed out, SESSION_MAX_HOURS pass, or it goes SESSION_IDLE_MINUTES
  without a request, and only while its person stays active: the person is read again on every
  request, so their roles and status always apply now. Deactivating someone or setting a new
  password with a link ends their sessions (services/user_sessions.py).
- Signing in and out is logged with the person as actor; a failure, with Anonymous as actor, by a
  hash of the email (never the email) and, for someone who has it, their name. The log never holds
  a password, an IP address or a browser: those two are kept on the session row only, which
  analysts can't read.
"""

import asyncio
import hashlib
import math
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.access import AiFeature, permissions_for
from app.core.config import settings
from app.core.service_errors import ServiceError
from app.models.activity import ActivityLog
from app.models.session import SessionEndReason, UserSession
from app.models.user import User, UserStatus
from app.schemas.auth import MeRead
from app.services.activity import ANONYMOUS, Actor, record_activity
from app.services.passwords import hash_password, needs_rehash, verify_password
from app.services.people import normalize_email

SIGNED_IN = "auth.signed_in"
SIGNED_OUT = "auth.signed_out"
SIGN_IN_FAILED = "auth.sign_in_failed"

# The browser's description of itself, cut to what the session row keeps.
_USER_AGENT_LENGTH = 512
# A session's last request is written at most this often, not on every request.
_SEEN_EVERY = timedelta(minutes=1)


class SignInRefused(ServiceError):
    """A wrong email, a wrong password, or someone who can't sign in: all answer alike."""

    status_code = 401


class TooManyFailures(ServiceError):
    status_code = 429


class NotSignedIn(ServiceError):
    status_code = 401


@dataclass(frozen=True)
class SignedIn:
    """A new session: the token goes in the cookie, which stops at `expires_at`."""

    token: str
    expires_at: datetime


async def sign_in(
    session: AsyncSession, email: str, password: str, *, ip: str | None, user_agent: str | None
) -> SignedIn:
    """Start a session for an active person whose password matches."""
    email_key = _hash(normalize_email(email))
    person = await session.scalar(
        select(User).where(func.lower(User.email) == normalize_email(email))
    )
    await _refuse_after_too_many_failures(session, email_key, person)
    # Argon2 is slow on purpose; check off the event loop so other requests aren't held up.
    matches = await asyncio.to_thread(
        verify_password, person.password_hash if person else None, password
    )
    if person is None or not matches or person.status != UserStatus.ACTIVE:
        details = {"name": person.name} if person else {}
        record_activity(session, ANONYMOUS, SIGN_IN_FAILED, "sign_in", email_key, details=details)
        await session.commit()
        raise SignInRefused("That email and password don't match.")
    if person.password_hash and needs_rehash(person.password_hash):
        person.password_hash = await asyncio.to_thread(hash_password, password)

    now = datetime.now(UTC)
    token = secrets.token_urlsafe(32)
    expires_at = now + timedelta(hours=settings.SESSION_MAX_HOURS)
    session.add(
        UserSession(
            user_id=person.id,
            token_hash=_hash(token),
            expires_at=expires_at,
            ip=ip,
            user_agent=(user_agent or "")[:_USER_AGENT_LENGTH] or None,
        )
    )
    person.last_signed_in_at = now
    record_activity(session, _actor(person), SIGNED_IN, "user", person.id)
    await session.commit()
    return SignedIn(token=token, expires_at=expires_at)


async def sign_out(session: AsyncSession, token: str | None) -> None:
    """End the session the token is for. Without one that works, there's nothing to end."""
    found = await _working_session(session, token)
    if found is None:
        return
    user_session, person = found
    user_session.ended_at = datetime.now(UTC)
    user_session.end_reason = SessionEndReason.SIGNED_OUT
    record_activity(session, _actor(person), SIGNED_OUT, "user", person.id)
    await session.commit()


async def actor_for(session: AsyncSession, token: str | None) -> Actor:
    """Who the token says is asking: its person, or Anonymous when it doesn't work. A working
    session's last request is brought up to date, at most once a minute."""
    found = await _working_session(session, token)
    if found is None:
        return ANONYMOUS
    user_session, person = found
    now = datetime.now(UTC)
    if now - user_session.last_seen_at >= _SEEN_EVERY:
        user_session.last_seen_at = now
        await session.commit()
    return _actor(person)


async def me(session: AsyncSession, actor: Actor) -> MeRead:
    """The signed-in person and what they can do."""
    person = await session.get(User, actor.id) if actor.id else None
    if person is None:
        raise NotSignedIn("You're not signed in.")
    return MeRead(
        id=person.id,
        name=person.name,
        email=person.email,
        roles=person.roles,
        permissions=sorted(actor.permissions),
        ai_features=[f for f in AiFeature if person.has_ai_feature(f)],
    )


async def _refuse_after_too_many_failures(
    session: AsyncSession, email_key: str, person: User | None
) -> None:
    """Refuse (429) while the email has had too many failures within the window. Failures before
    the person's last successful sign-in don't count: they got in since."""
    window = timedelta(minutes=settings.SIGN_IN_FAILURE_WINDOW_MINUTES)
    now = datetime.now(UTC)
    since = now - window
    if person is not None and person.last_signed_in_at and person.last_signed_in_at > since:
        since = person.last_signed_in_at
    failures, oldest = (
        await session.execute(
            select(func.count(), func.min(ActivityLog.occurred_at)).where(
                ActivityLog.action == SIGN_IN_FAILED,
                ActivityLog.subject_id == email_key,
                ActivityLog.occurred_at > since,
            )
        )
    ).one()
    if failures < settings.SIGN_IN_FAILURES_ALLOWED:
        return
    minutes = max(1, math.ceil((oldest + window - now).total_seconds() / 60))
    raise TooManyFailures(
        "Too many failed sign-ins with this email. "
        f"Try again in {minutes} minute{'' if minutes == 1 else 's'}."
    )


async def _working_session(
    session: AsyncSession, token: str | None
) -> tuple[UserSession, User] | None:
    """The token's session and its person, if the session works and the person is active."""
    if not token:
        return None
    found = (
        await session.execute(
            select(UserSession, User)
            .join(User, UserSession.user_id == User.id)
            .where(UserSession.token_hash == _hash(token))
        )
    ).first()
    if found is None:
        return None
    user_session, person = found
    now = datetime.now(UTC)
    if (
        user_session.ended_at is not None
        or user_session.expires_at <= now
        or now - user_session.last_seen_at > timedelta(minutes=settings.SESSION_IDLE_MINUTES)
        or person.status != UserStatus.ACTIVE
    ):
        return None
    return user_session, person


def _actor(person: User) -> Actor:
    return Actor(
        id=person.id,
        label=person.name,
        roles=tuple(person.roles),
        permissions=permissions_for(person.roles),
        ai_features=frozenset(f for f in AiFeature if person.has_ai_feature(f)),
    )


def _hash(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()
