import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.db.types import JsonDocument


class SharedPage(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A dashboard page shared by link: its tabs' numbers frozen on the day it was shared.

    It holds only what the page showed (totals, with groups under 10 already left out), never
    student rows, which is what makes "anyone with the link" safe. `created_at` is its "As of".
    """

    __tablename__ = "shared_pages"

    # What the link carries, never the id: long and random, so it can't be guessed.
    token: Mapped[str] = mapped_column(String(64), unique=True)
    # The page as the app names it, e.g. "Leadership".
    page: Mapped[str] = mapped_column(String(64))
    # The filters it was shared with, as the dashboards' query takes them.
    filters: Mapped[dict[str, Any]] = mapped_column(JsonDocument)
    # Each shared tab: its label and the dashboard's JSON as it was.
    tabs: Mapped[list[dict[str, Any]]] = mapped_column(JsonDocument)
    # When the data behind the numbers was last loaded; empty if unknown.
    data_updated_at: Mapped[datetime | None]
    # After this the link stops working.
    expires_at: Mapped[datetime]
    # Who shared it; empty for links from before the activity log.
    created_by: Mapped[str | None] = mapped_column(String(120))
    # The person who shared it, who can revoke it, as a SuperAdmin can. Empty for links from
    # before sign-in was enforced: only a SuperAdmin can revoke those.
    created_by_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"), index=True)
    # A revoked link stops working at once, and answers as if it had expired.
    revoked_at: Mapped[datetime | None]
    revoked_by: Mapped[str | None] = mapped_column(String(120))
