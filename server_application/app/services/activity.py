"""Record who did what. Every change worth knowing about calls `record_activity` before it commits.

`Actor` is who's asking (app/api/dependencies.py: current_actor): the signed-in person, or
ANONYMOUS without a working session. Rows written by a signed-in person name them.
"""

import uuid
from dataclasses import dataclass
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.access import AiFeature, Permission
from app.models.activity import ActivityLog


@dataclass(frozen=True)
class Actor:
    """Who's asking: a user's id and their name as the log shows it, with their roles and what
    those allow. Roles and permissions are empty for Anonymous, the seed and the command line."""

    id: uuid.UUID | None
    label: str
    roles: tuple[str, ...] = ()
    permissions: frozenset[Permission] = frozenset()
    # The AI features given to them (User.has_ai_feature): Askme with AI, or none.
    ai_features: frozenset[AiFeature] = frozenset()


ANONYMOUS = Actor(id=None, label="Anonymous")


def record_activity(
    session: AsyncSession,
    actor: Actor,
    action: str,
    subject_type: str,
    subject_id: uuid.UUID | str,
    *,
    organization: str | None = None,
    details: dict[str, Any] | None = None,
) -> None:
    """Add the row to the session, so it commits with the change it records, or not at all."""
    session.add(
        ActivityLog(
            actor_id=actor.id,
            actor_label=actor.label,
            action=action,
            subject_type=subject_type,
            subject_id=str(subject_id),
            organization=organization,
            details=details or {},
        )
    )
