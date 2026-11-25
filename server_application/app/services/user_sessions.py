"""End a person's signed-in sessions: when they're deactivated, or set a new password with a link.

Its own module, needing only the models, so services/people.py and services/access_links.py can use
it without importing services/auth.py (which imports them).
"""

import uuid
from datetime import UTC, datetime

from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.session import SessionEndReason, UserSession


async def end_sessions(session: AsyncSession, user_id: uuid.UUID, reason: SessionEndReason) -> None:
    """End every session of theirs that hasn't ended yet. The caller commits."""
    await session.execute(
        update(UserSession)
        .where(UserSession.user_id == user_id, UserSession.ended_at.is_(None))
        .values(ended_at=datetime.now(UTC), end_reason=reason)
    )
