"""Command Center › AI Settings, and the AI status every page reads: what they read and send."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.core.access import AiFeature, Role


class AiModelRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    label: str
    note: str
    used_by: list[str] = Field(
        description="What uses it, from the server's settings: '(backup)' when another model is "
        "tried first."
    )


class RoleAiFeatureCount(BaseModel):
    """How many people in a role have an AI feature, of how many. Deactivated people don't
    count."""

    role: Role
    given: int
    total: int


class AiUseModels(BaseModel):
    """One AI use a switch opens, and its models."""

    label: str
    models: list[str] = Field(
        description="Ids from `models`, in the order the use tries them: the first allowed one "
        "answers."
    )


class AiFeatureSummary(BaseModel):
    """Who has one AI switch, overall and by role, and what it opens."""

    feature: AiFeature
    uses: list[AiUseModels]
    given: int
    total: int
    by_role: list[RoleAiFeatureCount]


class AiSettingsRead(BaseModel):
    """The college's AI as Command Center shows it. `ai_enabled` is the college's switch; AI only
    runs when the server's own switch (`server_ai_enabled`, ASK_AI_ENABLED) is on too."""

    ai_enabled: bool
    server_ai_enabled: bool
    allowed_models: list[str] = Field(description="Ids from `models`, in its order.")
    models: list[AiModelRead] = Field(description="Every model a college can allow.")
    ai_features: list[AiFeatureSummary] = Field(description="One per AI feature, in its order.")
    updated_at: datetime | None = Field(description="Empty until a SuperAdmin first changes them.")
    updated_by_label: str | None


class AiSettingsUpdate(BaseModel):
    """What changes: only the fields sent."""

    model_config = ConfigDict(extra="forbid")

    ai_enabled: bool | None = None
    allowed_models: list[str] | None = Field(
        default=None, description="Ids from `models`; an empty list allows none."
    )


class AiStatusRead(BaseModel):
    """Whether AI answers at this college right now, for pages to show or hide their AI parts."""

    ai_enabled: bool = Field(description="On only when both the server and the college have it on.")
    allowed_models: list[str]


# Why an AI feature can't use AI: the server's switch is off, the college turned AI off, AI
# Settings doesn't allow its models, or the server has no API key.
AiUnavailableReason = Literal["server_off", "ai_off", "models_not_allowed", "api_key"]


class AiFeatureReady(BaseModel):
    """Whether an AI feature can use AI right now, so its page can say so before anyone asks."""

    ready: bool
    reason: AiUnavailableReason | None = None
    message: str | None = Field(default=None, description="What to change, when it isn't ready.")


class AskmeWithAiStatus(BaseModel):
    """Whether each Askme with AI tab can use AI right now, and how a question is checked for
    student identifiers before it's sent (services/question_rules.py)."""

    analyst: AiFeatureReady
    what_if: AiFeatureReady
    identifier_pattern: str
    identifier_warning: str


class AiFeatureRequest(BaseModel):
    on: bool
