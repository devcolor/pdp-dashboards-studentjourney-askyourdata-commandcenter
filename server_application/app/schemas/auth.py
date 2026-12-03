"""Sign-in: what the sign-in page sends, and what /me answers."""

import uuid
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from app.core.access import AiFeature, Permission, Role
from app.services.passwords import PASSWORD_MAX_LENGTH


class SignInRequest(BaseModel):
    """An email and password. The email isn't checked for form here: a malformed one is simply
    one that matches nobody, and gets the same answer as any other."""

    model_config = ConfigDict(extra="forbid")

    email: Annotated[str, Field(min_length=1, max_length=254)]
    password: Annotated[str, Field(min_length=1, max_length=PASSWORD_MAX_LENGTH)]


class MeRead(BaseModel):
    """The signed-in person, as the app shows them, and what they can do."""

    id: uuid.UUID
    name: str
    email: str
    roles: list[Role]
    permissions: list[Permission] = Field(
        description="Everything any of their roles allows (app/core/access.py)."
    )
    ai_features: list[AiFeature] = Field(
        description="The AI features given to them that their roles allow, whether or not AI is on."
    )
