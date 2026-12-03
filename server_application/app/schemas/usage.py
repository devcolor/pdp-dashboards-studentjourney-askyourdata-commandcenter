"""Command Center › Usage & Activity: what it reads."""

import uuid
from datetime import datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ActivityGroup(StrEnum):
    """What a row is about, to filter the log by. services/usage.py lists each one's actions."""

    PEOPLE = "people"
    LINKS = "links"
    SIGN_IN = "sign_in"
    AI_SETTINGS = "ai_settings"
    INSIGHTS = "insights"
    SHARE_LINKS = "share_links"
    UPLOADS = "uploads"
    QUESTIONS = "questions"


class ActivityGroupRead(BaseModel):
    key: ActivityGroup
    label: str


class ActivityEntry(BaseModel):
    """One thing someone did. `details` holds a few words more (a name, a question, a file's
    name), never student rows or a link's token."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    occurred_at: datetime
    actor_label: str = Field(description='"Anonymous" until sign-in.')
    action: str = Field(description='"<subject>.<verb>", e.g. "person.deactivated".')
    group: ActivityGroup | None = Field(
        default=None, description="Empty for an action no group lists."
    )
    subject_type: str
    subject_id: str
    organization: str | None = Field(description="The college it concerns, when it's one.")
    details: dict[str, Any]


class ActivityPage(BaseModel):
    """One page of the log, newest first, how many rows match in all, and the groups to filter
    by, in order."""

    entries: list[ActivityEntry]
    total: int
    page: int
    page_size: int
    groups: list[ActivityGroupRead]


class ActiveSharedPage(BaseModel):
    """A share link that still opens. Never its token."""

    id: uuid.UUID
    page: str
    college: str | None = Field(description="The college its numbers are for; empty for all.")
    created_at: datetime
    created_by: str | None
    expires_at: datetime
    opens: int = Field(description="How many times it was opened.")
    last_opened_at: datetime | None


class ActiveSharedPages(BaseModel):
    links: list[ActiveSharedPage] = Field(description="Newest first.")


class AskedQuestion(BaseModel):
    """One question no Top Insight answered, however it was capitalized or spaced."""

    question: str
    times: int
    ai_off_times: int = Field(description="How many of those came while AI was off.")
    last_asked_at: datetime


class QuestionsPage(BaseModel):
    """Most asked first."""

    questions: list[AskedQuestion]
    total: int
    page: int
    page_size: int
