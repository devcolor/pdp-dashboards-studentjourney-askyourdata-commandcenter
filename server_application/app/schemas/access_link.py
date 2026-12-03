"""Invite and reset links: what Command Center reads and sends, and what a link's person sees."""

import uuid
from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.core.access import Role
from app.models.access_link import AccessLinkKind
from app.schemas.people import PersonName
from app.services.passwords import PASSWORD_MAX_LENGTH


class PersonInvite(BaseModel):
    """Someone new. They start pending, and become active once they set their password."""

    model_config = ConfigDict(extra="forbid")

    name: PersonName
    email: EmailStr = Field(max_length=254)
    roles: list[Role] = Field(min_length=1)
    # Askme with AI, empty for their roles' default: Analysts and SuperAdmins have it.
    # SuperAdmins always keep it.
    askme_with_ai: bool | None = None


class AccessLinkRead(BaseModel):
    """An open link as Command Center lists it. Never its token."""

    id: uuid.UUID
    kind: AccessLinkKind
    person_id: uuid.UUID
    person_name: str
    person_email: str
    created_at: datetime
    expires_at: datetime
    created_by_label: str


class AccessLinkCreated(BaseModel):
    """A new link, with its token: shown this once, then only its hash is kept."""

    link: AccessLinkRead
    token: str


class AccessLinkPreview(BaseModel):
    """What the person who opens the link sees before they set a password."""

    kind: AccessLinkKind
    name: str
    email: str
    roles: list[Role]
    expires_at: datetime


class PasswordSet(BaseModel):
    """The password they chose. Not trimmed: every character counts."""

    model_config = ConfigDict(extra="forbid")

    password: Annotated[str, Field(min_length=1, max_length=PASSWORD_MAX_LENGTH)]
