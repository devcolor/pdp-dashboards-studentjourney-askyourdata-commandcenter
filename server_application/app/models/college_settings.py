"""The college's own settings, decided in Command Center: for now, its AI (AI Settings).

One college per instance, so there's one row at most. Until a SuperAdmin first changes a setting
there's none, and the defaults apply (services/ai_settings.py). `singleton` is always true and
unique, so a second row can't be added.
"""

import uuid

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, String, true
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.db.types import JsonDocument


class CollegeSettings(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "college_settings"
    __table_args__ = (CheckConstraint("singleton", name="singleton"),)

    singleton: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default=true(), unique=True
    )
    # AI for the whole college. While it's off, nothing reaches a model, whoever asks.
    ai_enabled: Mapped[bool]
    # Ids from app/core/ai.py: AI_MODELS that every AI feature may use.
    allowed_models: Mapped[list[str]] = mapped_column(JsonDocument)
    # Who changed them last: a user's id once sign-in exists (empty for Anonymous), and their name.
    updated_by_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    updated_by_label: Mapped[str] = mapped_column(String(120))
