"""One-time links a SuperAdmin sends so a person can set their password: an invite for someone new,
a reset for someone who has access.

Only the token's SHA-256 hash is stored, never the token: the SuperAdmin sees the token once, when
the link is made. A link works once, for LINK_LIFETIME (services/access_links.py), and stops
working when it's used, cancelled, replaced by a newer one, or its person is deactivated.
"""

import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import CheckConstraint, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class AccessLinkKind(StrEnum):
    # For a pending person: they set their first password and become active.
    INVITE = "invite"
    # For an active person: they set a new password. The old one works until then.
    RESET = "reset"


_KINDS = ", ".join(f"'{each}'" for each in AccessLinkKind)


class AccessLink(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "access_links"
    __table_args__ = (CheckConstraint(f"kind IN ({_KINDS})", name="kind"),)

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    kind: Mapped[str] = mapped_column(String(16))
    # Hex SHA-256 of the token. The token is random and long, so a fast hash is safe to look up.
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime]
    used_at: Mapped[datetime | None]
    cancelled_at: Mapped[datetime | None]
    # Who made it: a user's id once sign-in exists (empty for Anonymous), and their name.
    created_by_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    created_by_label: Mapped[str] = mapped_column(String(120))
