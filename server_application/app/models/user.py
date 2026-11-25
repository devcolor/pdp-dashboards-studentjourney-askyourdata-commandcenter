"""The people at the college: who they are, what roles they hold, and whether they have access.

One college per instance, so there's no organization column. Command Center › People manages them;
sign-in reads them. A person is never deleted: they're deactivated, with a reason, so the activity
log can always say who did what. Their status moves only through the server's actions
(services/people.py), never by editing it directly.
"""

from datetime import datetime
from enum import StrEnum
from typing import Any

from sqlalchemy import CheckConstraint, Index, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.access import AiFeature
from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.db.types import JsonDocument


class UserStatus(StrEnum):
    # Invited, but hasn't set a password yet.
    PENDING = "pending"
    # Has access.
    ACTIVE = "active"
    # Access taken away; `deactivation` says by whom and why. Can be reactivated.
    DEACTIVATED = "deactivated"


_STATUSES = ", ".join(f"'{each}'" for each in UserStatus)


class User(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "users"
    __table_args__ = (CheckConstraint(f"status IN ({_STATUSES})", name="status"),)

    name: Mapped[str] = mapped_column(String(120))
    # How they sign in. Stored trimmed and lowercased; unique however it's written.
    email: Mapped[str] = mapped_column(String(254))
    # An Argon2 hash, never the password. Empty until they set one.
    password_hash: Mapped[str | None] = mapped_column(String(255))
    # Their roles (app/core/access.py: Role), such as ["Analyst", "SuperAdmin"].
    roles: Mapped[list[str]] = mapped_column(JsonDocument)
    status: Mapped[str] = mapped_column(String(16), index=True)
    # Whether they've been given Askme with AI (app/core/access.py: AiFeature). SuperAdmins always
    # have it.
    askme_with_ai: Mapped[bool]
    password_set_at: Mapped[datetime | None]
    last_signed_in_at: Mapped[datetime | None]
    deactivated_at: Mapped[datetime | None]
    # While deactivated: {deactivated_by_id, deactivated_by_label, reason}. Empty otherwise.
    deactivation: Mapped[dict[str, Any] | None] = mapped_column(JsonDocument)

    def has_ai_feature(self, feature: AiFeature) -> bool:
        return bool(getattr(self, feature.value))

    def set_ai_feature(self, feature: AiFeature, on: bool) -> None:
        setattr(self, feature.value, on)


Index("uq_users_lower_email", func.lower(User.email), unique=True)
