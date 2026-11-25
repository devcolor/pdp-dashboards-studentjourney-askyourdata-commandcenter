"""AI matches a question to published metadata; saved recipes still supply every answer."""

import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from pydantic import SecretStr

from app.core.config import Settings, settings
from app.schemas.insight import InsightAnswer
from app.services import ai_call, insight_matching, insights
from tests.database import fetch_mappings


@pytest.fixture
def matching(monkeypatch, no_live_claude_credentials):
    monkeypatch.setattr(Settings, "database_engine", property(lambda self: "postgresql"))
    monkeypatch.setattr(settings, "ANTHROPIC_API_KEY", SecretStr("test-key-not-a-credential"))
    monkeypatch.setattr(settings, "ASK_AI_ENABLED", True)
    parse = AsyncMock()

    class Client:
        def __init__(self, **kwargs):
            self.messages = SimpleNamespace(parse=parse)

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

    monkeypatch.setattr(ai_call.anthropic, "AsyncAnthropic", Client)

    async def answer_for(engine, definition, college, updated, insight_id, **kwargs):
        return InsightAnswer(
            insight_id=insight_id,
            question=definition["question"],
            college=college,
            chart=None,
            bullets=["Saved result from the selected recipe."],
            data_updated_at=updated,
            computed_at=None,
        )

    monkeypatch.setattr(insights, "answer_for", answer_for)
    return parse


def select(parse, *ids, status="matched", confidence="high", stop="end_turn"):
    parse.return_value = SimpleNamespace(
        stop_reason=stop,
        parsed_output=insight_matching.Selection(
            status=status, insight_ids=list(ids), confidence=confidence
        ),
    )


def ask(client, question="Do our learners return the following autumn?"):
    return client.post("/api/v1/askme/ask", json={"question": question, "college": "MOCK"})


def test_exact_published_question_never_calls_model(client, matching):
    item = client.get("/api/v1/askme/insights").json()[0]
    response = ask(client, item["question"])
    assert response.status_code == 200, response.text
    assert response.json()["match"]["method"] == "exact"
    assert response.json()["answer"]["insight_id"] == item["id"]
    matching.assert_not_called()


def test_paraphrase_returns_only_saved_answer_for_selected_college(client, matching):
    item = client.get("/api/v1/askme/insights").json()[0]
    select(matching, item["id"])
    response = ask(client)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["answer"]["source"] == "insight"
    assert body["answer"]["college"] == "MOCK"
    assert body["answer"]["insight_id"] == item["id"]
    assert body["match"]["status"] == "matched" and body["match"]["method"] == "ai"
    assert body["match"]["candidates"][0]["question"] == item["question"]
    kwargs = matching.call_args.kwargs
    stable, question = kwargs["messages"][0]["content"]
    assert stable["cache_control"] == {"type": "ephemeral"}
    assert json.loads(question["text"])["college"] == "MOCK"
    assert set(json.loads(stable["text"])) == {"catalog", "published_insights"}
    for record in json.loads(stable["text"])["published_insights"]:
        assert set(record) == {"id", "category", "definition"}
        assert set(record["definition"]) == {"question", "title", "keywords", "chart", "sql"}
    details = fetch_mappings("SELECT details FROM activity_log WHERE action = 'ask.matched'")[0][
        "details"
    ]
    details = json.loads(details) if isinstance(details, str) else details
    assert details["status"] == "matched" and details["insight_id"] == item["id"]
    assert "test-key-not-a-credential" not in json.dumps(details)


def test_broad_question_returns_existing_question_choices_not_arbitrary_answer(client, matching):
    items = client.get("/api/v1/askme/insights").json()[:2]
    select(matching, *(item["id"] for item in items), status="ambiguous")
    response = ask(client, "Good morning, any data on our students?")
    assert response.status_code == 200
    assert response.json()["answer"] is None
    assert response.json()["match"]["status"] == "ambiguous"
    assert [item["id"] for item in response.json()["match"]["candidates"]] == [
        item["id"] for item in items
    ]


def test_uncovered_enrollment_question_is_not_mapped_to_retention(client, matching):
    select(matching, status="unmatched")
    response = ask(client, "good morning, any data on student enrollment")
    assert response.json()["answer"] is None
    assert response.json()["match"]["status"] == "unmatched"
    assert "couldn't find a saved answer" in response.json()["match"]["message"]


@pytest.mark.parametrize("confidence", ["medium", "low"])
def test_uncertain_selection_requires_user_choice(client, matching, confidence):
    item = client.get("/api/v1/askme/insights").json()[0]
    select(matching, item["id"], confidence=confidence)
    assert ask(client).json()["match"]["status"] == "ambiguous"


def test_disabled_matching_preserves_keyword_fallback(client, matching, monkeypatch):
    monkeypatch.setattr(settings, "ASK_AI_ENABLED", False)
    response = ask(client, "Gateway completion, please")
    assert response.status_code == 200
    assert response.json()["match"]["method"] == "keywords"
    assert response.json()["answer"]["source"] == "insight"
    assert "turned off" in response.json()["match"]["message"]
    matching.assert_not_called()


def test_uncertain_no_match_requests_clarification(client, matching):
    select(matching, status="unmatched", confidence="low")
    response = ask(client)
    assert response.json()["answer"] is None
    assert response.json()["match"]["status"] == "ambiguous"
    assert "more specific" in response.json()["match"]["message"]


def test_college_ai_switch_is_respected(client, matching):
    client.patch("/api/v1/command-center/ai-settings", json={"ai_enabled": False})
    response = ask(client)
    assert response.json()["match"]["status"] == "disabled"
    matching.assert_not_called()


def test_missing_key_is_not_reported_as_semantic_no_match(client, matching, monkeypatch):
    monkeypatch.setattr(settings, "ANTHROPIC_API_KEY", SecretStr(""))
    response = ask(client)
    assert response.json()["match"]["status"] == "disabled"
    assert "not configured" in response.json()["match"]["message"]
    matching.assert_not_called()


def test_model_allowlist_is_respected(client, matching):
    client.patch("/api/v1/command-center/ai-settings", json={"allowed_models": []})
    response = ask(client)
    assert response.json()["match"]["status"] == "disabled"
    matching.assert_not_called()


@pytest.mark.parametrize("question", ["Student ID 123456", "Email person@example.edu"])
def test_identifiers_are_not_sent_to_claude(client, matching, question):
    assert ask(client, question).status_code == 400
    matching.assert_not_called()


@pytest.mark.parametrize("failure", [TimeoutError(), ValueError("malformed provider output")])
def test_provider_failures_do_not_mean_no_insight_exists(client, matching, failure):
    matching.side_effect = failure
    response = ask(client)
    assert response.status_code == 200
    assert response.json()["answer"] is None
    assert response.json()["match"]["status"] == "unavailable"
    assert "none answers" not in response.json()["match"]["message"]


def test_keyword_hit_is_not_used_after_enabled_ai_reports_no_match(client, matching):
    select(matching, status="unmatched")
    response = ask(client, "Which gateway courses have enrollment counts?")
    assert response.json()["answer"] is None
    assert response.json()["match"]["status"] == "unmatched"


@pytest.mark.parametrize("stop", ["max_tokens", "refusal"])
def test_incomplete_model_output_cannot_select_an_insight(client, matching, stop):
    item = client.get("/api/v1/askme/insights").json()[0]
    select(matching, item["id"], stop=stop)
    assert ask(client).json()["match"]["status"] == "unavailable"


def test_unknown_ids_are_rejected(client, matching):
    select(matching, "fabricated-id")
    assert ask(client).json()["match"]["status"] == "unavailable"


@pytest.mark.parametrize("state", ["draft", "retired"])
def test_unpublished_ids_are_never_selected(client, matching, state):
    item = client.get("/api/v1/askme/insights").json()[0]
    # Restore starter content after the test, including on assertion failure.
    import uuid

    from sqlalchemy import update

    from app.models.insight import Insight
    from tests.database import with_session

    async def change(session, value):
        await session.execute(
            update(Insight).where(Insight.id == uuid.UUID(item["id"])).values(status=value)
        )
        await session.commit()

    with_session(lambda session: change(session, state))
    try:
        select(matching, item["id"])
        assert ask(client).json()["match"]["status"] == "unavailable"
        context = json.loads(matching.call_args.kwargs["messages"][0]["content"][0]["text"])
        assert item["id"] not in {record["id"] for record in context["published_insights"]}
    finally:
        with_session(lambda session: change(session, "published"))


def test_large_catalog_fails_without_partial_matching(client, matching, monkeypatch):
    monkeypatch.setattr(insight_matching, "MAX_INSIGHTS", 1)
    assert ask(client).json()["match"]["status"] == "unavailable"
    matching.assert_not_called()
