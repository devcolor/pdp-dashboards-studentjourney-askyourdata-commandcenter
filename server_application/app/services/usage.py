"""Command Center › Usage & Activity: who did what and when, the share links that still open, and
the questions no Top Insight answered, for Insight Builder.

It only reads: the activity log is written where each change happens (services/activity.py), and a
share link is revoked by its own endpoint (POST /shared-pages/{id}/revoke).
"""

import uuid
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import ColumnElement, func, literal_column, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import load_only

from app.models.activity import ActivityLog
from app.models.shared_page import SharedPage
from app.schemas.usage import (
    ActiveSharedPage,
    ActiveSharedPages,
    ActivityEntry,
    ActivityGroup,
    ActivityGroupRead,
    ActivityPage,
    AskedQuestion,
    QuestionsPage,
)
from app.services.insights import UNANSWERED
from app.services.shared_pages import COLLEGE_NAMES, is_active

# ask_ai.asked: questions asked of Askme Predictive AI before the Ask Your Data refactor (history).
QUESTION_ACTIONS = ("ask_ai.asked", UNANSWERED)


@dataclass(frozen=True)
class _Group:
    label: str
    subjects: tuple[str, ...]  # an action is in the group when it starts with "<subject>."


# In the order the filter shows them. A new kind of action joins a group by its subject here.
ACTIVITY_GROUPS: dict[ActivityGroup, _Group] = {
    ActivityGroup.PEOPLE: _Group("People", ("person",)),
    ActivityGroup.LINKS: _Group("Invite & reset links", ("access_link",)),
    ActivityGroup.SIGN_IN: _Group("Sign-in", ("auth",)),
    ActivityGroup.AI_SETTINGS: _Group("AI Settings", ("ai_settings",)),
    ActivityGroup.INSIGHTS: _Group("Insights", ("insight", "insight_category")),
    ActivityGroup.SHARE_LINKS: _Group("Share links", ("shared_page",)),
    ActivityGroup.UPLOADS: _Group("Uploads", ("upload",)),
    ActivityGroup.QUESTIONS: _Group("Questions", ("ask", "ask_ai", "askme_analyst", "what_if")),
}

_GROUP_OF_SUBJECT = {
    subject: group for group, info in ACTIVITY_GROUPS.items() for subject in info.subjects
}


async def list_activity(
    session: AsyncSession,
    *,
    group: ActivityGroup | None,
    since: datetime | None,
    before: datetime | None,
    page: int,
    page_size: int,
    reference: uuid.UUID | None = None,
) -> ActivityPage:
    """One page of the log, newest first: in `group`, from `since` up to, not including,
    `before`, about the `reference` an error message gave."""
    matching = select(ActivityLog)
    if reference is not None:
        matching = matching.where(ActivityLog.subject_id == str(reference))
    if group is not None:
        matching = matching.where(_in_group(group))
    if since is not None:
        matching = matching.where(ActivityLog.occurred_at >= since)
    if before is not None:
        matching = matching.where(ActivityLog.occurred_at < before)
    total = await session.scalar(select(func.count()).select_from(matching.subquery())) or 0
    rows = await session.scalars(
        matching.order_by(ActivityLog.occurred_at.desc(), ActivityLog.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    return ActivityPage(
        entries=[
            ActivityEntry.model_validate(row).model_copy(
                update={"group": _GROUP_OF_SUBJECT.get(row.action.split(".", 1)[0])}
            )
            for row in rows
        ],
        total=total,
        page=page,
        page_size=page_size,
        groups=[
            ActivityGroupRead(key=key, label=info.label) for key, info in ACTIVITY_GROUPS.items()
        ],
    )


async def list_active_shared_pages(session: AsyncSession) -> ActiveSharedPages:
    """Every share link that still opens, newest first, with how often it was opened."""
    rows = await session.scalars(
        select(SharedPage)
        # Not the frozen tabs: they hold whole dashboards, and the list needs none of it.
        .options(
            load_only(
                SharedPage.page,
                SharedPage.filters,
                SharedPage.created_at,
                SharedPage.created_by,
                SharedPage.expires_at,
                SharedPage.revoked_at,
            )
        )
        .where(SharedPage.revoked_at.is_(None))
        .order_by(SharedPage.created_at.desc(), SharedPage.id.desc())
    )
    links = [shared for shared in rows if is_active(shared)]
    opened = await _opens(session, [str(shared.id) for shared in links])
    return ActiveSharedPages(
        links=[_active_link(shared, *opened.get(str(shared.id), (0, None))) for shared in links],
    )


async def list_questions(session: AsyncSession, *, page: int, page_size: int) -> QuestionsPage:
    """Questions no Top Insight answered, each once however it was capitalized or spaced, most
    asked first."""
    text = ActivityLog.details["question"].as_string()
    # Grouped and ordered by the output columns' names: on PostgreSQL each copy of the expression
    # would get its own bound parameter for 'question', and no longer count as the same one.
    question_key, times, last_asked_at = (
        literal_column(name) for name in ("question_key", "times", "last_asked_at")
    )
    grouped = (
        select(
            func.lower(func.trim(text)).label("question_key"),
            func.max(text).label("question"),
            func.count().label("times"),
            func.count().filter(ActivityLog.action == UNANSWERED).label("ai_off_times"),
            func.max(ActivityLog.occurred_at).label("last_asked_at"),
        )
        .where(ActivityLog.action.in_(QUESTION_ACTIONS))
        .group_by(question_key)
    )
    total = await session.scalar(select(func.count()).select_from(grouped.subquery())) or 0
    rows = await session.execute(
        grouped.order_by(times.desc(), last_asked_at.desc(), question_key)
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    return QuestionsPage(
        questions=[
            AskedQuestion(
                question=row.question.strip(),
                times=row.times,
                ai_off_times=row.ai_off_times,
                last_asked_at=row.last_asked_at,
            )
            for row in rows
        ],
        total=total,
        page=page,
        page_size=page_size,
    )


def _active_link(
    shared: SharedPage, opens: int, last_opened_at: datetime | None
) -> ActiveSharedPage:
    return ActiveSharedPage(
        id=shared.id,
        page=shared.page,
        college=COLLEGE_NAMES.get(shared.filters.get("organization") or ""),
        created_at=shared.created_at,
        created_by=shared.created_by,
        expires_at=shared.expires_at,
        opens=opens,
        last_opened_at=last_opened_at,
    )


def _in_group(group: ActivityGroup) -> ColumnElement[bool]:
    return or_(
        *(
            ActivityLog.action.startswith(f"{subject}.", autoescape=True)
            for subject in ACTIVITY_GROUPS[group].subjects
        )
    )


async def _opens(
    session: AsyncSession, shared_page_ids: list[str]
) -> dict[str, tuple[int, datetime]]:
    """How many times each link was opened, and when last."""
    if not shared_page_ids:
        return {}
    rows = await session.execute(
        select(ActivityLog.subject_id, func.count(), func.max(ActivityLog.occurred_at))
        .where(
            ActivityLog.action == "shared_page.opened",
            ActivityLog.subject_id.in_(shared_page_ids),
        )
        .group_by(ActivityLog.subject_id)
    )
    return {subject_id: (count, last) for subject_id, count, last in rows}
