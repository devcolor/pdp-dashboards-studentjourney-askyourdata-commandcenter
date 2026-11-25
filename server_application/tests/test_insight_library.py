"""The Insight Builder's endpoints: categories, drafts, preview, publish, retire, and the switch."""

import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.services import chart_catalog as catalog
from tests.database import execute, logged

needs_postgresql = pytest.mark.skipif(
    settings.database_engine != "postgresql", reason="Insights run their SQL on PostgreSQL."
)

QUESTION = "How is zebra retention doing?"
RECIPE = {
    "question": QUESTION,
    "title": "Zebra retention, by cohort",
    "keywords": ["zebra retention"],
    "bullets": ["Retention reached {latest} in {latest_x}."],
    "chart": {"measures": ["retention"], "across": "cohort_year"},
}
# A different query from RECIPE's, for a second insight: two published ones can't run the same one.
OTHER_CHART = {"measures": ["persistence"], "across": "cohort_year"}


@pytest.fixture(autouse=True)
def starter_library_only() -> None:
    """Each test adds its own category and insights; the starter ones are left as they were."""
    yield
    execute("DELETE FROM insights WHERE created_by <> 'starter'")
    execute("DELETE FROM insight_categories WHERE created_by <> 'starter'")


def _category(client: TestClient, name: str = "Zebras") -> dict:
    response = client.post("/api/v1/insight-categories", json={"name": name})
    assert response.status_code == 201, response.text
    return response.json()


def _draft(client: TestClient, category_id: str, **changes: object) -> dict:
    response = client.post(
        "/api/v1/insights", json={"category_id": category_id, "definition": {**RECIPE, **changes}}
    )
    assert response.status_code == 201, response.text
    return response.json()


def _patch(client: TestClient, insight_id: str, **changes: object):
    return client.patch(f"/api/v1/insights/{insight_id}", json=changes)


def _preview(client: TestClient, definition: dict, college: str = "EXAMPLE_B") -> dict:
    response = client.post(
        "/api/v1/insights/preview", json={"definition": definition, "college": college}
    )
    assert response.status_code == 200, response.text
    return response.json()


def _published_questions(client: TestClient) -> list[str]:
    return [item["question"] for item in client.get("/api/v1/askme/insights").json()]


def _ask(client: TestClient, question: str = QUESTION) -> dict | None:
    return client.post(
        "/api/v1/askme/ask", json={"question": question, "college": "EXAMPLE_B"}
    ).json()["answer"]


def test_categories_are_added_renamed_moved_and_deleted_once_empty(client: TestClient) -> None:
    zebras = _category(client)
    added = client.get("/api/v1/insight-categories").json()
    duplicate = client.post("/api/v1/insight-categories", json={"name": " zebras "})
    renamed = client.patch(
        f"/api/v1/insight-categories/{zebras['id']}", json={"name": "Stripes", "position": 1}
    )
    listed = client.get("/api/v1/insight-categories").json()
    _draft(client, zebras["id"])
    while_full = client.delete(f"/api/v1/insight-categories/{zebras['id']}")
    execute("DELETE FROM insights WHERE created_by <> 'starter'")

    assert added[-1] == zebras and zebras["insight_count"] == 0
    assert duplicate.status_code == 409
    assert renamed.json()["name"] == "Stripes"
    assert [category["name"] for category in listed] == [
        "Stripes",
        "Retention & Persistence",
        "Gateway Courses",
        "Credits & Completion",
    ]
    assert [category["sort_order"] for category in listed] == [1, 2, 3, 4]
    assert while_full.status_code == 409 and "1 insight," in while_full.json()["error"]["message"]
    assert client.delete(f"/api/v1/insight-categories/{zebras['id']}").status_code == 204


def test_insights_are_drafts_until_published_and_move_within_their_category(
    client: TestClient,
) -> None:
    category = _category(client)
    first = _draft(client, category["id"])
    second = _draft(client, category["id"], question="Second?", chart=OTHER_CHART)
    _patch(client, second["id"], position=1)
    library = [item for item in client.get("/api/v1/insights/library").json()]
    ours = [item for item in library if item["category_id"] == category["id"]]

    assert first["status"] == "draft" and first["created_by"] == "Test SuperAdmin"
    assert first["needs_attention"] is None
    assert [(item["id"], item["sort_order"]) for item in ours] == [
        (second["id"], 1),
        (first["id"], 2),
    ]
    assert QUESTION not in _published_questions(client)


def test_the_library_says_which_insights_use_a_retired_measure(
    client: TestClient, monkeypatch
) -> None:
    draft = _draft(client, _category(client)["id"])
    monkeypatch.setitem(
        catalog.MEASURES,
        "retention",
        catalog.Measure(**{**vars(catalog.MEASURES["retention"]), "retired": True}),
    )
    library = {item["id"]: item for item in client.get("/api/v1/insights/library").json()}

    assert "retired" in library[draft["id"]]["needs_attention"]


@needs_postgresql
@pytest.mark.usefixtures("normalized_tables")
def test_an_insight_is_previewed_published_asked_and_retired(client: TestClient) -> None:
    draft = _draft(client, _category(client)["id"])
    preview = _preview(client, RECIPE, "EXAMPLE_A")
    not_yet_written = _preview(client, {**RECIPE, "bullets": []})
    unpublished = _ask(client)
    published = _patch(client, draft["id"], status="published")
    asked = _ask(client)
    retired = _patch(client, draft["id"], status="retired")

    assert preview["insight_id"] is None and preview["needs_attention"] is None
    assert preview["chart"]["title"] == "Zebra retention, by cohort, at Example College A"
    assert preview["bullets"][0].startswith("Retention reached ")
    assert not_yet_written["needs_attention"] is None and not_yet_written["bullets"] == []
    assert unpublished is None or unpublished["insight_id"] != draft["id"]
    assert published.status_code == 200, published.text
    assert asked is not None and asked["insight_id"] == draft["id"]
    assert retired.json()["status"] == "retired"
    assert [row["action"] for row in logged() if row["subject_id"] == draft["id"]] == [
        "insight.created",
        "insight.published",
        "insight.retired",
    ]
    assert QUESTION not in _published_questions(client)


@needs_postgresql
@pytest.mark.usefixtures("normalized_tables")
def test_a_chart_is_previewed_before_its_words_are_written(client: TestClient) -> None:
    preview = _preview(client, {"chart": RECIPE["chart"]}, "EXAMPLE_A")

    assert preview["needs_attention"] is None and preview["bullets"] == []
    assert preview["chart"]["title"] == "Retention by cohort year, at Example College A"
    assert preview["chart"]["rows"]
    assert {"latest", "latest_x", "change"} <= {number["token"] for number in preview["numbers"]}


BOXES = [
    {"measures": ["retention"], "across": "cohort_year"},
    {"measures": ["retention", "persistence"], "across": "cohort_year"},
    {"measures": ["gateway_math"], "across": "cohort_year", "split_by": "gender"},
]


@needs_postgresql
@pytest.mark.usefixtures("normalized_tables")
@pytest.mark.parametrize("boxes", BOXES)
@pytest.mark.parametrize("college", ["EXAMPLE_B", "EXAMPLE_A"])
def test_the_chart_endpoint_and_the_preview_agree_for_the_same_boxes(
    client: TestClient, boxes: dict, college: str
) -> None:
    chart = client.post("/api/v1/charts/query", json={"spec": boxes, "college": college})
    assert chart.status_code == 200, chart.text
    built = chart.json()
    previewed = _preview(client, {"chart": boxes}, college)["chart"]

    for field in ("title", "kind", "available_kinds", "unit", "x_label", "series", "rows", "sql"):
        assert previewed[field] == built[field], field


@needs_postgresql
@pytest.mark.usefixtures("normalized_tables")
@pytest.mark.parametrize("college", ["EXAMPLE_B", "EXAMPLE_A"])
def test_the_boxes_query_with_the_college_put_back_previews_the_same_rows(
    client: TestClient, college: str
) -> None:
    """What the Insight Builder starts its SQL from when someone switches from the boxes."""
    boxes = BOXES[2]
    built = client.post("/api/v1/charts/query", json={"spec": boxes, "college": college}).json()
    sql = {
        "sql_query": built["sql"].replace(f"'{college}'", "{college}"),
        "kind": built["kind"],
        "x_label": built["x_label"],
        "value_label": built["series"][0],
        "unit": built["unit"],
        "fields": built["fields"],
    }
    assert "{college}" in sql["sql_query"]

    previewed = _preview(client, {"sql": sql}, college)["chart"]

    assert previewed["rows"] == built["rows"]


@needs_postgresql
@pytest.mark.usefixtures("normalized_tables")
def test_sql_the_server_refuses_comes_back_as_why_not_an_error(client: TestClient) -> None:
    sql = {
        "sql_query": "SELECT 1 AS other FROM ar_cohort_records WHERE organization = {college}",
        "kind": "line",
        "x_label": "Year",
        "value_label": "Value",
        "unit": "%",
        "fields": [],
    }
    preview = _preview(client, {"sql": sql})

    assert preview["chart"] is None
    assert "x and value" in preview["needs_attention"]

    nowhere = {**sql, "sql_query": "SELECT x FROM nowhere WHERE {college}"}
    broken = _preview(client, {"sql": nowhere})
    assert broken["chart"] is None and broken["needs_attention"]


@needs_postgresql
@pytest.mark.usefixtures("normalized_tables")
def test_a_bullet_that_cant_be_filled_keeps_the_preview_and_says_why(client: TestClient) -> None:
    preview = _preview(
        client, {**RECIPE, "bullets": ["Retention reached {latest}.", "{latest:Zebras}"]}
    )
    latest = next(number for number in preview["numbers"] if number["token"] == "latest")
    good, bad = preview["written_bullets"]

    assert preview["needs_attention"] is None and preview["chart"]["rows"]
    assert good["text"] == f"Retention reached {latest['text']}." and good["problem"] is None
    assert bad["text"] is None and "no line called 'Zebras'" in bad["problem"]
    assert preview["bullets"] == [good["text"]]


def test_a_saved_insight_still_needs_its_words(client: TestClient) -> None:
    response = client.post(
        "/api/v1/insights",
        json={
            "category_id": _category(client)["id"],
            "definition": {**RECIPE, "question": "", "keywords": []},
        },
    )

    assert response.status_code == 422


@needs_postgresql
@pytest.mark.usefixtures("normalized_tables")
def test_publishing_is_refused_naming_the_college_that_cant_answer(client: TestClient) -> None:
    draft = _draft(client, _category(client)["id"], bullets=["{latest:Zebras}"])

    refused = _patch(client, draft["id"], status="published")
    library = {item["id"]: item for item in client.get("/api/v1/insights/library").json()}

    assert refused.status_code == 422
    message = refused.json()["error"]["message"]
    assert message.startswith("At Example College B: There's no line called 'Zebras'")
    assert library[draft["id"]]["status"] == "draft"


def test_an_insight_needs_a_category_that_exists(client: TestClient) -> None:
    response = client.post(
        "/api/v1/insights",
        json={"category_id": "019a0000-0000-7000-8000-000000000000", "definition": RECIPE},
    )

    assert response.status_code == 404


# No two published insights run the same query


def _refused_as_duplicate(response, of: dict) -> None:
    assert response.status_code == 409, response.text
    error = response.json()["error"]
    assert error["code"] == "duplicate_query"
    assert error["details"] == [{"insight_id": of["id"], "question": of["definition"]["question"]}]


def _published(client: TestClient, insight: dict) -> dict:
    """Published without running it for every college: these tests are about the rule, not the
    answers (test_an_insight_is_previewed_published_asked_and_retired runs them)."""
    execute(f"UPDATE insights SET status = 'published' WHERE id = '{insight['id']}'")
    return insight


@needs_postgresql
def test_a_second_published_insight_with_the_same_query_is_refused_naming_the_first(
    client: TestClient,
) -> None:
    category = _category(client)
    first = _published(client, _draft(client, category["id"]))
    # Other words and another chart type: still the same query. As a draft, it's kept.
    second = _draft(
        client,
        category["id"],
        question="Zebras: are they staying?",
        chart={**RECIPE["chart"], "kind": "bars", "intent": "compare"},
    )

    refused = _patch(client, second["id"], status="published")

    _refused_as_duplicate(refused, first)
    assert "Open it" in refused.json()["error"]["message"]


def test_handwritten_sql_is_the_same_query_whatever_its_case_and_spacing() -> None:
    from app.services.insight_library import query_key

    one = {"sql": {"sql_query": "SELECT x, value FROM v WHERE college = {college};"}}
    two = {"sql": {"sql_query": "select x,  value\n from v where COLLEGE = {college}"}}
    other = {"sql": {"sql_query": "SELECT x, value FROM w WHERE college = {college}"}}

    assert query_key(one) == query_key(two) != query_key(other)


@needs_postgresql
def test_changing_a_published_recipe_into_another_ones_query_is_refused(
    client: TestClient,
) -> None:
    category = _category(client)
    first = _published(client, _draft(client, category["id"]))
    other = _draft(client, category["id"], question="Second?", chart=OTHER_CHART)
    second = _published(client, other)

    refused = _patch(client, second["id"], definition={**RECIPE, "question": "Second?"})

    _refused_as_duplicate(refused, first)


def test_drafts_and_retired_insights_may_repeat_a_query(client: TestClient) -> None:
    category = _category(client)
    first = _draft(client, category["id"])
    retired = _draft(client, category["id"], question="Retired?")
    assert _patch(client, retired["id"], status="retired").status_code == 200

    second = _draft(client, category["id"], question="Second?")

    assert second["status"] == "draft" and first["status"] == "draft"
