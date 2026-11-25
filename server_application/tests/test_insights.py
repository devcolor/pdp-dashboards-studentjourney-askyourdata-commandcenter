"""Askme's insights: the starter nine, matching a question, running it, and filling its bullets."""

import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.models.insight import Insight
from app.schemas.chart import ChartPoint, ChartResult
from app.schemas.insight import InsightDefinition, names_the_college
from app.services.insights import (
    NO_DATA,
    TOO_FEW,
    InsightError,
    MissingLine,
    _fill_bullets,
    _write,
    chart_numbers,
    find_insight,
    interpolate,
)
from tests.database import fetch_mappings

needs_postgresql = pytest.mark.skipif(
    settings.database_engine != "postgresql", reason="Insights run their SQL on PostgreSQL."
)

ROWS = [
    {"x": "2020", "series": "English", "value": 57.0},
    {"x": "2020", "series": "Math", "value": 47.0},
    {"x": "2021", "series": "English", "value": 61.0},
    {"x": "2021", "series": "Math", "value": 39.0},
]


def _ask(client: TestClient, question: str, college: str = "EXAMPLE_B") -> dict | None:
    response = client.post("/api/v1/askme/ask", json={"question": question, "college": college})
    assert response.status_code == 200, response.text
    return response.json()["answer"]


def test_every_college_starts_with_nine_published_insights_in_three_categories(
    client: TestClient,
) -> None:
    listed = client.get("/api/v1/askme/insights").json()

    assert len(listed) == 9
    assert list(dict.fromkeys(item["category"] for item in listed)) == [
        "Retention & Persistence",
        "Gateway Courses",
        "Credits & Completion",
    ]
    for row in fetch_mappings("SELECT definition FROM insights"):
        definition = row["definition"]  # SQLite hands JSON back as text
        if isinstance(definition, str):
            InsightDefinition.model_validate_json(definition)
        else:
            InsightDefinition.model_validate(definition)


@needs_postgresql
@pytest.mark.usefixtures("normalized_tables")
@pytest.mark.parametrize(
    "college", ["EXAMPLE_B", "EXAMPLE_A"]
)  # MockCollege isn't in the tests' data
def test_each_starter_insight_runs_and_fills_its_bullets(client: TestClient, college: str) -> None:
    for item in client.get("/api/v1/askme/insights").json():
        answer = _ask(client, item["question"], college)

        assert answer is not None and answer["insight_id"] == item["id"]
        assert answer["needs_attention"] is None, (item["question"], answer["needs_attention"])
        assert answer["chart"]["title"].startswith(item["title"])
        assert answer["bullets"] and not any("{" in bullet for bullet in answer["bullets"])
        # Term-to-term reads term enrollments, which the tests' data doesn't have.
        assert answer["chart"]["rows"] or answer["bullets"] == [NO_DATA], item["question"]


@needs_postgresql
@pytest.mark.usefixtures("normalized_tables")
def test_a_question_in_other_words_finds_its_insight_and_keeps_its_answer_per_college(
    client: TestClient,
) -> None:
    first = _ask(client, "How many students finish gateway math?")
    again = _ask(client, "Gateway completion, please")
    elsewhere = _ask(client, "Gateway completion, please", "EXAMPLE_A")

    assert first is not None and first["chart"]["title"].endswith("at Example College B")
    assert first["source"] == "insight"
    assert first["chart"]["series"] == ["Gateway English, year 1", "Gateway math, year 1"]
    assert again is not None and again["computed_at"] == first["computed_at"]  # kept, not rerun
    assert elsewhere is not None and elsewhere["chart"]["title"].endswith("at Example College A")


def test_bullets_are_filled_from_the_rows() -> None:
    filled = interpolate(
        "In {latest_x}, {latest:English} and {latest:Math}; English led by "
        "{gap_range:English|Math}, least {gap_min:English|Math}, most {gap_max:English|Math}, "
        "lately {gap_latest:English|Math}. Math is {change:Math}, between {min:Math} and "
        "{max:Math}, from {first:Math} in {first_x}; English is {mean:English} on average.",
        ROWS,
        "%",
    )

    assert filled == (
        "In 2021, 61% and 39%; English led by 10 to 22 points, least 10 points, most 22 points, "
        "lately 22 points. Math is down 8 points, between 39% and 47%, from 47% in 2020; "
        "English is 59% on average."
    )


@pytest.mark.parametrize(
    "template", ["{median}", "{latest:Science}", "{gap_min:English}", "{gap_min}"]
)
def test_a_bullet_that_cant_be_filled_says_why(template: str) -> None:
    with pytest.raises(InsightError):
        interpolate(template, ROWS, "%")


def _definition(**answer_with: object) -> dict:
    return {
        "question": "Q?",
        "title": "T",
        "keywords": ["q"],
        "bullets": ["{latest}"],
        **answer_with,
    }


_SQL = {"kind": "line", "x_label": "Year", "value_label": "Rate", "unit": "%", "fields": ["Year"]}


@pytest.mark.parametrize(
    "answer_with",
    [
        {},
        {
            "chart": {"measures": ["retention"], "across": "cohort_year"},
            "sql": {**_SQL, "sql_query": "SELECT 1 WHERE organization = {college}"},
        },
        {"sql": {**_SQL, "sql_query": "SELECT x, value FROM ar_cohort_records"}},
        {"sql": {**_SQL, "sql_query": "SELECT x, value FROM t -- WHERE org = {college}"}},
    ],
    ids=["neither", "both", "sql-without-college", "college-only-in-a-comment"],
)
def test_a_recipe_has_one_way_to_answer_and_names_its_college(answer_with: dict) -> None:
    with pytest.raises(ValueError):
        InsightDefinition.model_validate(_definition(**answer_with))


@pytest.mark.parametrize(
    "sql, names_it",
    [
        ("SELECT x, value FROM t WHERE organization = {college}", True),
        ("SELECT x, value FROM t WHERE organization = {college} -- only ours", True),
        ("SELECT x, value FROM t WHERE organization = '{college}'", False),
        ("SELECT x, value FROM t -- WHERE organization = {college}", False),
        ("SELECT x, value FROM t /* WHERE organization = {college} */", False),
        ("SELECT x, value FROM t /* it's */ WHERE organization = {college}", True),
        ("SELECT '{college}' AS x, 1 AS value FROM t", False),
        ("SELECT $q$ {college} $q$ AS x, 1 AS value FROM t", False),
        ("SELECT x, value FROM t WHERE organization = {college} AND note <> 'it''s'", True),
        ("SELECT x, value FROM t", False),
    ],
)
def test_the_college_placeholder_must_be_in_the_query_not_in_a_comment_or_quotes(
    sql: str, names_it: bool
) -> None:
    assert names_the_college(sql) is names_it


def test_sql_without_its_college_is_refused_with_a_message_not_an_error(client: TestClient) -> None:
    sql = {**_SQL, "sql_query": "SELECT x, value FROM t -- {college}"}
    response = client.post(
        "/api/v1/insights/preview", json={"definition": {"sql": sql}, "college": "EXAMPLE_B"}
    )

    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "validation_error"
    assert "{college}" in str(error["details"])


def _chart(rows: list[ChartPoint], series: list[str]) -> ChartResult:
    return ChartResult(
        title="T",
        kind="line",
        available_kinds=["line"],
        unit="%",
        x_label="Year",
        series=series,
        rows=rows,
        left_out_groups=[],
        hidden_count=0,
        sql="",
    )


def test_a_bullet_about_a_line_too_few_students_are_behind_is_left_out() -> None:
    chart = _chart(
        [
            ChartPoint(x="2021", series="English", value=61),
            ChartPoint(x="2021", series="Math", value=None),
        ],
        ["English", "Math"],
    )

    assert _fill_bullets(["{latest:English}", "{latest:Math}"], chart) == ["61%"]
    assert _fill_bullets(["{latest:Math}"], chart) == [TOO_FEW]
    with pytest.raises(InsightError):  # not a line the chart has: the recipe needs fixing
        _fill_bullets(["{latest:Science}"], chart)


def test_a_chart_offers_each_number_a_bullet_can_use_with_what_it_reads_now() -> None:
    chart = _chart([ChartPoint(**row) for row in ROWS], ["English", "Math"])
    numbers = {number.token: number for number in chart_numbers(chart)}

    assert numbers["latest_x"].text == "2021" and numbers["latest_x"].label == "Latest year"
    assert numbers["latest:English"].text == "61%" and numbers["latest:English"].group == "English"
    assert numbers["change:Math"].text == "down 8 points"
    assert numbers["gap_latest:English|Math"].text == "22 points"
    assert numbers["gap_latest:English|Math"].group == "English minus Math"
    # Each one reads in a bullet exactly as it reads here.
    for number in numbers.values():
        assert interpolate(f"{{{number.token}}}", ROWS, "%") == number.text


def test_one_line_offers_unnamed_numbers_and_none_a_hidden_line_cant_give() -> None:
    one_line = _chart([ChartPoint(**row) for row in ROWS[::2]], ["English"])
    hidden = _chart(
        [
            ChartPoint(x="2021", series="English", value=61),
            ChartPoint(x="2021", series="Math", value=None),
        ],
        ["English", "Math"],
    )

    assert {number.token for number in chart_numbers(one_line)} >= {"latest", "change", "first_x"}
    # No line names: a group across the chart is named only by at and gap_at.
    assert all(
        ":" not in number.token or number.token.startswith(("at:", "gap_at:"))
        for number in chart_numbers(one_line)
    )
    assert not any("Math" in number.token for number in chart_numbers(hidden))


def test_each_bullet_says_how_it_reads_or_why_it_cant() -> None:
    chart = _chart(
        [
            ChartPoint(x="2021", series="English", value=61),
            ChartPoint(x="2021", series="Math", value=None),
        ],
        ["English", "Math"],
    )

    read = _write("English reached {latest:English}.", chart, "EXAMPLE_B")
    hidden = _write("{latest:Math}", chart, "EXAMPLE_B")
    wrong = _write("{latest:Science}", chart, "EXAMPLE_B")
    unknown = _write("{median}", chart, "EXAMPLE_B")

    assert read.text == "English reached 61%." and read.problem is None and read.note is None
    assert hidden.text is None and hidden.problem is None
    assert hidden.note == "Left out at Example College B: too few students behind Math."
    assert wrong.text is None and "no line called 'Science'" in (wrong.problem or "")
    assert unknown.problem == "{median} isn't a figure a bullet can use."


GROUPS = [
    {"x": "Full-time", "series": "Retention", "value": 58},
    {"x": "Part-time", "series": "Retention", "value": 41},
    {"x": "Unknown", "series": "Retention", "value": None},
]


def test_a_chart_of_groups_names_each_group_and_the_gap_between_two() -> None:
    bullet = (
        "Full-time {at:Full-time}, part-time {at:part-time}: {gap_at:Full-time|Part-time} apart."
        " Highest: {max_x}. Lowest: {min_x}."
    )

    assert interpolate(bullet, GROUPS, "%") == (
        "Full-time 58%, part-time 41%: 17 points apart. Highest: Full-time. Lowest: Part-time."
    )


def test_a_group_too_few_students_are_behind_is_left_out_and_an_unknown_one_is_a_mistake() -> None:
    with pytest.raises(MissingLine):
        interpolate("{at:Unknown}", GROUPS, "%")
    # Its groups are named, so the fix uses the chart's own words.
    groups = "Its groups are 'Full-time', 'Part-time', 'Unknown'."
    with pytest.raises(InsightError, match=f"no 'Evening' across the chart. {groups}"):
        interpolate("{at:Evening}", GROUPS, "%")


def test_a_group_is_named_only_on_a_chart_with_one_line() -> None:
    with pytest.raises(InsightError, match="one line"):
        interpolate("{at:2021}", ROWS, "%")


def test_a_chart_of_groups_offers_each_group_and_each_pair() -> None:
    chart = _chart([ChartPoint(**row) for row in GROUPS], ["Retention"])
    numbers = {number.token: number.text for number in chart_numbers(chart)}

    assert numbers["at:Full-time"] == "58%" and numbers["max_x"] == "Full-time"
    assert numbers["gap_at:Full-time|Part-time"] == "17 points"
    assert "at:Unknown" not in numbers  # too few students: not offered


def _with_keywords(question: str, *keywords: str) -> Insight:
    return Insight(definition={"question": question, "keywords": list(keywords)})


def test_find_insight_picks_the_most_keywords_then_the_most_specific_then_the_newest() -> None:
    broad = _with_keywords("How many complete gateway math and English?", "gateway", "math")
    gap = _with_keywords(
        "How does retention compare for gateway math?", "retention", "gateway math"
    )
    older = _with_keywords(
        "How does retention compare for gateway math, again?", "retention", "gateway math"
    )
    # Newest first, as published_insights lists them.
    insights = [broad, gap, older]

    # Two keywords each: "retention" and "gateway math" say more than "gateway" and "math".
    assert find_insight("Does gateway math in year 1 change retention?", insights) is gap
    # More keywords still wins over longer ones.
    assert find_insight("Is gateway math hard?", [gap, broad]) is broad
    assert find_insight("Anything about housing?", insights) is None
