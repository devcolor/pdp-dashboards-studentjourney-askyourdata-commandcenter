"""Command Center › People: what it reads and what it sends."""

import uuid
from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints

from app.core.access import Role
from app.models.user import UserStatus

PersonName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
Reason = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]


class Deactivation(BaseModel):
    deactivated_by_id: uuid.UUID | None = Field(description="Empty when it was Anonymous.")
    deactivated_by_label: str
    reason: str


class PersonRead(BaseModel):
    """One person as People lists them. Never their password, nor its hash."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    email: str
    roles: list[Role]
    status: UserStatus
    askme_with_ai: bool = Field(description="Given Askme with AI: Analyst and What-If.")
    created_at: datetime
    updated_at: datetime
    password_set_at: datetime | None
    last_signed_in_at: datetime | None
    deactivated_at: datetime | None
    deactivation: Deactivation | None
    last_active_at: datetime | None = Field(
        default=None,
        description="The later of their last sign-in and the last thing the activity log records "
        "them doing. Empty until they've done either.",
    )


class PeoplePage(BaseModel):
    """One page of people, how many match in all, and how many active SuperAdmins the college has
    against the minimum it must keep."""

    people: list[PersonRead]
    total: int
    page: int
    page_size: int
    active_super_admins: int
    min_super_admins: int


class PersonUpdate(BaseModel):
    """What changes: only the fields sent. Status changes only by deactivating or reactivating."""

    model_config = ConfigDict(extra="forbid")

    name: PersonName | None = None
    email: EmailStr | None = Field(default=None, max_length=254)
    roles: list[Role] | None = Field(default=None, min_length=1)


class ReasonRequest(BaseModel):
    """Why someone is deactivated or reactivated, in a few words."""

    reason: Reason
