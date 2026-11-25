"""Askme Analyst: Claude writes an insight recipe, the server runs and checks it, and the draft
saves through POST /insights. Claude's replies are faked; the recipes run on the test database."""

import json
from dataclasses import dataclass, field
from types import SimpleNamespace
from unittest.mock import AsyncMock

import anthropic
import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr, ValidationError

from app.core.access import Role
from app.core.config import settings
from app.schemas.askme_analyst import DraftReply
from app.services import ai_call, question_rules
from app.services.question_rules import ONE_PERSON_REASON, ONE_PERSON_RULE, QUESTION_NOT_KEPT
from tests.ai import api_error
from tests.database import execute, fetch_mappings
from tests.people import sign_in_as

pytestmark = pytest.mark.skipif(
    settings.database_engine != "postgresql", reason="Insights run their SQL on PostgreSQL."
)

QUESTION = "Do part-time students come back the next fall as often as full-time students?"
RECIPE = {
    "question": "How does retention compare for full- and part-time students?",
    "title": "Retention, full- and part-time",
    "keywords": ["part-time", "full-time", "retention"],
    "bullets": ["Retention is {latest} for the latest cohort, {change} since {first_x}."],
    "chart": {"measures": ["retention"], "across": "cohort_year", "intent": "trend"},
}


@pytest.fixture(autouse=True)
def starter_library_only() -> None:
    yield
    execute("DELETE FROM insights WHERE created_by <> 'starter'")


@pytest.fixture
def claude(monkeypatch) -> AsyncMock:
    """Claude's parse call, faked: set its replies with `reply`."""
    monkeypatch.setattr(settings, "ANTHROPIC_API_KEY", SecretStr("test-key-not-a-credential"))
    monkeypatch.setattr(settings, "ASK_AI_ENABLED", True)
    parse = AsyncMock()

    class Client:
        def __init__(self, **kwargs):
            self.beta = SimpleNamespace(messages=SimpleNamespace(parse=parse))

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

    monkeypatch.setattr(ai_call.anthropic, "AsyncAnthropic", Client)
    return parse


def _category() -> str:
    return fetch_mappings("SELECT name FROM insight_categories ORDER BY sort_order")[0]["name"]


def _reply(insight: dict | None = None, *, can_chart: bool = True, reason: str = "", **extra):
    output = DraftReply.model_validate(
        {
            "about_one_person": extra.pop("about_one_person", False),
            "can_chart": can_chart,
            "reason": reason,
            "category": extra.pop("category", _category()),
            "insight": insight,
            "what_if": extra.pop("what_if", None),
        }
    )
    return SimpleNamespace(
        stop_reason=extra.pop("stop", "end_turn"),
        parsed_output=output,
        model=extra.pop("model", "claude-opus-5-5"),
        usage=SimpleNamespace(input_tokens=1000, output_tokens=200),
    )


@dataclass
class Asked:
    """An ask through the page's stream: the HTTP status when it never started (401, 403), else its
    last line's status, the answer or why there's none, and each step as it started."""

    status: int
    result: dict | None = None
    message: str | None = None
    reason: str | None = None
    steps: list[tuple[str, int]] = field(default_factory=list)


def _ask(client: TestClient, question: str = QUESTION, college: str = "EXAMPLE_B") -> Asked:
    response = client.post(
        "/api/v1/askme-with-ai/analyst/stream", json={"question": question, "college": college}
    )
    if response.status_code != 200:
        return Asked(response.status_code, message=response.json()["error"]["message"])
    lines = [json.loads(line) for line in response.text.splitlines()]
    steps = [(line["step"], line["attempt"]) for line in lines if line["type"] == "step"]
    last = lines[-1]
    if last["type"] == "complete":
        return Asked(200, result=last["result"], steps=steps)
    assert last["type"] == "error", last
    return Asked(last["status"], message=last["message"], reason=last.get("reason"), steps=steps)


@pytest.fixture
def analyst(client: TestClient) -> TestClient:
    sign_in_as(client, Role.ANALYST)
    return client


def test_only_those_who_write_insights_can_ask(anonymous_client: TestClient, claude) -> None:
    anonymous = _ask(anonymous_client)
    sign_in_as(anonymous_client, Role.STUDENT_SUPPORT, email="support@college.edu")
    support = _ask(anonymous_client)

    assert anonymous.status == 401
    assert support.status == 403
    claude.assert_not_called()


def test_nothing_is_sent_while_the_servers_ai_switch_is_off(
    analyst: TestClient, claude, monkeypatch
) -> None:
    monkeypatch.setattr(settings, "ASK_AI_ENABLED", False)

    response = _ask(analyst)

    assert (response.status, response.reason) == (503, "server_off")
    assert "Braid's server" in response.message
    claude.assert_not_called()


@pytest.fixture
def admin(client: TestClient) -> TestClient:
    """A SuperAdmin, who sets AI Settings and may write insights too."""
    sign_in_as(client, Role.SUPER_ADMIN, email="admin@college.edu")
    return client


def _allow(client: TestClient, models: list[str]) -> None:
    allowed = client.patch("/api/v1/command-center/ai-settings", json={"allowed_models": models})
    assert allowed.status_code == 200, allowed.text


@pytest.mark.usefixtures("normalized_tables")
def test_the_first_model_ai_settings_allows_answers(admin: TestClient, claude) -> None:
    _allow(admin, ["claude-sonnet-5-5"])
    claude.return_value = _reply(RECIPE, model="claude-sonnet-5-5")

    body = _ask(admin).result

    assert claude.await_args.kwargs["model"] == "claude-sonnet-5-5"
    assert body["model_label"] == "Claude Sonnet 5.5" and body["insight_draft"] is not None


def test_nothing_is_sent_when_no_askme_model_is_allowed(admin: TestClient, claude) -> None:
    _allow(admin, ["claude-haiku-5-5"])

    response = _ask(admin)

    assert response.status == 503
    assert "Claude Opus 5.5 or Claude Sonnet 5.5" in response.message
    claude.assert_not_called()


def test_a_question_with_a_student_identifier_is_never_sent(analyst: TestClient, claude) -> None:
    response = _ask(analyst, "How is student id 123456789 doing?")

    assert response.status == 400
    claude.assert_not_called()


@pytest.mark.usefixtures("normalized_tables")
def test_the_answer_query_and_draft_come_back_and_the_draft_saves_as_ai(
    analyst: TestClient, claude
) -> None:
    claude.return_value = _reply(RECIPE)

    body = _ask(analyst).result
    draft = body["insight_draft"]
    saved = analyst.post("/api/v1/insights", json=draft)
    asked = fetch_mappings("SELECT details FROM activity_log WHERE action = 'askme_analyst.asked'")

    assert claude.await_count == 1
    assert body["not_an_insight"] is None
    assert body["answer"]["chart"]["rows"] and "ar_cohort_records" in body["answer"]["chart"]["sql"]
    assert "'EXAMPLE_B'" in body["answer"]["chart"]["sql"]
    assert body["answer"]["source"] == "ai"
    assert body["model"] == "claude-opus-5-5" and body["model_label"] == "Claude Opus 5.5"
    assert body["answer"]["bullets"][0].startswith("Retention is ")
    assert "{" not in body["answer"]["bullets"][0]
    assert draft["source"] == "ai" and draft["category"] == _category()
    assert draft["definition"]["chart"]["measures"] == ["retention"]
    assert saved.status_code == 201, saved.text
    assert saved.json()["status"] == "draft" and saved.json()["source"] == "ai"
    assert asked[0]["details"]["drafted"] is True and asked[0]["details"]["attempts"] == 1
    assert "similar_to" not in asked[0]["details"] and "sent_back" not in asked[0]["details"]
    assert body["same_query_as"] is None


@pytest.mark.usefixtures("normalized_tables")
def test_a_draft_a_published_insight_already_runs_says_which_and_cant_be_published(
    analyst: TestClient, claude
) -> None:
    claude.return_value = _reply(RECIPE)
    first = analyst.post("/api/v1/insights", json=_ask(analyst).result["insight_draft"]).json()
    while_a_draft = _ask(analyst).result["same_query_as"]
    execute(f"UPDATE insights SET status = 'published' WHERE id = '{first['id']}'")

    body = _ask(analyst).result
    again = analyst.post("/api/v1/insights", json=body["insight_draft"]).json()
    refused = analyst.patch(f"/api/v1/insights/{again['id']}", json={"status": "published"})
    asked = fetch_mappings(
        "SELECT details FROM activity_log WHERE action = 'askme_analyst.asked'"
        " ORDER BY occurred_at DESC LIMIT 1"
    )

    same = {"id": first["id"], "question": RECIPE["question"]}
    assert while_a_draft is None  # drafts may repeat a query while they're worked on
    assert body["same_query_as"] == same
    assert asked[0]["details"]["same_query_as"] == same
    assert refused.status_code == 409 and refused.json()["error"]["code"] == "duplicate_query"


@pytest.mark.usefixtures("normalized_tables")
def test_a_typed_number_goes_back_to_claude_once_to_fix(analyst: TestClient, claude) -> None:
    typed = {**RECIPE, "bullets": ["Retention is 58% in 2024."]}
    claude.side_effect = [_reply(typed), _reply(RECIPE)]

    body = _ask(analyst).result
    fix_request = claude.await_args_list[1].kwargs["messages"][-1]["content"]

    assert claude.await_count == 2
    assert "'58%'" in fix_request and "placeholder" in fix_request
    assert body["insight_draft"]["definition"]["bullets"] == RECIPE["bullets"]
    # Why it was sent back is logged, to see which rule trips Claude most.
    asked = fetch_mappings("SELECT details FROM activity_log WHERE action = 'askme_analyst.asked'")
    assert asked[0]["details"]["attempts"] == 2
    assert "'58%'" in asked[0]["details"]["sent_back"][0][0]
    assert [set(each) for each in asked[0]["details"]["tries"]] == [
        {"seconds", "output_tokens"}
    ] * 2


@pytest.mark.usefixtures("normalized_tables")
def test_an_unnamed_figure_on_several_lines_goes_back_to_name_the_line(
    analyst: TestClient, claude
) -> None:
    split = {"measures": ["retention"], "across": "cohort_year", "split_by": "gender"}
    unnamed = {**RECIPE, "chart": split, "bullets": ["Retention is {latest} overall."]}
    named = {**unnamed, "bullets": ["Retention is {latest:Female} for women."]}
    claude.side_effect = [_reply(unnamed), _reply(named)]

    body = _ask(analyst).result
    fix_request = claude.await_args_list[1].kwargs["messages"][-1]["content"]

    assert claude.await_count == 2
    assert "{latest}" in fix_request and "several lines" in fix_request
    assert body["insight_draft"]["definition"]["bullets"] == named["bullets"]


@pytest.mark.usefixtures("normalized_tables")
def test_a_chart_with_no_values_says_the_data_has_none(analyst: TestClient, claude) -> None:
    empty = {
        **RECIPE,
        "chart": None,
        "bullets": ["The top value is {max}."],
        "sql": {
            "sql_query": "SELECT 'x' AS x, 1.0 AS value FROM ar_cohort_records "
            "WHERE organization = {college} AND false",
            "kind": "bars",
            "x_label": "Program",
            "value_label": "Credit completion",
            "unit": "%",
            "fields": ["Program of study"],
            "notes": [],
        },
    }
    claude.return_value = _reply(empty)

    body = _ask(analyst).result

    assert body["insight_draft"] is None
    assert "has no values for this chart" in body["not_an_insight"]
    assert "under 10 students" not in body["not_an_insight"]


@pytest.mark.usefixtures("normalized_tables")
def test_still_wrong_after_the_fix_means_no_draft_and_says_why(analyst: TestClient, claude) -> None:
    wrong = {**RECIPE, "bullets": ["Retention is {latest:Zebras}."]}
    claude.return_value = _reply(wrong, category="Not a category")

    body = _ask(analyst).result

    assert claude.await_count == 2
    assert body["insight_draft"] is None
    assert body["answer"]["chart"]["rows"]  # the chart still shows, so the analyst sees why
    assert "Zebras" in body["not_an_insight"] and "Not a category" in body["not_an_insight"]


@pytest.mark.usefixtures("normalized_tables")
def test_a_question_that_cant_be_charted_says_so_without_a_retry(
    analyst: TestClient, claude
) -> None:
    claude.return_value = _reply(can_chart=False, reason="The data has no housing information.")

    body = _ask(analyst, "How many students live on campus?").result

    assert claude.await_count == 1
    assert body["answer"] is None and body["insight_draft"] is None
    assert body["not_an_insight"] == "The data has no housing information."


@pytest.mark.usefixtures("normalized_tables")
@pytest.mark.parametrize(
    ("choice", "handed_over"),
    [
        ({"outcome": "retention", "lever": "gateway_math_year_1", "students": 20}, True),
        ({"outcome": "", "lever": "tutored", "students": None}, True),  # no outcome named
        ({"outcome": "retention", "lever": "gender", "students": None}, False),  # not a lever
    ],
)
def test_a_what_if_question_is_handed_to_askme_what_if(
    analyst: TestClient, claude, choice: dict, handed_over: bool
) -> None:
    claude.return_value = _reply(can_chart=False, what_if=choice)

    body = _ask(analyst, "What if 20 more students passed gateway math?").result

    assert claude.await_count == 1  # the same call: no second AI request
    assert body["answer"] is None and body["insight_draft"] is None
    assert body["what_if"] == (choice if handed_over else None)
    # What-If's options are in what the AI is told.
    context = json.loads(claude.call_args.kwargs["messages"][0]["content"][0]["text"])
    assert {lever["id"] for lever in context["what_if"]["levers"]} >= {"tutored"}


@pytest.mark.usefixtures("normalized_tables")
def test_a_question_about_one_person_is_declined_and_not_kept(analyst: TestClient, claude) -> None:
    claude.return_value = _reply(about_one_person=True, can_chart=False)

    body = _ask(analyst, "How did Jane Doe do in gateway math?").result

    assert claude.await_count == 1
    assert body["answer"] is None and body["insight_draft"] is None
    assert body["not_an_insight"] == ONE_PERSON_REASON
    [asked] = fetch_mappings(
        "SELECT details FROM activity_log WHERE action = 'askme_analyst.asked'"
    )
    details = asked["details"]
    details = details if isinstance(details, dict) else json.loads(details)
    assert details["question"] == QUESTION_NOT_KEPT
    assert "Jane" not in json.dumps(details)
    assert ONE_PERSON_RULE in claude.call_args.kwargs["system"]


@pytest.mark.usefixtures("normalized_tables")
def test_a_reply_that_breaks_the_recipe_rules_is_sent_back(analyst: TestClient, claude) -> None:
    try:  # a recipe with both a chart and SQL: the schema refuses it
        DraftReply.model_validate(
            {
                "about_one_person": False,
                "can_chart": True,
                "reason": "",
                "category": _category(),
                "insight": {**RECIPE, "sql": {"sql_query": "SELECT 1"}},
                "what_if": None,
            }
        )
    except ValidationError as error:
        broken = error
    claude.side_effect = [broken, _reply(RECIPE)]

    body = _ask(analyst).result
    fix_request = claude.await_args_list[1].kwargs["messages"][-1]["content"]

    assert claude.await_count == 2
    assert "recipe's rules" in fix_request
    assert body["insight_draft"] is not None


def test_a_refusal_is_reported_not_retried(analyst: TestClient, claude) -> None:
    claude.return_value = _reply(RECIPE, stop="refusal")

    response = _ask(analyst)

    assert response.status == 502
    assert "declined" in response.message
    assert claude.await_count == 1


# Sounds like one there is: checked before AI is asked, at no cost


def _similar(client: TestClient, question: str):
    return client.post("/api/v1/askme-with-ai/analyst/similar", json={"question": question})


def test_a_question_like_a_published_insight_is_pointed_to_it(analyst: TestClient, claude) -> None:
    published = fetch_mappings(
        "SELECT id, definition->>'question' AS question FROM insights"
        " WHERE status = 'published' AND definition->'keywords' ? 'retention'"
    )[0]

    found = _similar(analyst, "Has our retention gone up lately?")

    assert found.status_code == 200, found.text
    assert found.json()["similar"] == {
        "id": str(published["id"]),
        "question": published["question"],
    }
    assert _similar(analyst, QUESTION).json() == {"similar": None}
    assert claude.await_count == 0


def test_only_published_insights_count_not_drafts_or_retired_ones(analyst: TestClient) -> None:
    category = fetch_mappings("SELECT id FROM insight_categories ORDER BY sort_order")[0]["id"]
    saved = analyst.post(
        "/api/v1/insights", json={"category_id": str(category), "definition": RECIPE}
    ).json()

    as_draft = _similar(analyst, QUESTION).json()["similar"]
    execute(f"UPDATE insights SET status = 'published' WHERE id = '{saved['id']}'")
    as_published = _similar(analyst, QUESTION).json()["similar"]
    execute(f"UPDATE insights SET status = 'retired' WHERE id = '{saved['id']}'")

    assert as_draft is None
    assert as_published == {
        "id": saved["id"],
        "question": RECIPE["question"],
    }
    assert _similar(analyst, QUESTION).json() == {"similar": None}


def test_a_draft_never_comes_up_even_when_it_matches_as_well(analyst: TestClient) -> None:
    category = fetch_mappings("SELECT id FROM insight_categories ORDER BY sort_order")[0]["id"]
    tied = {**RECIPE, "question": "Does retention differ by age?", "keywords": ["retention"]}
    analyst.post("/api/v1/insights", json={"category_id": str(category), "definition": tied})

    similar = _similar(analyst, "How does retention differ by gender?").json()["similar"]

    assert similar["question"] != tied["question"]


def test_only_those_who_write_insights_can_check(anonymous_client: TestClient) -> None:
    assert _similar(anonymous_client, QUESTION).status_code == 401
    sign_in_as(anonymous_client, Role.STUDENT_SUPPORT, email="support@college.edu")
    assert _similar(anonymous_client, QUESTION).status_code == 403


@pytest.mark.usefixtures("normalized_tables")
def test_asking_anyway_is_logged_with_the_insight_it_sounded_like(
    analyst: TestClient, claude
) -> None:
    claude.return_value = _reply(RECIPE)
    question = "Has our retention gone up lately?"
    sounded_like = _similar(analyst, question).json()["similar"]

    assert _ask(analyst, question).status == 200
    asked = fetch_mappings("SELECT details FROM activity_log WHERE action = 'askme_analyst.asked'")

    assert asked[0]["details"]["similar_to"] == sounded_like


# The page's steps: streamed as they start


@pytest.mark.usefixtures("normalized_tables")
def test_each_step_is_streamed_then_the_answer(analyst: TestClient, claude) -> None:
    typed = {**RECIPE, "bullets": ["Retention is 58% in 2024."]}
    claude.side_effect = [_reply(typed), _reply(RECIPE)]

    asked = _ask(analyst)

    assert asked.steps == [
        ("writing", 1),
        ("running", 1),
        ("checking", 1),
        ("writing", 2),
        ("running", 2),
        ("checking", 2),
    ]
    assert asked.result["insight_draft"]["definition"]["bullets"] == RECIPE["bullets"]


# Before anyone asks: whether AI can be used, and if not why


def _status(client: TestClient) -> dict:
    response = client.get("/api/v1/askme-with-ai/status")
    assert response.status_code == 200, response.text
    return response.json()["analyst"]


def test_the_page_checks_for_student_identifiers_as_the_server_does(analyst: TestClient) -> None:
    status = analyst.get("/api/v1/askme-with-ai/status").json()

    assert status["identifier_pattern"] == question_rules.IDENTIFIER_PATTERN
    assert status["identifier_warning"] == question_rules.IDENTIFIER_WARNING


def test_the_page_knows_ai_is_off_before_anyone_asks(
    analyst: TestClient, claude, monkeypatch
) -> None:
    assert _status(analyst) == {"ready": True, "reason": None, "message": None}

    monkeypatch.setattr(settings, "ASK_AI_ENABLED", False)

    assert _status(analyst)["reason"] == "server_off"
    claude.assert_not_called()


def test_the_college_turning_ai_off_says_why_so_the_page_stays_calm(
    admin: TestClient, claude
) -> None:
    turned_off = admin.patch("/api/v1/command-center/ai-settings", json={"ai_enabled": False})
    assert turned_off.status_code == 200, turned_off.text

    asked = _ask(admin)

    assert (asked.status, asked.reason) == (503, "ai_off")
    assert _status(admin)["reason"] == "ai_off"
    claude.assert_not_called()


def _failed() -> list[dict]:
    rows = fetch_mappings(
        "SELECT subject_id, details FROM activity_log WHERE action = 'askme_analyst.ai_failed'"
    )
    return [{"subject_id": row["subject_id"], **row["details"]} for row in rows]


def test_a_passing_failure_is_logged_and_says_try_again(analyst: TestClient, claude) -> None:
    claude.side_effect = api_error(anthropic.InternalServerError, 529)

    asked = _ask(analyst)

    assert asked.status == 502 and "Try again" in asked.message
    [failed] = _failed()
    assert (failed["error"], failed["model"], failed["question"]) == (
        "overloaded",
        "claude-opus-5-5",
        QUESTION,
    )


def test_a_rejected_key_names_a_reference_to_give_the_administrator(
    analyst: TestClient, claude
) -> None:
    claude.side_effect = api_error(anthropic.AuthenticationError, 401)

    asked = _ask(analyst)

    [failed] = _failed()
    assert failed["error"] == "key_rejected"
    assert "Braid administrator" in asked.message
    assert asked.message.endswith(f"Reference: {failed['subject_id']}")


def test_models_ai_settings_doesnt_allow_are_a_reason_of_their_own(
    admin: TestClient, claude
) -> None:
    _allow(admin, ["claude-haiku-5-5"])

    assert _status(admin)["reason"] == "models_not_allowed"
    assert _ask(admin).reason == "models_not_allowed"
