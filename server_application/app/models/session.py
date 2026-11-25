"""Signed-in sessions: one row per sign-in, found again by the cookie the browser sends back.

Only the token's SHA-256 hash is kept, never the token, the same as access links. A session works
until it expires or ends, and while its person stays active: services/auth.py reads the person
again on every request. The IP address and browser are kept here and nowhere else: unlike the
activity log, this table has no analyst view.
"""

import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import CheckConstraint, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, UUIDPrimaryKeyMixin


class SessionEndReason(StrEnum):
    # The person signed out.
    SIGNED_OUT = "signed_out"
    # A SuperAdmin deactivated them.
    DEACTIVATED = "deactivated"
    # They set a new password with a reset link.
    PASSWORD_CHANGED = "password_changed"


_REASONS = ", ".join(f"'{each}'" for each in SessionEndReason)


class UserSession(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "sessions"
    __table_args__ = (CheckConstraint(f"end_reason IN ({_REASONS})", name="end_reason"),)

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    # Hex SHA-256 of the cookie's token. The token is random and long, so a fast hash is safe.
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    last_seen_at: Mapped[datetime] = mapped_column(server_default=func.now())
    expires_at: Mapped[datetime]
    ended_at: Mapped[datetime | None]
    end_reason: Mapped[str | None] = mapped_column(String(32))
    # The address the API saw. Behind the Next.js forwarding that's the app server, until we know
    # which forwarded header to trust (plan: iteration 9b).
    ip: Mapped[str | None] = mapped_column(String(45))
    user_agent: Mapped[str | None] = mapped_column(String(512))
