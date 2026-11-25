"""The Insight Builder: write insights and their categories, preview them, publish and retire them.

A new insight is a draft. Publishing runs it for every college first and refuses it if any can't
answer it, so what Askme answers from works when it's published. No two published insights run
the same query: publishing a second is refused, naming the first (drafts may repeat one while
they're worked on). Retiring keeps it, unused:
insights are never deleted, so a category is deleted only once nothing is in it. Changing a recipe
drops its kept answers. A list is renumbered 1, 2, 3… when something in it moves.
"""

import uuid
from collections.abc import Iterable, Sequence
from typing import Protocol

from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from app.core.config import settings
from app.core.service_errors import ServiceError
from app.models.insight import Insight, InsightCategory
from app.schemas.insight import (
    InsightCategoryCreate,
    InsightCategoryRead,
    InsightCategoryUpdate,
    InsightCreate,
    InsightDefinition,
    InsightPreview,
    InsightPreviewRequest,
    InsightRead,
    InsightUpdate,
)
from app.services.activity import Actor, record_activity
from app.services.chart_catalog import COLLEGES
from app.services.charts import ChartSpecError, check_spec
from app.services.data_status import data_last_updated
from app.services.insights import (
    PUBLISHED,
    answer_for,
    build_preview,
    published_insights,
    reason_for,
)

# Why a draft can't be made yet: Askme Analyst and Askme What-If both need a category for it.
NO_CATEGORY = "Add a category in the Insight Builder first, so a draft has a home."

# What a status change is logged as, after `insight.`: published, retired, moved_to_draft.
STATUS_VERBS = {"published": "published", "retired": "retired", "draft": "moved_to_draft"}


class LibraryError(ServiceError):
    """A change the library can't take; the message is for the analyst."""


class NotFound(LibraryError):
    status_code = 404


class Conflict(LibraryError):
    status_code = 409


class DuplicateQuery(Conflict):
    """A published insight already runs this query: `details` names it, for a link to open it."""

    code = "duplicate_query"

    def __init__(self, same: Insight) -> None:
        question = same.definition.get("question", "")
        super().__init__(
            f"The published Student Insight “{question}” already runs this query. "
            "Open it to change it instead."
        )
        self.details = [{"insight_id": str(same.id), "question": question}]


class NeedsPostgreSQL(LibraryError):
    status_code = 501

    def __init__(self) -> None:
        super().__init__("Insights run on PostgreSQL, not SQLite.")


# Insights


async def list_library(session: AsyncSession) -> list[InsightRead]:
    """Every insight, whatever its status, by category and place."""
    insights = await session.scalars(
        select(Insight)
        .join(Insight.category)
        .order_by(InsightCategory.sort_order, Insight.sort_order, Insight.created_at)
    )
    return [_read(insight) for insight in insights]


async def create_insight(
    session: AsyncSession, payload: InsightCreate, actor: Actor
) -> InsightRead:
    """A new draft, last in its category."""
    category = await _category(session, payload.category_id)
    insight = Insight(
        category=category,
        status="draft",
        source=payload.source,
        definition=payload.definition.model_dump(mode="json"),
        answer=None,
        sort_order=_after(await _insights_in(session, category.id)),
        created_by=actor.label,
        updated_by=actor.label,
    )
    session.add(insight)
    await session.flush()  # gives it its id, for the log
    _log_insight(session, actor, "created", insight)
    await _save(session, insight)
    return _read(insight)


async def update_insight(
    session: AsyncSession,
    engine: AsyncEngine,
    insight_id: uuid.UUID,
    payload: InsightUpdate,
    actor: Actor,
) -> InsightRead:
    """Change what was sent. A published insight whose recipe changes, or one being published, is
    run for every college first; nothing is saved if any can't answer it."""
    insight = await _insight(session, insight_id)
    if (payload.status or insight.status) == PUBLISHED and (payload.status or payload.definition):
        definition = payload.definition.model_dump(mode="json") if payload.definition else None
        await _require_new_query(session, definition or insight.definition, insight.id)
        from app.services.insight_review import require_publication_review

        await require_publication_review(session, insight, payload)
    was = insight.status
    if payload.category_id is not None and payload.category_id != insight.category_id:
        category = await _category(session, payload.category_id)
        insight.sort_order = _after(await _insights_in(session, category.id))
        insight.category = category
    if payload.definition is not None:
        insight.definition = payload.definition.model_dump(mode="json")
        insight.answer = None  # made from the old recipe
    if payload.status is not None:
        insight.status = payload.status
    if insight.status == PUBLISHED and (payload.status or payload.definition):
        await _answer_every_college(session, engine, insight)
    if payload.position is not None:
        _place(await _insights_in(session, insight.category.id), insight, payload.position)
    insight.updated_by = actor.label
    _log_insight(
        session,
        actor,
        STATUS_VERBS[insight.status] if insight.status != was else "changed",
        insight,
    )
    await _save(session, insight)
    return _read(insight)


async def preview(
    session: AsyncSession, engine: AsyncEngine, payload: InsightPreviewRequest
) -> InsightPreview:
    """A recipe's answer for one college, as Askme would show it, saved nowhere, with the
    numbers its chart offers and how each bullet reads."""
    _require_postgresql()
    data_updated_at = await data_last_updated(session)
    return await build_preview(engine, payload.definition, payload.college, data_updated_at)


def check_recipe(definition: dict) -> str | None:
    """Why a stored recipe can't be published as it is, found without running it: it no longer
    fits the schema, or its strategy uses what the chart catalog has retired since."""
    try:
        recipe = InsightDefinition.model_validate(definition)
        if recipe.chart is not None:
            check_spec(recipe.chart)
    except (ValidationError, ChartSpecError) as error:
        return reason_for(error)
    return None


async def _answer_every_college(
    session: AsyncSession, engine: AsyncEngine, insight: Insight
) -> None:
    """Run the insight for each college, keeping the answers, or refuse it naming the first college
    that can't answer it."""
    _require_postgresql()
    data_updated_at = await data_last_updated(session)
    answers = {}
    for college, label in COLLEGES.items():
        answer = await answer_for(engine, insight.definition, college, data_updated_at, insight.id)
        if answer.needs_attention:
            raise LibraryError(f"At {label}: {answer.needs_attention}")
        answers[college] = answer.model_dump(mode="json")
    insight.answer = answers


def query_key(definition: dict) -> tuple:
    """What a recipe's query reads, for telling two insights apart: a strategy's measures, across
    and split by (its chart type and words aside), or its SQL, ignoring case and spacing."""
    chart, sql = definition.get("chart"), definition.get("sql")
    if chart:
        return ("chart", tuple(sorted(chart["measures"])), chart["across"], chart.get("split_by"))
    query = " ".join(str((sql or {}).get("sql_query", "")).lower().split()).rstrip("; ")
    return ("sql", query)


async def find_same_query(
    session: AsyncSession, definition: dict, other_than: uuid.UUID | None = None
) -> Insight | None:
    """The published insight that runs the same query, if there is one."""
    wanted = query_key(definition)
    return next(
        (
            insight
            for insight in await published_insights(session)
            if insight.id != other_than and query_key(insight.definition) == wanted
        ),
        None,
    )


async def _require_new_query(
    session: AsyncSession, definition: dict, other_than: uuid.UUID | None = None
) -> None:
    same = await find_same_query(session, definition, other_than)
    if same is not None:
        raise DuplicateQuery(same)


def _log_insight(session: AsyncSession, actor: Actor, verb: str, insight: Insight) -> None:
    record_activity(
        session,
        actor,
        f"insight.{verb}",
        "insight",
        insight.id,
        details={"question": insight.definition.get("question", "")},
    )


def _read(insight: Insight) -> InsightRead:
    return InsightRead(
        id=insight.id,
        category_id=insight.category_id,
        category=insight.category.name,
        status=insight.status,
        source=insight.source,
        sort_order=insight.sort_order,
        definition=insight.definition,
        needs_attention=check_recipe(insight.definition),
        created_by=insight.created_by,
        updated_by=insight.updated_by,
        created_at=insight.created_at,
        updated_at=insight.updated_at,
    )


async def _insight(session: AsyncSession, insight_id: uuid.UUID) -> Insight:
    insight = await session.get(Insight, insight_id)
    if insight is None:
        raise NotFound("There's no such insight.")
    return insight


async def _insights_in(session: AsyncSession, category_id: uuid.UUID) -> list[Insight]:
    return list(
        await session.scalars(
            select(Insight)
            .where(Insight.category_id == category_id)
            .order_by(Insight.sort_order, Insight.created_at)
        )
    )


# Categories


async def list_categories(session: AsyncSession) -> list[InsightCategoryRead]:
    """Every category in its place, with how many insights are in it."""
    rows = await session.execute(
        select(InsightCategory, func.count(Insight.id))
        .outerjoin(Insight, Insight.category_id == InsightCategory.id)
        .group_by(InsightCategory.id)
        .order_by(InsightCategory.sort_order)
    )
    return [_read_category(category, count) for category, count in rows]


async def create_category(
    session: AsyncSession, payload: InsightCategoryCreate, actor: Actor
) -> InsightCategoryRead:
    """A new category, listed last."""
    await _require_unused_name(session, payload.name)
    everything = await session.scalars(select(InsightCategory))
    category = InsightCategory(
        name=payload.name,
        sort_order=_after(everything),
        created_by=actor.label,
        updated_by=actor.label,
    )
    session.add(category)
    await session.flush()  # gives it its id, for the log
    _log_category(session, actor, "created", category)
    await _save(session, category)
    return _read_category(category, 0)


async def update_category(
    session: AsyncSession, category_id: uuid.UUID, payload: InsightCategoryUpdate, actor: Actor
) -> InsightCategoryRead:
    """Rename it, move it, or both."""
    category = await _category(session, category_id)
    if payload.name is not None and payload.name != category.name:
        await _require_unused_name(session, payload.name)
        category.name = payload.name
    if payload.position is not None:
        everything = await session.scalars(
            select(InsightCategory).order_by(InsightCategory.sort_order)
        )
        _place(list(everything), category, payload.position)
    category.updated_by = actor.label
    _log_category(session, actor, "changed", category)
    await _save(session, category)
    return _read_category(category, len(await _insights_in(session, category.id)))


async def delete_category(session: AsyncSession, category_id: uuid.UUID, actor: Actor) -> None:
    """Delete a category nothing is in, retired insights included."""
    category = await _category(session, category_id)
    if held := len(await _insights_in(session, category.id)):
        raise Conflict(
            f"{category.name} still holds {held} insight{'s' if held != 1 else ''}, retired ones "
            "included: move them to another category first."
        )
    _log_category(session, actor, "deleted", category)
    await session.delete(category)
    await session.commit()


def _log_category(
    session: AsyncSession, actor: Actor, verb: str, category: InsightCategory
) -> None:
    record_activity(
        session,
        actor,
        f"insight_category.{verb}",
        "insight_category",
        category.id,
        details={"name": category.name},
    )


def _read_category(category: InsightCategory, insight_count: int) -> InsightCategoryRead:
    return InsightCategoryRead(
        id=category.id,
        name=category.name,
        sort_order=category.sort_order,
        insight_count=insight_count,
    )


async def _category(session: AsyncSession, category_id: uuid.UUID) -> InsightCategory:
    category = await session.get(InsightCategory, category_id)
    if category is None:
        raise NotFound("There's no such category.")
    return category


async def _require_unused_name(session: AsyncSession, name: str) -> None:
    taken = await session.scalar(
        select(InsightCategory.id).where(func.lower(InsightCategory.name) == name.lower())
    )
    if taken is not None:
        raise Conflict(f"There's already a category called {name}.")


# Shared


class _Placed(Protocol):
    sort_order: int


def _after(rows: Iterable[_Placed]) -> int:
    """The place after the last one: a deleted category can leave a gap, so not just the count."""
    return max((row.sort_order for row in rows), default=0) + 1


def _place[T: _Placed](siblings: Sequence[T], item: T, position: int) -> None:
    """Put the item at the position (from 1, the end if it's past it) and number them all 1…n."""
    ordered = [sibling for sibling in siblings if sibling is not item]
    ordered.insert(min(position, len(ordered) + 1) - 1, item)
    for order, sibling in enumerate(ordered, start=1):
        sibling.sort_order = order


async def _save(session: AsyncSession, row: Insight | InsightCategory) -> None:
    """Commit, then read back what the database set (the times)."""
    await session.commit()
    await session.refresh(row)


def _require_postgresql() -> None:
    if settings.database_engine != "postgresql":
        raise NeedsPostgreSQL()
