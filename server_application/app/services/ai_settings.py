"""Command Center › AI Settings: the college's AI on/off switch and the models it allows. Every AI
use reads them from here, so they're decided in one place.

The server keeps the rules, whatever the page shows:
- Nothing reaches a model unless both switches are on: the server's ASK_AI_ENABLED (on by default;
  turn it off until the README's AI rules are met) and the college's `ai_enabled`. `ai_is_on` is
  the one check; every AI request makes it first.
- Only models in app/core/ai.py can be allowed.
- Until a SuperAdmin first changes a setting, the defaults apply: AI on, every model allowed. The
  first change saves the college's one row.
- Every change is logged (services/activity.py) in the same transaction.

Who has each AI switch is set per person, in services/people.py; AI Settings counts them. A switch
can open several AI uses (`AI_USES`), and each use tries its models in its own order: `choose_model`
picks the first the college allows, the one rule every AI call follows.
Askme's matching of a question to a published insight is for everyone.
"""

from dataclasses import dataclass
from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.access import AiFeature, Role
from app.core.ai import AI_MODEL_IDS, AI_MODEL_LABELS, AI_MODELS
from app.core.config import settings
from app.core.service_errors import ServiceError
from app.models.college_settings import CollegeSettings
from app.models.user import User, UserStatus
from app.schemas.ai_settings import (
    AiFeatureReady,
    AiFeatureSummary,
    AiModelRead,
    AiSettingsRead,
    AiSettingsUpdate,
    AiStatusRead,
    AiUnavailableReason,
    AiUseModels,
    RoleAiFeatureCount,
)
from app.services.activity import Actor, record_activity

DEFAULT_AI_ENABLED = True


class AiSettingsError(ServiceError):
    """A change AI Settings can't make; the message is for the SuperAdmin."""


class Conflict(AiSettingsError):
    status_code = 409


class AiUnavailable(ServiceError):
    """AI is off, the feature's models aren't allowed, or there's no key: say what to change.
    `reason` lets a page tell a college's choice (AI off) from a problem to fix."""

    status_code = 503

    def __init__(self, message: str, reason: AiUnavailableReason) -> None:
        super().__init__(message)
        self.reason = reason
        self.code = reason  # the error's `code`, so a page can say it calmly


@dataclass(frozen=True)
class ModelChoice:
    """The model a feature uses now, and the ones it prefers that AI Settings doesn't allow."""

    model: str
    skipped: tuple[str, ...] = ()


@dataclass(frozen=True)
class AiUse:
    """Something that calls a model, the switch that opens it, and the server setting that lists
    its models in the order it tries them."""

    label: str
    feature: AiFeature
    setting: str

    @property
    def models(self) -> list[str]:
        models = getattr(settings, self.setting)
        return models if isinstance(models, list) else [models]


ASKME_ANALYST = AiUse("Askme Analyst", AiFeature.ASKME_WITH_AI, "ASK_ANALYST_MODELS")
ASKME_WHAT_IF = AiUse("Askme What-If", AiFeature.ASKME_WITH_AI, "WHAT_IF_MODELS")
AI_USES = (ASKME_ANALYST, ASKME_WHAT_IF)


# What else calls a model, beside the AI features, and the setting that names its model.
_OTHER_USES = {
    "FAQ duplicate review": "INSIGHT_REVIEW_MODEL",
    "Context-aware matching": "ASK_MATCHING_MODEL",
}


def model_uses() -> dict[str, list[str]]:
    """Each model's uses, as AI Settings lists them, from the server's settings: so unticking a
    model shows what it stops."""
    uses: dict[str, list[str]] = {}
    for use in AI_USES:
        for place, model in enumerate(use.models):
            backup = " (backup)" if place else ""
            uses.setdefault(model, []).append(use.label + backup)
    for use, setting in _OTHER_USES.items():
        uses.setdefault(getattr(settings, setting), []).append(use)
    return uses


async def choose_model(session: AsyncSession, use: AiUse) -> ModelChoice:
    """The first of the use's models that AI Settings allows, once AI is on and the server has a
    key; otherwise say what to change."""
    if not settings.ASK_AI_ENABLED:
        raise AiUnavailable(
            "AI is turned off on Braid's server. Whoever runs the server can turn it on "
            "(ASK_AI_ENABLED).",
            "server_off",
        )
    status = await read_status(session)
    if not status.ai_enabled:
        raise AiUnavailable(
            "AI is turned off for your college. A SuperAdmin can turn it on in Command Center › "
            "AI Settings.",
            "ai_off",
        )
    preferred = use.models
    model = next((m for m in preferred if m in status.allowed_models), None)
    if model is None:
        names = " or ".join(AI_MODEL_LABELS.get(m, m) for m in preferred)
        raise AiUnavailable(
            f"{use.label} needs {names}, and AI Settings doesn't allow it. "
            "A SuperAdmin can allow it in Command Center › AI Settings.",
            "models_not_allowed",
        )
    if not settings.ANTHROPIC_API_KEY.get_secret_value():
        raise AiUnavailable(
            "The server has no Anthropic API key set (ANTHROPIC_API_KEY).", "api_key"
        )
    return ModelChoice(model, tuple(preferred[: preferred.index(model)]))


async def readiness(session: AsyncSession, use: AiUse) -> AiFeatureReady:
    """Whether a use can call AI right now, and if not why, for its page to say before anyone asks:
    the same check its AI call makes."""
    try:
        await choose_model(session, use)
    except AiUnavailable as unavailable:
        return AiFeatureReady(ready=False, reason=unavailable.reason, message=str(unavailable))
    return AiFeatureReady(ready=True)


async def ai_is_on(session: AsyncSession) -> bool:
    """Whether AI may answer at this college now: the server's switch and the college's."""
    return settings.ASK_AI_ENABLED and (await _college_ai(session))[0]


async def read_status(session: AsyncSession) -> AiStatusRead:
    """What any page needs to show or hide its AI parts."""
    enabled, allowed = await _college_ai(session)
    return AiStatusRead(ai_enabled=settings.ASK_AI_ENABLED and enabled, allowed_models=allowed)


async def read_settings(session: AsyncSession) -> AiSettingsRead:
    row = await _row(session)
    enabled, allowed = _ai_of(row)
    return AiSettingsRead(
        ai_enabled=enabled,
        server_ai_enabled=settings.ASK_AI_ENABLED,
        allowed_models=allowed,
        models=[
            AiModelRead(id=m.id, label=m.label, note=m.note, used_by=model_uses().get(m.id, []))
            for m in AI_MODELS
        ],
        ai_features=await _ai_feature_summaries(session),
        updated_at=row.updated_at if row else None,
        updated_by_label=row.updated_by_label if row else None,
    )


async def update_settings(
    session: AsyncSession, payload: AiSettingsUpdate, actor: Actor
) -> AiSettingsRead:
    """Change only what's sent. Nothing changed, nothing saved or logged."""
    row = await _row(session, for_update=True)
    enabled, allowed = _ai_of(row)
    changes: dict[str, dict[str, Any]] = {}
    if payload.ai_enabled is not None and payload.ai_enabled != enabled:
        changes["ai_enabled"] = {"from": enabled, "to": payload.ai_enabled}
        enabled = payload.ai_enabled
    if payload.allowed_models is not None:
        unknown = sorted(set(payload.allowed_models) - set(AI_MODEL_IDS))
        if unknown:
            raise AiSettingsError(f"There's no model {', '.join(unknown)} to allow.")
        wanted = [model for model in AI_MODEL_IDS if model in payload.allowed_models]
        if wanted != allowed:
            changes["allowed_models"] = {"from": allowed, "to": wanted}
            allowed = wanted
    if not changes:
        return await read_settings(session)

    if row is None:
        row = CollegeSettings()
        session.add(row)
    row.ai_enabled = enabled
    row.allowed_models = allowed
    row.updated_by_id = actor.id
    row.updated_by_label = actor.label
    try:
        await session.flush()
    except IntegrityError as error:
        # Two first changes at once: the other one saved the college's row first.
        await session.rollback()
        raise Conflict("AI Settings just changed. Load them again and redo your change.") from error
    record_activity(
        session, actor, "ai_settings.updated", "college_settings", row.id, details=changes
    )
    await session.commit()
    return await read_settings(session)


async def _row(session: AsyncSession, *, for_update: bool = False) -> CollegeSettings | None:
    query = select(CollegeSettings)
    if for_update:
        query = query.with_for_update()
    return await session.scalar(query)


async def _college_ai(session: AsyncSession) -> tuple[bool, list[str]]:
    return _ai_of(await _row(session))


def _ai_of(row: CollegeSettings | None) -> tuple[bool, list[str]]:
    """The college's switch and allowed models, in the models' order: the defaults until it has a
    row. A model since taken out of app/core/ai.py isn't allowed anymore."""
    if row is None:
        return DEFAULT_AI_ENABLED, list(AI_MODEL_IDS)
    return row.ai_enabled, [model for model in AI_MODEL_IDS if model in row.allowed_models]


async def _ai_feature_summaries(session: AsyncSession) -> list[AiFeatureSummary]:
    """Who has each AI feature, overall and by role: those given it whose roles still allow it.
    Counted here: one college's people are few."""
    people = list(await session.scalars(select(User).where(User.status != UserStatus.DEACTIVATED)))
    return [
        AiFeatureSummary(
            feature=feature,
            uses=[
                AiUseModels(label=use.label, models=use.models)
                for use in AI_USES
                if use.feature == feature
            ],
            given=sum(1 for person in people if person.has_ai_feature(feature)),
            total=len(people),
            by_role=[
                RoleAiFeatureCount(
                    role=role,
                    given=sum(1 for p in people if role in p.roles and p.has_ai_feature(feature)),
                    total=sum(1 for p in people if role in p.roles),
                )
                for role in Role
            ],
        )
        for feature in AiFeature
    ]
