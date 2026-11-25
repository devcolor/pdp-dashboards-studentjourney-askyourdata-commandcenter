"""Command Center › AI Settings: the college's AI switch and models, who has each AI feature, and
that nothing reaches the AI while it's off."""

import json

import pytest
from fastapi.testclient import TestClient

from app.core.access import AiFeature, Role
from app.core.ai import AI_MODEL_IDS
from app.core.config import settings
from app.models.user import UserStatus
from app.services import ai_settings
from app.services.people import new_person
from tests.database import fetch_mappings, logged, with_session

AI_SETTINGS = "/api/v1/command-center/ai-settings"
AI_STATUS = "/api/v1/ai-status"
PEOPLE = "/api/v1/command-center/people"


def _add(name: str, roles: list[Role], status=UserStatus.ACTIVE) -> str:
    async def work(session) -> str:
        person = new_person(name, f"{name.split()[0].lower()}@college.edu", roles, status)
        session.add(person)
        await session.flush()
        person_id = str(person.id)  # before the commit expires it
        await session.commit()
        return person_id

    return with_session(work)


def _change(client: TestClient, **changes) -> dict:
    response = client.patch(AI_SETTINGS, json=changes)
    assert response.status_code == 200, response.text
    return response.json()


def _set(client: TestClient, person_id: str, feature: str, on: bool):
    return client.post(f"{PEOPLE}/{person_id}/ai-features/{feature}", json={"on": on})


def _details() -> list[dict]:
    """Each logged row's details, oldest first. JSONB comes back as text through raw SQL."""
    rows = fetch_mappings("SELECT details FROM activity_log ORDER BY occurred_at, id")
    return [
        json.loads(row["details"]) if isinstance(row["details"], str) else row["details"]
        for row in rows
    ]


def test_ai_is_on_with_every_model_until_a_super_admin_changes_it(client: TestClient) -> None:
    current = client.get(AI_SETTINGS).json()
    status = client.get(AI_STATUS).json()

    assert current["ai_enabled"] is True and current["server_ai_enabled"] is True
    assert current["allowed_models"] == AI_MODEL_IDS
    assert [model["id"] for model in current["models"]] == AI_MODEL_IDS
    assert current["updated_at"] is None and current["updated_by_label"] is None
    assert status == {"ai_enabled": True, "allowed_models": AI_MODEL_IDS}
    assert fetch_mappings("SELECT id FROM college_settings") == []  # reading saves nothing


def test_each_switch_shows_its_uses_model_order_and_each_model_what_uses_it(
    client: TestClient, monkeypatch
) -> None:
    monkeypatch.setattr(settings, "WHAT_IF_MODELS", ["claude-haiku-5-5", "claude-sonnet-5-5"])
    current = client.get(AI_SETTINGS).json()

    uses = {each["feature"]: each["uses"] for each in current["ai_features"]}
    used_by = {each["id"]: each["used_by"] for each in current["models"]}
    # One switch, Askme with AI, opens both uses, each with its own models.
    assert list(uses) == ["askme_with_ai"]
    assert uses["askme_with_ai"] == [
        {"label": "Askme Analyst", "models": settings.ASK_ANALYST_MODELS},
        {"label": "Askme What-If", "models": ["claude-haiku-5-5", "claude-sonnet-5-5"]},
    ]
    assert "Askme What-If" in used_by["claude-haiku-5-5"]
    assert "Askme What-If (backup)" in used_by["claude-sonnet-5-5"]


def test_turning_ai_off_is_saved_logged_and_read_by_every_page(client: TestClient) -> None:
    turned_off = _change(client, ai_enabled=False)
    again = _change(client, ai_enabled=False)

    assert turned_off["ai_enabled"] is False and turned_off["updated_by_label"] == "Test SuperAdmin"
    assert client.get(AI_SETTINGS).json()["ai_enabled"] is False
    assert client.get(AI_STATUS).json()["ai_enabled"] is False
    assert again["updated_at"] == turned_off["updated_at"]  # nothing changed, nothing saved
    assert [row["action"] for row in logged()] == ["ai_settings.updated"]
    assert _details() == [{"ai_enabled": {"from": True, "to": False}}]
    assert len(fetch_mappings("SELECT id FROM college_settings")) == 1


def test_allowed_models_are_kept_in_order_and_only_known_ones(client: TestClient) -> None:
    refused = client.patch(AI_SETTINGS, json={"allowed_models": ["claude-haiku-5-5", "gpt-9"]})
    picked = _change(client, allowed_models=["claude-opus-5-5", "claude-sonnet-5-5"])
    none = _change(client, allowed_models=[])

    assert refused.status_code == 422 and "gpt-9" in refused.json()["error"]["message"]
    assert picked["allowed_models"] == ["claude-sonnet-5-5", "claude-opus-5-5"]
    assert none["allowed_models"] == []
    assert client.get(AI_STATUS).json()["allowed_models"] == []
    assert [row["action"] for row in logged()] == ["ai_settings.updated"] * 2


def test_the_server_switch_turns_ai_off_whatever_the_college_chose(
    client: TestClient, monkeypatch
) -> None:
    monkeypatch.setattr(settings, "ASK_AI_ENABLED", False)

    assert client.get(AI_SETTINGS).json()["ai_enabled"] is True  # the college's own choice
    assert client.get(AI_SETTINGS).json()["server_ai_enabled"] is False
    assert client.get(AI_STATUS).json()["ai_enabled"] is False


def test_nothing_reaches_the_ai_unless_the_server_and_the_college_have_it_on(
    client: TestClient, monkeypatch
) -> None:
    assert with_session(ai_settings.ai_is_on) is True

    _change(client, ai_enabled=False)
    assert with_session(ai_settings.ai_is_on) is False

    _change(client, ai_enabled=True)
    monkeypatch.setattr(settings, "ASK_AI_ENABLED", False)
    assert with_session(ai_settings.ai_is_on) is False


@pytest.mark.skipif(
    settings.database_engine != "postgresql", reason="Askme runs its SQL on PostgreSQL."
)
def test_ask_doesnt_use_the_ai_while_the_college_has_it_off(client: TestClient) -> None:
    _change(client, ai_enabled=False)

    response = client.post(
        "/api/v1/askme/ask",
        json={"question": "What's the weather tomorrow?", "college": "EXAMPLE_B"},
    )

    assert response.status_code == 200 and response.json()["answer"] is None
    # No ask_ai.asked: it's kept for Insight Builder as unanswered instead.
    assert [row["action"] for row in logged()] == ["ai_settings.updated", "ask.unanswered"]


def test_askme_with_ai_is_given_and_taken_per_person(client: TestClient) -> None:
    student_support = _add("Grace Hopper", [Role.STUDENT_SUPPORT])
    analyst = _add("Ada Lovelace", [Role.ANALYST])

    given = _set(client, student_support, "askme_with_ai", True)
    taken = _set(client, analyst, "askme_with_ai", False)
    unchanged = _set(client, analyst, "askme_with_ai", False)

    assert given.status_code == 200 and given.json()["askme_with_ai"] is True
    assert taken.status_code == 200 and taken.json()["askme_with_ai"] is False
    assert unchanged.status_code == 200
    assert [(row["action"], row["subject_id"]) for row in logged()] == [
        ("person.ai_feature_changed", student_support),
        ("person.ai_feature_changed", analyst),
    ]
    assert _details() == [
        {"name": "Grace Hopper", "feature": "askme_with_ai", "on": True},
        {"name": "Ada Lovelace", "feature": "askme_with_ai", "on": False},
    ]


def test_super_admins_always_keep_each_ai_feature(client: TestClient) -> None:
    admin = _add("Kisha Admin", [Role.SUPER_ADMIN])

    refused = [_set(client, admin, feature, False) for feature in AiFeature]
    missing = _set(client, "00000000-0000-7000-8000-000000000000", "askme_with_ai", True)
    # The switches Askme with AI replaced.
    unknown = [_set(client, admin, old, True) for old in ("askme_analyst_ai", "askme_predictive")]

    assert all(r.status_code == 409 and "always keep" in r.text for r in refused)
    assert missing.status_code == 404
    assert all(r.status_code == 422 for r in unknown)
    assert logged() == []


def test_ai_settings_count_askme_with_ai_by_role(client: TestClient) -> None:
    analyst = _add("Ada Lovelace", [Role.ANALYST])
    _add("Grace Hopper", [Role.STUDENT_SUPPORT])
    _add("Kisha Admin", [Role.ANALYST, Role.SUPER_ADMIN])
    _add("Alan Turing", [Role.ANALYST], UserStatus.DEACTIVATED)  # doesn't count
    _set(client, analyst, "askme_with_ai", False)

    summaries = {each["feature"]: each for each in client.get(AI_SETTINGS).json()["ai_features"]}

    def counts(feature: str) -> tuple:
        summary = summaries[feature]
        by_role = {each["role"]: (each["given"], each["total"]) for each in summary["by_role"]}
        return summary["given"], summary["total"], by_role

    assert list(summaries) == ["askme_with_ai"]
    assert counts("askme_with_ai") == (
        1,
        3,
        {"StudentSupport": (0, 1), "Leadership": (0, 0), "Analyst": (1, 2), "SuperAdmin": (1, 1)},
    )
