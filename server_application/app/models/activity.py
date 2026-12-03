"""The activity log: who did what, and when. Command Center › Usage & Activity reads it.

Append-only: a row is written in the same transaction as what it records (services/activity.py),
so there's never a change without its row or a row without its change. It never holds student rows
or share-link tokens, only what was done to what.
"""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import ForeignKey, Index, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, UUIDPrimaryKeyMixin
from app.db.types import JsonDocument


class ActivityLog(UUIDPrimaryKeyMixin, Base):
    """One thing someone did: `insight.published`, `shared_page.created`, `upload.loaded`…"""

    __tablename__ = "activity_log"
    __table_args__ = (Index("ix_activity_log_occurred_at", "occurred_at"),)

    occurred_at: Mapped[datetime] = mapped_column(server_default=func.now())
    # The person who did it. Empty for Anonymous, until sign-in is implemented. Indexed for
    # People Directory's "Last active".
    actor_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"), index=True)
    # Who, in words, as they were called then: "Anonymous" until sign-in is implemented.
    actor_label: Mapped[str] = mapped_column(String(120))
    # What was done, as "<subject>.<verb>".
    action: Mapped[str] = mapped_column(String(64), index=True)
    # What it was done to: its table's kind and its id.
    subject_type: Mapped[str] = mapped_column(String(64))
    subject_id: Mapped[str] = mapped_column(String(64))
    # The college it concerns, when it's one: "EXAMPLE_B".
    organization: Mapped[str | None] = mapped_column(String(16))
    # A few words more, such as the question or the file's name. Never student rows.
    details: Mapped[dict[str, Any]] = mapped_column(JsonDocument)
