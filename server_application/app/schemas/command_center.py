from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.core.access import Role


class RoleRead(BaseModel):
    name: Role
    description: str


class AreaAccessRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    level: Literal["yes", "no", "part", "to-decide", "per-person"]
    detail: str | None


class AccessAreaRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    area: str
    access: dict[Role, AreaAccessRead]
    group: str | None = Field(description="The sidebar group it sits under, if it shares one.")


class AccessRead(BaseModel):
    """The roles in order, and every area with what each role can use there."""

    roles: list[RoleRead]
    areas: list[AccessAreaRead]
