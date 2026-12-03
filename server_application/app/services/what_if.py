"""Askme What-If: measure an outcome's gap between a lever's two groups in one college's latest
data, then estimate what moving students across it could mean (app/services/what_if_math.py).

Outcomes and levers come from the chart catalog (Measure.outcome_column, Grouping.lever), so a
college's own upload becomes a lever the same way it becomes a Chart Studio grouping. The SQL is
built from catalog pieces only, runs read-only as the analyst, and leaves the browser out of it:
only group counts come back, and a group under the minimum is refused, never shown.

A what-if saves as a Student Insight of its measured gap (the outcome across cohort years, split by
the lever), never its estimate: Askme answers it for every college from the latest data.
"""

import time
import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from app.core.service_errors import BadRequest
from app.schemas.chart import ChartSpec
from app.schemas.insight import InsightDefinition, InsightDraft, InsightRef
from app.schemas.what_if import (
    WhatIfAnswer,
    WhatIfDraft,
    WhatIfDraftRequest,
    WhatIfGroup,
    WhatIfLever,
    WhatIfOptions,
    WhatIfOutcome,
    WhatIfPlan,
    WhatIfRange,
    WhatIfRequest,
)
from app.services.activity import Actor, record_activity
from app.services.chart_catalog import (
    GROUPINGS,
    MEASURES,
    MIN_GROUP_SIZE,
    Grouping,
    Lever,
    Measure,
    Plan,
)
from app.services.charts import fetch_rows, sql_text
from app.services.insight_library import NO_CATEGORY, find_same_query, list_categories
from app.services.what_if_math import Comparison, Group, Range

MEASURED = "what_if.measured"
UNKNOWN = "Unknown"


def _outcome(measure: Measure) -> WhatIfOutcome:
    return WhatIfOutcome(id=measure.id, label=measure.label, definition=measure.definition)


def _lever(grouping: Grouping, lever: Lever) -> WhatIfLever:
    return WhatIfLever(
        id=grouping.id,
        label=grouping.label,
        group=lever.group,
        action=lever.action,
        note=grouping.note,
        plans=lever.plan and lever.plan.unit,
    )


def options() -> WhatIfOptions:
    return WhatIfOptions(
        outcomes=[_outcome(m) for m in MEASURES.values() if m.outcome_column and not m.retired],
        levers=[_lever(g, g.lever) for g in GROUPINGS.values() if g.lever and not g.retired],
        min_group_size=MIN_GROUP_SIZE,
    )


def ai_choices() -> dict[str, list[dict[str, str]]]:
    """The outcomes and levers an AI picks from, by id: What-If's AI reads a question into them,
    and Askme Analyst's hands a what-if to them."""
    choices = options()
    return {
        "outcomes": [
            {"id": o.id, "label": o.label, "definition": o.definition} for o in choices.outcomes
        ],
        "levers": [
            {"id": lever.id, "label": lever.label, "asks": lever.action} for lever in choices.levers
        ],
    }


def plan_unit(lever: str) -> str | None:
    """What Askme Planner counts for this lever, e.g. "tutoring sessions"; None for none."""
    grouping = GROUPINGS.get(lever)
    plan = grouping and grouping.lever and grouping.lever.plan
    return plan.unit if plan else None


def is_choice(outcome: str, lever: str) -> bool:
    """Whether an AI's pick is a real lever, and a real outcome or none (""): the page keeps the
    outcome already chosen."""
    choices = options()
    return outcome in {"", *(o.id for o in choices.outcomes)} and lever in {
        each.id for each in choices.levers
    }


def _pick(request: WhatIfRequest | WhatIfDraftRequest) -> tuple[Measure, Grouping, Lever]:
    measure, grouping = MEASURES.get(request.outcome), GROUPINGS.get(request.lever)
    if measure is None or not measure.outcome_column or measure.retired:
        raise BadRequest(f"{request.outcome!r} isn't an outcome Askme What-If can measure.")
    if grouping is None or not grouping.lever or grouping.retired:
        raise BadRequest(f"{request.lever!r} isn't a lever Askme What-If can move.")
    return measure, grouping, grouping.lever


def build_query(measure: Measure, grouping: Grouping, college: str) -> str:
    """Per cohort year and group: how many students, and how many reached the outcome. Students
    whose outcome isn't known yet (the latest cohort, before next fall) aren't counted."""
    column = measure.outcome_column
    return f"""SELECT cohort_year,
       {grouping.value} AS grp,
       count(*) AS students,
       count(*) FILTER (WHERE {column}) AS reached
FROM ar_cohort_records
WHERE organization = {sql_text(college)}
  AND {column} IS NOT NULL
GROUP BY 1, 2
ORDER BY 1, 2;"""


def _add(groups: list[Group]) -> Group:
    return Group(sum(g.students for g in groups), sum(g.reached for g in groups))


def _split(rows: list[dict[str, Any]], lever: str) -> tuple[Group, Group, int, str]:
    """The rows' "did" and "didn't" groups (every other known group), the students in neither,
    and the "didn't" group's name."""
    did = _add([Group(int(r["students"]), int(r["reached"])) for r in rows if r["grp"] == lever])
    others = [r for r in rows if r["grp"] not in (lever, UNKNOWN)]
    didnt = _add([Group(int(r["students"]), int(r["reached"])) for r in others])
    unknown = sum(int(r["students"]) for r in rows if r["grp"] == UNKNOWN)
    return did, didnt, unknown, " or ".join(sorted({str(r["grp"]) for r in others}))


def _range(value: Range) -> WhatIfRange:
    return WhatIfRange(value=value.value, low=value.low, high=value.high)


def _group(label: str, group: Group) -> WhatIfGroup:
    return WhatIfGroup(label=label, students=group.students, reached=group.reached, rate=group.rate)


async def _plan(engine: AsyncEngine, plan: Plan, college: str, cohorts: list[int]) -> WhatIfPlan:
    """Askme Planner: the work each student in the lever's group took, over the same cohorts."""
    sql = plan.per_cohort.format(college=sql_text(college))
    rows = [row for row in await fetch_rows(engine, sql) if row["cohort_year"] in cohorts]
    students = sum(int(row["students"]) for row in rows)
    work = sum(int(row["work"] or 0) for row in rows)
    return WhatIfPlan(
        unit=plan.unit,
        each=plan.each,
        students=students,
        per_student=work / students if students >= MIN_GROUP_SIZE else None,
        sql=sql,
    )


async def measure(
    engine: AsyncEngine, session: AsyncSession, actor: Actor, request: WhatIfRequest
) -> WhatIfAnswer:
    """Measure the gap for `cohorts` cohorts combined, up to `cohort_year` (the latest with a
    known outcome, unless one is asked for), estimate `students` moved, the students `target`
    takes and, for a lever with a plan, the work each student takes; and log it."""
    outcome, grouping, lever = _pick(request)
    sql = build_query(outcome, grouping, request.college)
    started = time.perf_counter()
    rows = await fetch_rows(engine, sql)
    measured_ms = round((time.perf_counter() - started) * 1000)

    years = sorted({int(row["cohort_year"]) for row in rows})
    year = request.cohort_year if request.cohort_year is not None else (years or [0])[-1]
    if year not in years:
        raise BadRequest(f"There's no {year} cohort with a known {outcome.label.lower()} yet.")
    combined = [y for y in years if y <= year][-request.cohorts :]
    did, didnt, unknown, didnt_label = _split(
        [row for row in rows if row["cohort_year"] in combined], lever.group
    )
    if min(did.students, didnt.students) < MIN_GROUP_SIZE:
        more = " Try combining more cohorts." if len(combined) < len(years) else ""
        note = f" {grouping.note}" if grouping.note else ""
        raise BadRequest(
            f"Fewer than {MIN_GROUP_SIZE} students are in a group of {grouping.label.lower()} "
            f"with a known {outcome.label.lower()}.{more}{note}"
        )

    comparison = Comparison(did, didnt)
    try:
        estimate = comparison.shift(request.students)
    except ValueError as error:
        raise BadRequest(str(error)) from error
    gap = comparison.gap
    per_student = Range(*(value / comparison.everyone for value in (gap.value, gap.low, gap.high)))
    needed = None if request.target is None else comparison.students_needed(request.target)
    plan = lever.plan and await _plan(engine, lever.plan, request.college, combined)

    record_activity(
        session,
        actor,
        MEASURED,
        "what_if",
        uuid.uuid7(),  # a what-if isn't kept anywhere else, so it has no id of its own
        organization=request.college,
        details={
            "outcome": outcome.id,
            "outcome_label": outcome.label,
            "lever": grouping.id,
            "lever_label": grouping.label,
            "cohort_year": year,
            "cohorts": len(combined),
            "did": vars(did),
            "didnt": vars(didnt),
            "students": request.students,
            "target": request.target,
            "plan_per_student": plan and plan.per_student,
            "measured_ms": measured_ms,
        },
    )
    await session.commit()
    return WhatIfAnswer(
        college=request.college,
        outcome=_outcome(outcome),
        lever=_lever(grouping, lever),
        cohort_year=year,
        first_cohort_year=combined[0],
        cohort_years=years,
        did=_group(lever.group, did),
        didnt=_group(didnt_label, didnt),
        unknown_students=unknown,
        rate=comparison.rate,
        gap=_range(gap),
        clear_gap=gap.clear,
        per_student=_range(per_student),
        students=request.students,
        estimate=_range(estimate),
        target=request.target,
        students_needed=needed,
        plan=plan,
        sql=sql,
        measured_ms=measured_ms,
    )


# Askme Analyst's rule for a Student Insight's keywords: 3 to 8.
MAX_KEYWORDS = 8


def _keywords(outcome: Measure, lever: Lever) -> list[str]:
    """The outcome's words, then the lever's, each once: what a question about this gap uses."""
    words = dict.fromkeys([outcome.label.lower(), *outcome.outcome_keywords, *lever.keywords])
    return list(words)[:MAX_KEYWORDS]


def insight_definition(outcome: Measure, grouping: Grouping, lever: Lever) -> InsightDefinition:
    """The gap as a Student Insight's recipe: catalog ids the server writes the SQL from, and
    bullets filled from its two lines."""
    did, versus, name = lever.group, lever.versus, outcome.label.lower()
    return InsightDefinition(
        question=f"How does {name} compare for students who {lever.action}?",
        title=f"{outcome.label} by {grouping.label[0].lower()}{grouping.label[1:]}",
        keywords=_keywords(outcome, lever),
        bullets=[
            f"{outcome.label} was {{latest:{did}}} for students who {lever.action}, against "
            f"{{latest:{versus}}} for the rest, in the latest cohort.",
            f"The gap ran {{gap_range:{did}|{versus}}} across cohorts.",
            "A gap shows the groups differ, not that one causes the other: Askme What-If "
            "estimates what moving students across it could mean.",
        ],
        chart=ChartSpec(
            intent="trend",
            measures=[outcome.id],
            across="cohort_year",
            split_by=grouping.id,
            kind="line",
        ),
    )


async def insight_draft(session: AsyncSession, request: WhatIfDraftRequest) -> WhatIfDraft:
    """The what-if's gap as a Student Insight draft, in the category that names its outcome (the
    first category when none does), and the published insight that already shows it, if one
    does. Nothing is saved or run: saving is POST /insights."""
    outcome, grouping, lever = _pick(request)
    categories = await list_categories(session)
    if not categories:
        raise BadRequest(NO_CATEGORY)
    name = outcome.label.lower()
    category = next((c for c in categories if name in c.name.lower()), categories[0])
    definition = insight_definition(outcome, grouping, lever)
    same = await find_same_query(session, definition.model_dump(mode="json"))
    return WhatIfDraft(
        insight_draft=InsightDraft(
            category_id=category.id, category=category.name, definition=definition
        ),
        same_query_as=same and InsightRef(id=same.id, question=same.definition["question"]),
    )
