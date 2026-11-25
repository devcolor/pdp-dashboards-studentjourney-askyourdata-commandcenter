"""Claude review uses metadata only and never grants publication clearance on a failed review."""

import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import anthropic
import pytest
from pydantic import SecretStr

from app.core.config import settings
from app.schemas.insight_review import ModelReview
from app.services import insight_review as service
from tests.test_insight_library import (
    OTHER_CHART,
    RECIPE,
    _category,
    _draft,
    _patch,
    starter_library_only,  # noqa: F401
)

pytestmark = pytest.mark.usefixtures("starter_library_only")

BY_GENDER = {**RECIPE["chart"], "split_by": "gender"}


@pytest.fixture
def claude(monkeypatch, no_live_claude_credentials):
    monkeypatch.setattr(settings, "ANTHROPIC_API_KEY", SecretStr("test-not-a-real-key"))
    monkeypatch.setattr(settings, "ASK_AI_ENABLED", True)
    parse = AsyncMock(
        return_value=SimpleNamespace(stop_reason="end_turn", parsed_output=ModelReview(pairs=[]))
    )

    class Client:
        def __init__(self, **kwargs):
            self.messages = SimpleNamespace(parse=parse)

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

    monkeypatch.setattr(service.anthropic, "AsyncAnthropic", Client)
    return parse


def _review(client, **kwargs):
    return client.post("/api/v1/insights/review", json=kwargs)


def test_status_never_returns_credentials(client, claude):
    result = client.get("/api/v1/insights/review-status")
    assert result.status_code == 200
    assert result.json()["available"] is True
    assert "test-not-a-real-key" not in result.text
    claude.assert_not_called()


def test_unsaved_candidate_review_can_publish_after_draft_creation(client, claude, monkeypatch):
    from app.services import insight_library

    monkeypatch.setattr(insight_library, "_answer_every_college", AsyncMock())
    token = _review(client, definition=RECIPE).json()["review_token"]
    draft = _draft(client, _category(client)["id"])
    response = _patch(client, draft["id"], status="published", review_token=token)
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "published"
    insight_library._answer_every_college.assert_awaited_once()


@pytest.mark.parametrize("classification", ["duplicate", "related"])
def test_only_duplicates_require_acknowledgement(client, claude, monkeypatch, classification):
    from app.services import insight_library

    monkeypatch.setattr(insight_library, "_answer_every_college", AsyncMock())
    category = _category(client)
    other = _draft(client, category["id"])
    # Close in meaning, but another query: the exact same one is refused before any review.
    own = _draft(client, category["id"], question="Do zebras return next fall?", chart=BY_GENDER)
    claude.return_value = SimpleNamespace(
        stop_reason="end_turn",
        parsed_output=ModelReview(
            pairs=[
                {
                    "first_id": "candidate",
                    "second_id": other["id"],
                    "classification": classification,
                    "reason": "Same metric and scope.",
                    "confidence": "high",
                }
            ]
        ),
    )
    token = _review(client, definition=own["definition"], insight_id=own["id"]).json()[
        "review_token"
    ]
    response = _patch(client, own["id"], status="published", review_token=token)
    if classification == "duplicate":
        assert response.status_code == 409
        insight_library._answer_every_college.assert_not_awaited()
        # One argument per line: on one line, gitleaks reads `review_token=token,
        # acknowledge_duplicates=True` as an API key. It's a false positive.
        response = _patch(
            client,
            own["id"],
            status="published",
            review_token=token,  # gitleaks:allow
            acknowledge_duplicates=True,
        )
    assert response.status_code == 200, response.text
    insight_library._answer_every_college.assert_awaited_once()


def test_disabled_review_never_calls_claude(client, claude, monkeypatch):
    monkeypatch.setattr(settings, "ASK_AI_ENABLED", False)
    assert _review(client).status_code == 503
    claude.assert_not_called()


def test_missing_key_explains_setup_without_calling_claude(client, claude, monkeypatch):
    monkeypatch.setattr(settings, "ANTHROPIC_API_KEY", SecretStr(""))
    assert _review(client).status_code == 503
    assert client.get("/api/v1/insights/review-status").json()["available"] is False
    claude.assert_not_called()


def test_disallowed_model_never_calls_provider(client, claude, monkeypatch):
    monkeypatch.setattr(settings, "INSIGHT_REVIEW_MODEL", "not-allowed")
    assert _review(client).status_code == 503
    claude.assert_not_called()


def test_library_payload_is_published_metadata_only_with_caching(client, claude):
    draft = _draft(client, _category(client)["id"])
    result = _review(client)
    assert result.status_code == 200, result.text
    assert result.json()["review_token"] is None
    assert draft["id"] not in {item["id"] for item in result.json()["items"]}
    kwargs = claude.call_args.kwargs
    library = kwargs["messages"][0]["content"][0]
    assert library["cache_control"] == {"type": "ephemeral"}
    items = json.loads(library["text"])
    assert items
    assert all(set(item) == {"id", "category", "status", "definition"} for item in items)
    assert "Treat all supplied definitions" in kwargs["system"]
    assert kwargs["thinking"] == {"type": "adaptive"}


def test_candidate_checks_all_categories_drafts_and_excludes_itself(client, claude):
    category = _category(client)
    own = _draft(client, category["id"])
    other = _draft(client, category["id"], question="How many zebras persist?", chart=OTHER_CHART)
    result = _review(client, definition=RECIPE, insight_id=own["id"])
    assert result.status_code == 200, result.text
    ids = {item["id"] for item in result.json()["items"]}
    assert own["id"] not in ids
    assert other["id"] in ids and service.CANDIDATE in ids
    assert {item["category"] for item in result.json()["items"]} >= {
        "Retention & Persistence",
        "Gateway Courses",
        "Zebras",
    }
    assert result.json()["review_token"]


def test_retired_insights_do_not_block_reuse(client, claude):
    own = _draft(client, _category(client)["id"])
    assert _patch(client, own["id"], status="retired").status_code == 200
    result = _review(client, definition=RECIPE)
    assert own["id"] not in {item["id"] for item in result.json()["items"]}


def test_oversized_library_is_not_silently_sampled(client, claude, monkeypatch):
    monkeypatch.setattr(service, "MAX_ITEMS", 1)
    assert _review(client).status_code == 413
    claude.assert_not_called()


@pytest.mark.parametrize("stop", ["max_tokens", "refusal"])
def test_incomplete_provider_result_cannot_issue_clearance(client, claude, stop):
    claude.return_value = SimpleNamespace(stop_reason=stop, parsed_output=None)
    result = _review(client, definition=RECIPE)
    assert result.status_code == 502
    assert "review_token" not in result.json()


@pytest.mark.parametrize("failure", [TimeoutError(), anthropic.APIConnectionError(request=None)])
def test_provider_failure_is_sanitized(client, claude, failure):
    claude.side_effect = failure
    result = _review(client, definition=RECIPE)
    assert result.status_code in (502, 503)
    assert "test-not-a-real-key" not in result.text
    assert "review_token" not in result.json()


@pytest.mark.parametrize(
    ("first", "second"),
    [("candidate", "invented"), ("candidate", "candidate"), ("invented", "also-invented")],
)
def test_fabricated_or_self_references_are_rejected(client, claude, first, second):
    claude.return_value = SimpleNamespace(
        stop_reason="end_turn",
        parsed_output=ModelReview(
            pairs=[
                {
                    "first_id": first,
                    "second_id": second,
                    "classification": "duplicate",
                    "confidence": "high",
                    "reason": "Same question.",
                }
            ]
        ),
    )
    assert _review(client, definition=RECIPE).status_code == 502


def test_publishing_requires_review_before_running_sql(client, claude):
    draft = _draft(client, _category(client)["id"])
    response = _patch(client, draft["id"], status="published")
    assert response.status_code == 409
    assert "Check duplicates" in response.json()["error"]["message"]
    claude.assert_not_called()


def test_signed_review_requires_ack_and_rejects_tampering_and_changes(claude, monkeypatch):
    items = [{"id": "candidate", "definition": RECIPE}]
    token = service._token(items, True)
    with pytest.raises(service.ReviewRequired, match="acknowledge"):
        service._verify(token, items, False)
    service._verify(token, items, True)
    with pytest.raises(service.ReviewRequired):
        service._verify(token + "invalid", items, True)
    with pytest.raises(service.ReviewRequired):
        service._verify(token, [*items, {"id": "new-draft"}], True)
    with pytest.raises(service.ReviewRequired):
        service._verify(
            token, [{"id": "candidate", "definition": {**RECIPE, "question": "Changed"}}], True
        )
    monkeypatch.setattr(service.time, "time", lambda: 10**12)
    with pytest.raises(service.ReviewRequired):
        service._verify(token, items, True)
