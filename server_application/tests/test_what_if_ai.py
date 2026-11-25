"""Askme What-If: a question read into the page's choices. The AI's replies are faked; what's
checked is who may ask, which model reads it, what's sent, and what's logged."""

import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import anthropic
import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.core.access import Role
from app.core.config import settings
from app.schemas.what_if import WhatIfReading
from app.services import ai_call
from app.services.question_rules import ONE_PERSON_REASON, ONE_PERSON_RULE, QUESTION_NOT_KEPT
from tests.ai import api_error
from tests.database import fetch_mappings
from tests.people import sign_in_as

UNDERSTAND = "/api/v1/askme-with-ai/what-if/understand"
AI_STATUS = "/api/v1/askme-with-ai/status"
AI_SETTINGS = "/api/v1/command-center/ai-settings"
QUESTION = "What if 20 more students passed gateway math in their first year?"


@pytest.fixture
def claude(monkeypatch) -> AsyncMock:
    """The AI's parse call, faked: set its reply with `return_value` or `side_effect`."""
    monkeypatch.setattr(settings, "ANTHROPIC_API_KEY", SecretStr("test-key-not-a-credential"))
    monkeypatch.setattr(settings, "ASK_AI_ENABLED", True)
    parse = AsyncMock(return_value=_reply())

    class Client:
        def __init__(self, **kwargs):
            self.messages = SimpleNamespace(parse=parse)

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

    monkeypatch.setattr(ai_call.anthropic, "AsyncAnthropic", Client)
    return parse


def _reply(*, model: str = "claude-haiku-5-5", stop: str = "end_turn", **reading):
    fields = {
        "about_one_person": False,
        "can_answer": True,
        "outcome": "retention",
        "lever": "gateway_math_year_1",
        "students": 20,
        "goal": None,
        "work": None,
        "reason": "",
    } | reading
    return SimpleNamespace(
        stop_reason=stop,
        parsed_output=WhatIfReading.model_validate(fields),
        model=model,
        usage=SimpleNamespace(input_tokens=412, output_tokens=37),
    )


def _ask(client: TestClient, question: str = QUESTION):
    return client.post(UNDERSTAND, json={"question": question, "college": "EXAMPLE_B"})


def _logged(action: str) -> list[dict]:
    rows = fetch_mappings(
        f"SELECT subject_id, details FROM activity_log WHERE action = '{action}' ORDER BY id"
    )
    return [{"subject_id": row["subject_id"], **_details(row["details"])} for row in rows]


def _details(details) -> dict:
    return json.loads(details) if isinstance(details, str) else details


@pytest.fixture
def admin(client: TestClient) -> TestClient:
    """A SuperAdmin: has every AI feature, and can change AI Settings."""
    sign_in_as(client, Role.SUPER_ADMIN, email="admin@college.edu")
    return client


def test_only_people_given_askme_with_ai_can_ask(anonymous_client: TestClient, claude) -> None:
    client = anonymous_client
    anonymous = _ask(client)
    # Leadership sees Student Overview, but its role doesn't come with Askme with AI.
    sign_in_as(client, Role.LEADERSHIP, email="leader@college.edu")
    leader = _ask(client)

    assert anonymous.status_code == 401
    assert leader.status_code == 403 and "Askme with AI" in leader.json()["error"]["message"]
    # The switch opens all of it.
    assert client.get("/api/v1/askme-with-ai/what-if/options").status_code == 403
    claude.assert_not_called()


def test_a_question_is_read_into_the_choices_and_logged(admin: TestClient, claude) -> None:
    response = _ask(admin)

    assert response.status_code == 200, response.text
    assert response.json() == {
        "question": QUESTION,
        "outcome": "retention",
        "lever": "gateway_math_year_1",
        "students": 20,
        "goal": None,
        "work": None,
        "not_answerable": None,
        "model": "claude-haiku-5-5",
        "model_label": "Claude Haiku 5.5",
        "skipped_models": [],
    }
    call = claude.call_args.kwargs
    assert call["model"] == "claude-haiku-5-5"
    assert call["output_config"] == {"effort": "low"}
    # Only the options and the question are sent: no student rows, no counts.
    options, question = (block["text"] for block in call["messages"][0]["content"])
    assert set(json.loads(options)) == {"outcomes", "levers"}
    assert json.loads(question) == {"question": QUESTION}

    [logged] = _logged("what_if.asked")
    assert logged["answered"] is True
    assert logged["model"] == "claude-haiku-5-5"
    assert logged["model_choice"] == {"preferred": "claude-haiku-5-5", "skipped": []}
    assert (logged["input_tokens"], logged["output_tokens"]) == (412, 37)
    assert isinstance(logged["ai_ms"], int)


def test_the_next_model_reads_it_when_the_first_isnt_allowed(admin: TestClient, claude) -> None:
    admin.patch(AI_SETTINGS, json={"allowed_models": ["claude-sonnet-5-5"]})
    claude.return_value = _reply(model="claude-sonnet-5-5")

    response = _ask(admin).json()

    assert claude.call_args.kwargs["model"] == "claude-sonnet-5-5"
    assert response["model_label"] == "Claude Sonnet 5.5"
    assert response["skipped_models"] == ["Claude Haiku 5.5"]
    [logged] = _logged("what_if.asked")
    assert logged["model_choice"]["skipped"] == [
        {"model": "claude-haiku-5-5", "why": "not_allowed"}
    ]


def test_while_ai_cant_be_used_nothing_is_sent_and_the_question_is_kept(
    admin: TestClient, claude
) -> None:
    admin.patch(AI_SETTINGS, json={"allowed_models": ["claude-opus-5-5"]})
    not_allowed = _ask(admin)
    status = admin.get(AI_STATUS).json()["what_if"]
    admin.patch(AI_SETTINGS, json={"ai_enabled": False})
    off = _ask(admin)

    assert not_allowed.status_code == 503
    assert not_allowed.json()["error"]["code"] == "models_not_allowed"
    assert "Claude Haiku 5.5 or Claude Sonnet 5.5" in not_allowed.json()["error"]["message"]
    assert status == {
        "ready": False,
        "reason": "models_not_allowed",
        "message": not_allowed.json()["error"]["message"],
    }
    assert off.status_code == 503 and off.json()["error"]["code"] == "ai_off"
    claude.assert_not_called()
    assert [each["unavailable"] for each in _logged("what_if.asked")] == [
        "models_not_allowed",
        "ai_off",
    ]


def test_a_question_naming_a_student_is_never_sent(admin: TestClient, claude) -> None:
    response = _ask(admin, "What if student id 12345678 passed gateway math?")

    assert response.status_code == 400
    claude.assert_not_called()


@pytest.mark.parametrize(
    ("reading", "expected"),
    [
        (
            {"can_answer": False, "outcome": "", "lever": "", "reason": "Age can't be changed."},
            "Age can't be changed.",
        ),
        ({"lever": "gender"}, "It couldn't be read"),  # not a lever
        ({"outcome": "students"}, "It couldn't be read"),  # not an outcome
    ],
)
def test_only_real_options_come_back(admin: TestClient, claude, reading, expected) -> None:
    claude.return_value = _reply(**reading)

    response = _ask(admin).json()

    assert response["outcome"] is None and response["lever"] is None
    assert response["students"] is None
    assert response["not_answerable"].startswith(expected)
    assert _logged("what_if.asked")[0]["answered"] is False


def test_a_question_naming_no_outcome_keeps_the_lever(admin: TestClient, claude) -> None:
    claude.return_value = _reply(outcome="")

    response = _ask(admin, "What if 20 more students passed gateway math?").json()

    # The page keeps the outcome already chosen, and says so.
    assert response["outcome"] is None
    assert (response["lever"], response["students"]) == ("gateway_math_year_1", 20)
    assert response["not_answerable"] is None
    assert _logged("what_if.asked")[0]["answered"] is True


def test_askme_planner_questions_keep_a_goal_and_work_only_where_they_fit(
    admin: TestClient, claude
) -> None:
    question = "How many tutoring sessions would get retention to 75%, or what would 300 do?"
    claude.return_value = _reply(lever="tutored", students=None, goal=75, work=300)

    planned = _ask(admin, question).json()
    # Only a lever Askme Planner counts takes work; a goal must be a rate.
    claude.return_value = _reply(goal=140, work=300)
    unplanned = _ask(admin, question).json()

    assert (planned["lever"], planned["goal"], planned["work"]) == ("tutored", 0.75, 300)
    assert (unplanned["goal"], unplanned["work"]) == (None, None)
    options = json.loads(claude.call_args.kwargs["messages"][0]["content"][0]["text"])
    plans = {lever["id"]: lever.get("plans") for lever in options["levers"]}
    assert plans["tutored"] == "tutoring sessions" and plans["gateway_math_year_1"] is None
    assert [row["work"] for row in _logged("what_if.asked")] == [300, None]


def test_a_question_about_one_person_is_declined_and_not_kept(admin: TestClient, claude) -> None:
    claude.return_value = _reply(
        about_one_person=True, can_answer=False, outcome="", lever="", students=None
    )

    response = _ask(admin, "What would Jane Doe's retention be if she got tutoring?").json()

    assert response["outcome"] is None and response["lever"] is None
    assert response["not_answerable"] == ONE_PERSON_REASON
    [logged] = _logged("what_if.asked")
    assert logged["question"] == QUESTION_NOT_KEPT and logged["answered"] is False
    assert "Jane" not in json.dumps(logged)
    # The rule is in what the AI is told.
    assert ONE_PERSON_RULE in claude.call_args.kwargs["system"]


def test_a_passing_failure_says_try_again(admin: TestClient, claude) -> None:
    claude.side_effect = api_error(anthropic.InternalServerError, 529)

    response = _ask(admin)

    assert response.status_code == 502 and response.json()["error"]["code"] == "ai_failed"
    assert "Try again" in response.json()["error"]["message"]
    [failed] = _logged("what_if.ai_failed")
    assert (failed["error"], failed["model"]) == ("overloaded", "claude-haiku-5-5")


def test_a_rejected_key_names_a_reference_to_give_the_administrator(
    admin: TestClient, claude
) -> None:
    claude.side_effect = api_error(anthropic.AuthenticationError, 401)

    message = _ask(admin).json()["error"]["message"]

    [failed] = _logged("what_if.ai_failed")
    assert failed["error"] == "key_rejected"
    assert "Braid administrator" in message
    reference = message.rsplit("Reference: ", 1)[1]
    assert reference == failed["subject_id"]
    # The administrator pastes it into Usage & Activity, and finds that row.
    found = admin.get("/api/v1/command-center/activity", params={"reference": reference}).json()
    assert [entry["action"] for entry in found["entries"]] == ["what_if.ai_failed"]
