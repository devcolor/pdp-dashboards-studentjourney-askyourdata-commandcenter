"""Share a dashboard page by link: build its tabs' dashboards now, and freeze them.

The server builds the snapshot from the page and filters it's asked for, never from numbers the
browser sends, so a link can only ever hold what the dashboards themselves would show.
"""

import re
import secrets
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.access import PERMISSION_LABELS, Permission
from app.core.config import settings
from app.core.service_errors import BadRequest, Forbidden
from app.mock_data.ar_cohort_file import ORGANIZATION_PROFILES
from app.mock_data.cohort_records import MOCK_COLLEGE_CODE, MOCK_COLLEGE_NAME
from app.models.shared_page import SharedPage
from app.schemas.dashboard import (
    DASHBOARD_PAGES,
    DASHBOARD_PERMISSIONS,
    BarsPanel,
    BreakdownItem,
    ColumnsPanel,
    Dashboard,
    DashboardFilters,
    DashboardStat,
    GroupedBarsPanel,
    HiddenColumn,
    PiePanel,
    ProgressItem,
    ProgressPanel,
    TrendPanel,
)
from app.schemas.shared_page import SharedPageCreate, SharedPageCreated, SharedPageRead, SharedTab
from app.services.activity import Actor, record_activity
from app.services.dashboard_measures import NO_VALUE, SHARED_PAGE_HIDDEN_GROUP_SIZE
from app.services.dashboards import build_dashboard
from app.services.data_status import data_last_updated

PRIVACY_RULE = f"Groups of {SHARED_PAGE_HIDDEN_GROUP_SIZE} or fewer students are left out."
# What a hidden item reads in place of its value.
HIDDEN_DISPLAY = f"{SHARED_PAGE_HIDDEN_GROUP_SIZE} or fewer students"

COLLEGE_NAMES = {
    MOCK_COLLEGE_CODE: MOCK_COLLEGE_NAME,
    **{profile.code: profile.name for profile in ORGANIZATION_PROFILES},
}


class SharedPageError(BadRequest):
    """A share the server won't make; the message is for the person sharing."""


async def create_shared_page(
    session: AsyncSession, request: SharedPageCreate, actor: Actor
) -> SharedPageCreated:
    tabs_on_page = DASHBOARD_PAGES.get(request.page)
    if tabs_on_page is None:
        raise SharedPageError(f"There's no page called {request.page!r} to share.")
    labels = {name: label for label, name in tabs_on_page}
    if strangers := [name for name in request.dashboards if name not in labels]:
        raise SharedPageError(f"{', '.join(strangers)} isn't on the {request.page} page.")
    # A link shows its numbers to anyone who has it, so only what the sharer can open themselves.
    if missing := {DASHBOARD_PERMISSIONS[name] for name in request.dashboards} - actor.permissions:
        raise Forbidden(
            f"You can't share the {request.page} page: your roles don't include "
            f"{', '.join(sorted(PERMISSION_LABELS[each] for each in missing))}."
        )

    dashboards = {
        name: await build_dashboard(session, name, request.filters)
        for name in dict.fromkeys(request.dashboards)  # each tab once, in the order asked
    }
    # A view this small would be all small groups, and its totals would say who's in them.
    if any(_is_small(dashboard.student_count) for dashboard in dashboards.values()):
        raise SharedPageError(
            f"Too few students to share: {SHARED_PAGE_HIDDEN_GROUP_SIZE} or fewer match these "
            "filters."
        )
    tabs = [
        {
            "label": labels[name],
            "dashboard": leave_out_small_groups(dashboard).model_dump(mode="json"),
        }
        for name, dashboard in dashboards.items()
    ]
    shared = SharedPage(
        token=secrets.token_urlsafe(32),
        page=request.page,
        filters=request.filters.model_dump(mode="json", exclude_none=True),
        tabs=tabs,
        data_updated_at=await data_last_updated(session),
        expires_at=datetime.now(UTC) + timedelta(days=settings.SHARED_PAGE_DAYS),
        created_by=actor.label,
        created_by_id=actor.id,
    )
    session.add(shared)
    await session.flush()  # gives it its id, for the log
    _record(session, actor, "created", shared)
    await session.commit()
    return SharedPageCreated(token=shared.token, expires_at=shared.expires_at)


async def read_shared_page(
    session: AsyncSession, token: str, actor: Actor
) -> SharedPageRead | None:
    """The snapshot a link opens, or None when there's none, or it has expired or been revoked.
    Each opening is logged, so the person who shared it can see it was used."""
    shared = await session.scalar(select(SharedPage).where(SharedPage.token == token))
    if shared is None or not is_active(shared):
        return None
    _record(session, actor, "opened", shared)
    await session.commit()
    filters = DashboardFilters.model_validate(shared.filters)
    return SharedPageRead(
        page=shared.page,
        college=COLLEGE_NAMES.get(filters.organization or ""),
        filters=filters,
        as_of=shared.created_at,
        data_updated_at=shared.data_updated_at,
        expires_at=shared.expires_at,
        hidden_group_size=SHARED_PAGE_HIDDEN_GROUP_SIZE,
        privacy_rule=PRIVACY_RULE,
        tabs=[
            SharedTab(label=tab["label"], dashboard=Dashboard.model_validate(tab["dashboard"]))
            for tab in shared.tabs
        ],
    )


async def revoke_shared_page(
    session: AsyncSession, shared_page_id: uuid.UUID, actor: Actor
) -> bool:
    """Stop a link working, at once. False when there's no such link. Only the person who made it
    or a SuperAdmin can (Forbidden otherwise); links from before sign-in was enforced have no
    maker, so only a SuperAdmin. Revoking one again changes nothing: it keeps who revoked it
    first."""
    shared = await session.get(SharedPage, shared_page_id)
    if shared is None:
        return False
    made_it = actor.id is not None and shared.created_by_id == actor.id
    if not made_it and Permission.COMMAND_CENTER not in actor.permissions:
        raise Forbidden("Only the person who made this link, or a SuperAdmin, can revoke it.")
    if shared.revoked_at is None:
        shared.revoked_at = datetime.now(UTC)
        shared.revoked_by = actor.label
        _record(session, actor, "revoked", shared)
        await session.commit()
    return True


def leave_out_small_groups(dashboard: Dashboard) -> Dashboard:
    """The dashboard as a link may hold it: every stat tile, item, column and trend point behind 10
    or fewer students, or behind a number of students it doesn't know, loses its value and its
    count. Done once, before the snapshot is stored, so neither the page nor the API ever holds
    them."""
    dashboard.stats = [_hide_stat_if_small(stat) for stat in dashboard.stats]
    for panel in dashboard.panels:
        if isinstance(panel, BarsPanel | PiePanel):
            panel.items = [_hide_if_small(item) for item in panel.items]
        elif isinstance(panel, ProgressPanel):
            panel.items = [_hide_progress_if_small(item) for item in panel.items]
        elif isinstance(panel, ColumnsPanel):
            _hide_small_columns(panel)
        elif isinstance(panel, TrendPanel):
            _hide_small_points(panel)
        elif isinstance(panel, GroupedBarsPanel):
            for group in panel.groups:
                group.items = [_hide_if_small(item) for item in group.items]
            if _is_small(panel.reference_student_count):
                panel.reference = panel.reference_display = panel.reference_student_count = None
    dashboard.notes = _notes_without_hidden_groups(dashboard)
    return dashboard


# Student Journey's note on a chart's missing columns, e.g. '"Title" has no column for No survey;
# Orientation experience, 1 to 4: none of those students came back (0%).' (journey_views).
_NO_COLUMN_NOTE = re.compile(r'^"(?P<title>[^"]+)" has no column for (?P<names>.+?): (?P<why>.+)$')


def _notes_without_hidden_groups(dashboard: Dashboard) -> list[str]:
    """A note names no group its chart leaves out: "none of those students came back (0%)" would
    give a hidden group's value away. The chart's caption names the group as left out instead."""
    left_out: dict[str, set[str]] = {}
    for panel in dashboard.panels:
        if isinstance(panel, ColumnsPanel | TrendPanel):
            labels = {series.key: series.label for series in panel.series}
            left_out[panel.title] = {
                name
                for cell in panel.hidden
                for name in (cell.category, f"{labels[cell.series]}, {cell.category}")
            }
    notes = []
    for note in dashboard.notes:
        match = _NO_COLUMN_NOTE.match(note)
        if match is None or match["title"] not in left_out:
            notes.append(note)
            continue
        names = [n for n in match["names"].split("; ") if n not in left_out[match["title"]]]
        if names:
            notes.append(f'"{match["title"]}" has no column for {"; ".join(names)}: {match["why"]}')
    return notes


def _is_small(student_count: int | None) -> bool:
    return student_count is None or student_count <= SHARED_PAGE_HIDDEN_GROUP_SIZE


def _hide_if_small(item: BreakdownItem) -> BreakdownItem:
    if not _is_small(item.student_count):
        return item
    return BreakdownItem(
        label=item.label, value=None, display=HIDDEN_DISPLAY, hidden=True, slot=item.slot
    )


def _hide_stat_if_small(stat: DashboardStat) -> DashboardStat:
    """A tile with no number to give ("—") stays as it is. Its detail goes too: it can name the
    count, e.g. "3 of 40 who rated it"."""
    if stat.value == NO_VALUE or not _is_small(stat.student_count):
        return stat
    return DashboardStat(label=stat.label, value=HIDDEN_DISPLAY, detail="", hidden=True)


def _blank_small_cells(panel: ColumnsPanel | TrendPanel) -> list[tuple[int, str, list[str]]]:
    """Each column or point behind 10 or fewer students loses its value and its count, and is
    listed in `panel.hidden`. Returns, for each row with any left out, its index, its category
    and the series left out."""
    keys = [series.key for series in panel.series]
    counts = panel.student_counts or [{} for _ in panel.rows]
    rows, kept_counts, left_out = [], [], []
    for index, (row, row_counts) in enumerate(zip(panel.rows, counts, strict=True)):
        small = [key for key in keys if _is_small(row_counts.get(key))]
        category = str(row.get(panel.x_key))
        panel.hidden += [HiddenColumn(category=category, series=key) for key in small]
        rows.append({**row, **dict.fromkeys(small)})
        kept_counts.append({key: n for key, n in row_counts.items() if key not in small})
        if small:
            left_out.append((index, category, small))
    panel.rows, panel.student_counts = rows, kept_counts
    return left_out


def _add_note(panel: ColumnsPanel | TrendPanel, left_out: list[str], separator: str) -> None:
    """Names what's left out in the caption, under the chart."""
    if left_out:
        note = f"Left out, {HIDDEN_DISPLAY}: {separator.join(left_out)}."
        panel.caption = f"{panel.caption} {note}" if panel.caption else note


def _hide_small_columns(panel: ColumnsPanel) -> None:
    """A row with a column left out keeps only its category and its values: its other keys hold
    counts, e.g. "4 students"."""
    keys = [series.key for series in panel.series]
    labels = {series.key: series.label for series in panel.series}
    left_out = _blank_small_cells(panel)
    for index, _, _ in left_out:
        row = panel.rows[index]
        panel.rows[index] = {panel.x_key: row.get(panel.x_key)} | {
            key: row.get(key) for key in keys
        }
    _add_note(
        panel,
        [
            f"{category}, {labels[key]}" if len(keys) > 1 else category
            for _, category, small in left_out
            for key in small
        ],
        separator="; ",
    )


def _hide_small_points(panel: TrendPanel) -> None:
    """A point left out is absent, not zero: a gap in its line."""
    labels = {series.key: series.label for series in panel.series}
    _add_note(
        panel,
        [
            # "2021" when the whole cohort is left out, "2021 (Math)" when only some lines are.
            category
            if len(small) == len(panel.series)
            else f"{category} ({', '.join(labels[key] for key in small)})"
            for _, category, small in _blank_small_cells(panel)
        ],
        separator=", ",
    )


def _hide_progress_if_small(item: ProgressItem) -> ProgressItem:
    """The target and the benchmark stay: they're the college's plan and every student pooled."""
    if not _is_small(item.student_count):
        return item
    return item.model_copy(
        update={"value": None, "display": HIDDEN_DISPLAY, "student_count": None, "hidden": True}
    )


def is_active(shared: SharedPage) -> bool:
    """Not revoked, and not expired."""
    return shared.revoked_at is None and shared.expires_at > datetime.now(UTC)


def _record(session: AsyncSession, actor: Actor, verb: str, shared: SharedPage) -> None:
    """Log it by its id, never its token: more people read the log than got the link."""
    record_activity(
        session,
        actor,
        f"shared_page.{verb}",
        "shared_page",
        shared.id,
        organization=shared.filters.get("organization"),
        details={"page": shared.page, "tabs": [tab["label"] for tab in shared.tabs]},
    )
