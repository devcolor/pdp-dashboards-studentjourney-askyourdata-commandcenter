"""Answer questions from insights: pick the one a question asks, run it, and fill in its bullets.

An insight answers one of two ways: a strategy (catalog ids the chart builder writes SQL from, so it
gets the small-group guard) or handwritten SQL returning `x`, `value` and, for more than one line,
`series`. Either way its bullets are sentences with {placeholders} that interpolation fills from the
rows, so the words always match the numbers. A placeholder names a figure, and a line when there's
more than one:

    {latest}  {first}  {min}  {max}  {mean}   values, with the unit ("62%")
    {change}                                  first to latest: "up 8 points", "down 3 points"
    {latest_x}  {first_x}                     the x of the latest or first value ("2025")
    {latest:English}                          the same for one line
    {gap_min:English|Math}  {gap_max:…}  {gap_latest:…}   one line minus another, in points
    {gap_range:English|Math}                  the smallest to the largest gap: "10 to 22 points"

One library serves every college: the college is filled in when an insight runs. Each college's
answer is kept on the insight and made again only when the data has changed since.
"""

import re
import statistics
import uuid
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from app.models.insight import Insight, InsightCategory
from app.schemas.chart import ChartPoint, ChartResult, CollegeCode
from app.schemas.insight import (
    ChartNumber,
    InsightAnswer,
    InsightDefinition,
    InsightMatch,
    InsightPreview,
    InsightSummary,
    SqlChart,
    WrittenBullet,
)
from app.services.activity import ANONYMOUS, Actor, record_activity
from app.services.chart_catalog import COLLEGES, MIN_GROUP_SIZE
from app.services.charts import ChartSpecError, fetch_rows, run_chart
from app.services.data_status import data_last_updated
from app.services.insight_matching import select_insight
from app.services.sql_workspace import SqlWorkspaceError

PUBLISHED = "published"
# A question Askme couldn't answer from a published insight, logged for analysts.
UNANSWERED = "ask.unanswered"
# The only bullet when the data has nothing for the question yet, as for a college with no courses.
NO_DATA = "There's no data for this question yet."
# When every bullet names a line too few students are behind.
TOO_FEW = f"Too few students to say more: groups under {MIN_GROUP_SIZE} are left out."
_PLACEHOLDER = re.compile(r"\{(\w+)(?::([^{}]+))?\}")


class InsightError(Exception):
    """An insight that can't be answered as written; the message is for the analyst."""


class MissingLine(InsightError):
    """A bullet names a line the rows have no values for: wrong name, or too few students."""

    def __init__(self, message: str, line: str | None) -> None:
        super().__init__(message)
        self.line = line


# Why a recipe can't be answered as written, for the analyst; anything else is the server's.
_CANT_ANSWER = (InsightError, ChartSpecError, SqlWorkspaceError, ValidationError)


async def list_published(session: AsyncSession) -> list[InsightSummary]:
    """Published insights by category, each in its place."""
    insights = await session.scalars(
        select(Insight)
        .join(Insight.category)
        .where(Insight.status == PUBLISHED)
        .order_by(InsightCategory.sort_order, Insight.sort_order, Insight.created_at)
    )
    return [
        InsightSummary(
            id=insight.id,
            category=insight.category.name,
            question=insight.definition["question"],
            title=insight.definition["title"],
        )
        for insight in insights
    ]


async def published_insights(session: AsyncSession) -> list[Insight]:
    """Every published insight, newest first: on a tie, find_insight picks the newest."""
    return list(
        await session.scalars(
            select(Insight)
            .where(Insight.status == PUBLISHED)
            .order_by(Insight.created_at.desc(), Insight.id)
        )
    )


def find_insight(question: str, insights: list[Insight]) -> Insight | None:
    """The insight whose keywords appear most in the question, if any do; its own question wins.
    On a tie, the one whose matched keywords say more (are longer: "gateway math" over "gateway"
    and "math"), then the newest."""
    asked = question.strip().lower()
    best: tuple[tuple[int, int], Insight] | None = None
    for insight in insights:
        definition = insight.definition
        if asked == definition["question"].lower():
            return insight
        hits = [keyword for keyword in definition["keywords"] if keyword.lower() in asked]
        score = (len(hits), sum(len(keyword) for keyword in hits))
        if hits and (best is None or score > best[0]):
            best = (score, insight)
    return best[1] if best else None


async def ask(
    session: AsyncSession,
    engine: AsyncEngine,
    question: str,
    college: CollegeCode,
    *,
    actor: Actor = ANONYMOUS,
    match_out: list[InsightMatch] | None = None,
) -> InsightAnswer | None:
    """The college's answer from the published insight the question asks, or None when none does.
    One that can't be answered as written comes back needing attention, and isn't kept."""
    published = await published_insights(session)
    insight, matching = await select_insight(
        session, question, college, published, find_insight(question, published), actor
    )
    if match_out is not None:
        match_out.append(matching)
    if insight is None:
        return None
    if matching.method == "ai":
        definition_used = insight.definition
        await session.refresh(insight, attribute_names=["status", "definition", "answer"])
        if insight.status != PUBLISHED or insight.definition != definition_used:
            matching.status = "unavailable"
            matching.message = "That saved insight changed while matching. Please ask again."
            matching.candidates = []
            return None
    data_updated_at = await data_last_updated(session)
    if kept := (insight.answer or {}).get(college):
        answer = InsightAnswer.model_validate(kept)
        if answer.data_updated_at == data_updated_at:  # made from the latest data
            return answer
    answer = await answer_for(
        engine, insight.definition, college, data_updated_at, insight.id, allow_retired=True
    )
    if answer.needs_attention is None:
        # A new dict, so the JSON column sees the change.
        insight.answer = {**(insight.answer or {}), college: answer.model_dump(mode="json")}
        await session.commit()
    return answer


async def record_unanswered(
    session: AsyncSession, question: str, college: CollegeCode, actor: Actor, *, reason: str
) -> None:
    """Keep a question no published insight answered, for analysts (Command Center › Questions)."""
    record_activity(
        session,
        actor,
        UNANSWERED,
        "question",
        uuid.uuid7(),  # a question isn't kept anywhere else, so it has no id of its own
        organization=college,
        details={"question": question, "reason": reason},
    )
    await session.commit()


async def answer_for(
    engine: AsyncEngine,
    definition: dict[str, Any] | InsightDefinition,
    college: CollegeCode,
    data_updated_at: datetime | None,
    insight_id: uuid.UUID | None = None,
    *,
    allow_retired: bool = False,
) -> InsightAnswer:
    """The recipe's answer for the college, or one saying why it needs an analyst's attention.
    A published insight keeps answering with measures retired since (`allow_retired`); a recipe
    being previewed or published may not use them. A stored recipe (a dict) is checked first."""
    if isinstance(definition, InsightDefinition):
        question = definition.question
    else:
        question = str(definition.get("question", ""))
    try:
        recipe = (
            definition
            if isinstance(definition, InsightDefinition)
            else InsightDefinition.model_validate(definition)
        )
        return await build_answer(
            engine, recipe, college, data_updated_at, insight_id, allow_retired=allow_retired
        )
    except _CANT_ANSWER as error:
        return InsightAnswer(
            insight_id=insight_id,
            question=question,
            college=college,
            chart=None,
            bullets=[],
            needs_attention=reason_for(error),
            computed_at=None,
            data_updated_at=data_updated_at,
        )


async def build_answer(
    engine: AsyncEngine,
    recipe: InsightDefinition,
    college: CollegeCode,
    data_updated_at: datetime | None,
    insight_id: uuid.UUID | None = None,
    *,
    allow_retired: bool = False,
) -> InsightAnswer:
    """Run the recipe for the college as the analyst and fill in its bullets."""
    chart = await _run_recipe(engine, recipe, college, allow_retired=allow_retired)
    return InsightAnswer(
        insight_id=insight_id,
        question=recipe.question,
        college=college,
        chart=chart,
        bullets=_fill_bullets(recipe.bullets, chart) if chart.rows else [NO_DATA],
        computed_at=datetime.now(UTC),
        data_updated_at=data_updated_at,
    )


async def build_preview(
    engine: AsyncEngine,
    recipe: InsightDefinition,
    college: CollegeCode,
    data_updated_at: datetime | None,
) -> InsightPreview:
    """The recipe's answer as Askme would show it, for writing it: the numbers its chart offers
    and how each bullet reads. A bullet that can't be filled says why and keeps the chart, so the
    analyst sees what to fix next to the data."""
    try:
        chart = await _run_recipe(engine, recipe, college, allow_retired=False)
    except _CANT_ANSWER as error:
        return InsightPreview(
            insight_id=None,
            question=recipe.question,
            college=college,
            chart=None,
            bullets=[],
            needs_attention=reason_for(error),
            computed_at=None,
            data_updated_at=data_updated_at,
        )
    if not chart.rows:
        written, bullets = [], [NO_DATA]
    else:
        written = [_write(template, chart, college) for template in recipe.bullets]
        filled = [bullet.text for bullet in written if bullet.text is not None]
        left_out = any(bullet.note for bullet in written)
        bullets = filled or ([TOO_FEW] if left_out else [])
    return InsightPreview(
        insight_id=None,
        question=recipe.question,
        college=college,
        chart=chart,
        bullets=bullets,
        computed_at=datetime.now(UTC),
        data_updated_at=data_updated_at,
        numbers=chart_numbers(chart),
        written_bullets=written,
    )


async def _run_recipe(
    engine: AsyncEngine, recipe: InsightDefinition, college: CollegeCode, *, allow_retired: bool
) -> ChartResult:
    """The recipe's chart for the college, titled."""
    if recipe.sql is not None:
        chart = await _run_sql(engine, recipe.sql, college)
    else:  # InsightDefinition holds exactly one: a strategy or a query
        chart = await run_chart(engine, recipe.chart, college, allow_retired=allow_retired)
    # A recipe previewed before it has a title keeps the chart's own (SQL has none of its own).
    if recipe.title or not chart.title:
        chart.title = f"{recipe.title or 'Untitled'}, at {COLLEGES[college]}"
    return chart


def reason_for(error: Exception) -> str:
    """Why an insight can't be answered, in plain words, without pydantic's detail."""
    if isinstance(error, ValidationError):
        return " ".join(problem["msg"].removeprefix("Value error, ") for problem in error.errors())
    return str(error)


def _fill_bullets(templates: list[str], chart: ChartResult) -> list[str]:
    """Each bullet filled in. One naming a line the chart has, but with every value hidden by the
    small-group guard, is left out; one naming a line the chart doesn't have is a recipe to fix."""
    rows, suffix = _rows_and_suffix(chart)
    filled = []
    for template in templates:
        try:
            filled.append(interpolate(template, rows, suffix))
        except MissingLine as error:
            if error.line is not None and error.line not in chart.series:
                raise
    return filled or ([TOO_FEW] if templates else [])


def _write(template: str, chart: ChartResult, college: CollegeCode) -> WrittenBullet:
    """One bullet as it reads for the college, or why it doesn't, by _fill_bullets' rules."""
    rows, suffix = _rows_and_suffix(chart)
    try:
        return WrittenBullet(template=template, text=interpolate(template, rows, suffix))
    except MissingLine as error:
        if error.line is None or error.line in chart.series:
            behind = error.line or "it"
            note = f"Left out at {COLLEGES[college]}: too few students behind {behind}."
            return WrittenBullet(template=template, text=None, note=note)
        return WrittenBullet(template=template, text=None, problem=str(error))
    except InsightError as error:
        return WrittenBullet(template=template, text=None, problem=str(error))
    except ValueError, IndexError:  # a gap between lines with no x in common
        problem = f"Those two lines have no {chart.x_label.lower()} in common to compare."
        return WrittenBullet(template=template, text=None, problem=problem)


def _rows_and_suffix(chart: ChartResult) -> tuple[list[dict[str, Any]], str]:
    return [point.model_dump() for point in chart.rows], "%" if chart.unit == "%" else " students"


# What a bullet can say about a chart, in the order the Insight Builder offers it.
_LINE_FIGURES = [
    ("latest", "Latest value"),
    ("change", "Change, first to latest"),
    ("first", "First value"),
    ("min", "Lowest"),
    ("min_x", "Where it's lowest"),
    ("max", "Highest"),
    ("max_x", "Where it's highest"),
    ("mean", "Average"),
]
_MAX_GROUPS_TO_PAIR = 4
_GAP_FIGURES = [
    ("gap_latest", "Latest gap"),
    ("gap_range", "Smallest to largest gap"),
    ("gap_min", "Smallest gap"),
    ("gap_max", "Largest gap"),
]


def chart_numbers(chart: ChartResult) -> list[ChartNumber]:
    """Every number a bullet can use on this chart, with what it reads as now: the first and
    latest x, each line's figures (unnamed when there's one line), the gap between each pair of
    lines, and on a chart with one line, each group across it (and, for a few, each pair's gap).
    One the rows can't give (too few students behind it) isn't offered."""
    rows, suffix = _rows_and_suffix(chart)
    x_label = chart.x_label.lower()
    one_line = len(chart.series) == 1
    candidates = [
        ("The chart", f"Latest {x_label}", "latest_x"),
        ("The chart", f"First {x_label}", "first_x"),
    ]
    for line in chart.series:
        group = "The chart" if one_line else line
        candidates += [
            (group, label, figure if one_line else f"{figure}:{line}")
            for figure, label in _LINE_FIGURES
        ]
    if one_line:
        # Groups side by side: each one's value, and with a few, the gap between each pair (a
        # chart over many years would offer a gap for every pair of years).
        groups = list(dict.fromkeys(str(row["x"]) for row in rows))
        candidates += [("Each group", group, f"at:{group}") for group in groups]
        if len(groups) <= _MAX_GROUPS_TO_PAIR:
            candidates += [
                (f"{first} minus {second}", "Gap", f"gap_at:{first}|{second}")
                for index, first in enumerate(groups)
                for second in groups[index + 1 :]
            ]
    for index, first in enumerate(chart.series):
        for second in chart.series[index + 1 :]:
            candidates += [
                (f"{first} minus {second}", label, f"{figure}:{first}|{second}")
                for figure, label in _GAP_FIGURES
            ]
    numbers = []
    for group, label, token in candidates:
        try:
            text = interpolate(f"{{{token}}}", rows, suffix)
        except InsightError, ValueError, IndexError:  # too few students, or no x in common
            continue
        numbers.append(ChartNumber(group=group, label=label, token=token, text=text))
    return numbers


async def _run_sql(engine: AsyncEngine, recipe: SqlChart, college: CollegeCode) -> ChartResult:
    """Handwritten SQL for the college, shaped like a chart from the builder."""
    sql = recipe.sql_query.replace("{college}", f"'{college}'")  # a CollegeCode, never free text
    rows = await fetch_rows(engine, sql)
    if rows and not {"x", "value"} <= set(rows[0]):
        raise InsightError("Its SQL must return columns named x and value (and series for lines).")
    points = [
        ChartPoint(
            x=str(row["x"]),
            series=str(row.get("series") or recipe.value_label),
            value=None if row["value"] is None else float(row["value"]),
        )
        for row in rows
    ]
    return ChartResult(
        title="",
        kind=recipe.kind,
        available_kinds=[recipe.kind],
        unit=recipe.unit,
        x_label=recipe.x_label,
        series=list(dict.fromkeys(point.series for point in points)),
        rows=points,
        left_out_groups=[],
        hidden_count=sum(point.value is None for point in points),
        sql=sql,
        notes=recipe.notes,
        fields=recipe.fields,
    )


# Interpolation


def _number(value: float) -> str:
    rounded = round(value, 1)
    return f"{rounded:g}" if rounded != int(rounded) else str(int(rounded))


def interpolate(template: str, rows: list[dict[str, Any]], suffix: str) -> str:
    """The bullet with each {placeholder} replaced by its figure from the rows."""
    lines: dict[str, list[tuple[str, float]]] = {}
    # Every x on the chart, with a value or too few students behind it, by its name in lowercase.
    groups: dict[str, str] = {}
    for row in rows:
        groups.setdefault(str(row["x"]).strip().lower(), str(row["x"]))
        if row["value"] is not None:
            lines.setdefault(row["series"], []).append((row["x"], row["value"]))
    points = "points" if suffix == "%" else suffix.strip()

    def value(number: float) -> str:
        return f"{_number(number)}{suffix}"

    def difference(number: float) -> str:
        return f"{_number(number)} {points}".strip()

    def line(name: str | None) -> list[tuple[str, float]]:
        chosen = lines.get(name) if name else next(iter(lines.values()), None)
        if not chosen:
            raise MissingLine(
                f"There's no line called {name!r} in the results." if name else "No rows.", name
            )
        return chosen

    def gap(argument: str | None) -> list[float]:
        if not argument or "|" not in argument:
            raise InsightError("A gap names two lines: {gap_min:English|Math}.")
        first, second = (dict(line(name.strip())) for name in argument.split("|", 1))
        return [first[x] - second[x] for x in first if x in second]

    def at(group: str | None) -> float:
        """The value for one group across the chart, on a chart with one line: {at:Part-time}."""
        if not group:
            raise InsightError("Name the group: {at:Part-time}.")
        if len(lines) > 1:
            raise InsightError(
                f"{{at:{group}}} is for a chart with one line. With several, name a line: "
                f"{{latest:{next(iter(lines))}}}."
            )
        wanted = group.strip().lower()
        for x, number in line(None):
            if str(x).strip().lower() == wanted:
                return number
        if wanted in groups:  # on the chart, but too few students are behind it
            raise MissingLine(f"Too few students are behind {group!r}.", None)
        # Named, so a retry uses the chart's own words ("First generation", not "Yes").
        named = ", ".join(repr(name) for name in groups.values())
        raise InsightError(f"There's no {group!r} across the chart. Its groups are {named}.")

    def gap_at(argument: str | None) -> float:
        if not argument or "|" not in argument:
            raise InsightError("A gap names two groups: {gap_at:Full-time|Part-time}.")
        first, second = argument.split("|", 1)
        return at(first) - at(second)

    def change(points_: list[tuple[str, float]]) -> str:
        delta = points_[-1][1] - points_[0][1]
        if round(delta, 1) == 0:
            return "unchanged"
        return f"{'up' if delta > 0 else 'down'} {difference(abs(delta))}"

    figures: dict[str, Callable[[str | None], str]] = {
        "latest": lambda name: value(line(name)[-1][1]),
        "first": lambda name: value(line(name)[0][1]),
        "min": lambda name: value(min(v for _, v in line(name))),
        "max": lambda name: value(max(v for _, v in line(name))),
        "mean": lambda name: value(statistics.fmean(v for _, v in line(name))),
        "change": lambda name: change(line(name)),
        "latest_x": lambda name: line(name)[-1][0],
        "first_x": lambda name: line(name)[0][0],
        "max_x": lambda name: max(line(name), key=lambda point: point[1])[0],
        "min_x": lambda name: min(line(name), key=lambda point: point[1])[0],
        "at": lambda group: value(at(group)),
        "gap_at": lambda argument: difference(gap_at(argument)),
        "gap_min": lambda argument: difference(min(gap(argument))),
        "gap_max": lambda argument: difference(max(gap(argument))),
        "gap_latest": lambda argument: difference(gap(argument)[-1]),
        "gap_range": lambda argument: (
            f"{_number(min(gap(argument)))} to {difference(max(gap(argument)))}"
        ),
    }

    def fill(match: re.Match[str]) -> str:
        figure, argument = match.group(1), match.group(2)
        if figure not in figures:
            raise InsightError(f"{{{figure}}} isn't a figure a bullet can use.")
        return figures[figure](argument)

    return _PLACEHOLDER.sub(fill, template)
