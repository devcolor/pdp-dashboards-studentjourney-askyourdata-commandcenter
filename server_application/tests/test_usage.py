"""Command Center › Usage & Activity: the log, newest first and filtered; the share links that still
open, with Revoke; and the questions no Student Insight answered."""

from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.models.activity import ActivityLog
from app.models.shared_page import SharedPage
from tests.database import logged, with_session

ACTIVITY = "/api/v1/command-center/activity"
SHARED_PAGES = "/api/v1/command-center/shared-pages"
QUESTIONS = "/api/v1/command-center/questions"
NOW = datetime.now(UTC)


def _log(*rows: tuple[str, datetime, dict]) -> None:
    """Add (action, when, details) rows, as Anonymous."""

    async def work(session) -> None:
        session.add_all(
            ActivityLog(
                occurred_at=when,
                actor_label="Anonymous",
                action=action,
                subject_type=action.split(".")[0],
                subject_id="019a0000-0000-7000-8000-000000000000",
                details=details,
            )
            for action, when, details in rows
        )
        await session.commit()

    with_session(work)


def _share(page: str, *, expires_in: timedelta, revoked: bool = False) -> str:
    async def work(session) -> str:
        shared = SharedPage(
            token=f"token-{page}",
            page=page,
            filters={"organization": "EXAMPLE_B"},
            tabs=[{"label": "Overview", "dashboard": {}}],
            expires_at=NOW + expires_in,
            created_by="Anonymous",
            revoked_at=NOW if revoked else None,
        )
        session.add(shared)
        await session.flush()
        shared_page_id = str(shared.id)  # before the commit expires it
        await session.commit()
        return shared_page_id

    return with_session(work)


def test_activity_is_newest_first_one_page_at_a_time(client: TestClient) -> None:
    _log(
        ("person.invited", NOW - timedelta(hours=3), {"name": "Ada Lovelace"}),
        ("ai_settings.updated", NOW - timedelta(hours=2), {}),
        ("shared_page.created", NOW - timedelta(hours=1), {"page": "Leadership"}),
        ("something.new", NOW, {}),
    )

    first = client.get(ACTIVITY, params={"page_size": 3}).json()
    second = client.get(ACTIVITY, params={"page_size": 3, "page": 2}).json()

    assert [entry["action"] for entry in first["entries"]] == [
        "something.new",
        "shared_page.created",
        "ai_settings.updated",
    ]
    assert [entry["group"] for entry in first["entries"]] == [None, "share_links", "ai_settings"]
    assert [entry["action"] for entry in second["entries"]] == ["person.invited"]
    assert second["entries"][0]["details"] == {"name": "Ada Lovelace"}
    assert first["total"] == second["total"] == 4
    assert [group["key"] for group in first["groups"]] == [
        "people",
        "links",
        "sign_in",
        "ai_settings",
        "insights",
        "share_links",
        "uploads",
        "questions",
    ]


def test_activity_filters_by_group_and_time(client: TestClient) -> None:
    _log(
        ("insight.published", NOW - timedelta(days=3), {"question": "Who persists?"}),
        ("insight_category.created", NOW - timedelta(days=1), {"name": "Retention"}),
        ("insightful.thing", NOW - timedelta(days=1), {}),  # not an insight: its subject differs
        ("upload.loaded", NOW - timedelta(days=1), {"file_name": "cohort.csv"}),
    )

    def actions(**params) -> list[str]:
        response = client.get(ACTIVITY, params=params)
        assert response.status_code == 200, response.text
        return [entry["action"] for entry in response.json()["entries"]]

    two_days_ago = (NOW - timedelta(days=2)).isoformat()
    assert actions(group="insights") == ["insight_category.created", "insight.published"]
    assert actions(group="insights", since=two_days_ago) == ["insight_category.created"]
    assert actions(group="insights", before=two_days_ago) == ["insight.published"]
    assert actions(group="uploads") == ["upload.loaded"]
    assert client.get(ACTIVITY, params={"group": "payroll"}).status_code == 422
    # A moment without its time zone could mean any of them.
    assert client.get(ACTIVITY, params={"since": "2026-11-09T00:00:00"}).status_code == 422


def test_active_share_links_show_their_opens_until_revoked(client: TestClient) -> None:
    active = _share("Leadership", expires_in=timedelta(days=5))
    _share("Student Support", expires_in=-timedelta(days=1))  # expired
    _share("Student Journey", expires_in=timedelta(days=5), revoked=True)
    opened_at = NOW - timedelta(minutes=5)

    async def opened_twice(session) -> None:
        for when in (NOW - timedelta(hours=1), opened_at):
            session.add(
                ActivityLog(
                    occurred_at=when,
                    actor_label="Anonymous",
                    action="shared_page.opened",
                    subject_type="shared_page",
                    subject_id=active,
                    details={},
                )
            )
        await session.commit()

    with_session(opened_twice)

    listed = client.get(SHARED_PAGES).json()

    assert [link["id"] for link in listed["links"]] == [active]
    link = listed["links"][0]
    assert (link["page"], link["college"], link["opens"]) == (
        "Leadership",
        "Example College B",
        2,
    )
    assert datetime.fromisoformat(link["last_opened_at"]) == opened_at
    assert "token" not in link

    assert client.post(f"/api/v1/shared-pages/{active}/revoke").status_code == 204
    assert client.get(SHARED_PAGES).json()["links"] == []
    assert [row["action"] for row in logged()][-1] == "shared_page.revoked"


def test_questions_are_grouped_and_most_asked_first(client: TestClient) -> None:
    _log(
        ("ask_ai.asked", NOW - timedelta(hours=5), {"question": "How many graduated?"}),
        ("ask.unanswered", NOW - timedelta(hours=4), {"question": "  how many GRADUATED? "}),
        ("ask_ai.asked", NOW - timedelta(hours=3), {"question": "Who transferred out?"}),
        ("ask.unanswered", NOW - timedelta(hours=2), {"question": "What's the weather?"}),
        ("insight.published", NOW, {"question": "Who persists?"}),  # answered: not listed
    )

    first = client.get(QUESTIONS, params={"page_size": 2}).json()
    second = client.get(QUESTIONS, params={"page_size": 2, "page": 2}).json()

    assert first["total"] == 3
    assert [
        (each["question"].lower(), each["times"], each["ai_off_times"])
        for each in first["questions"]
    ] == [("how many graduated?", 2, 1), ("what's the weather?", 1, 1)]
    assert [each["question"] for each in second["questions"]] == ["Who transferred out?"]


@pytest.mark.skipif(
    settings.database_engine != "postgresql", reason="Askme runs its SQL on PostgreSQL."
)
def test_a_question_asked_while_ai_is_off_still_reaches_insight_builder(
    client: TestClient,
) -> None:
    client.patch("/api/v1/command-center/ai-settings", json={"ai_enabled": False})

    answer = client.post(
        "/api/v1/askme/ask", json={"question": "What's the weather?", "college": "EXAMPLE_A"}
    )

    assert answer.status_code == 200 and answer.json()["answer"] is None
    assert [row["action"] for row in logged()] == ["ai_settings.updated", "ask.unanswered"]
    assert logged()[-1]["organization"] == "EXAMPLE_A"
    questions = client.get(QUESTIONS).json()["questions"]
    assert [(each["question"], each["ai_off_times"]) for each in questions] == [
        ("What's the weather?", 1)
    ]
