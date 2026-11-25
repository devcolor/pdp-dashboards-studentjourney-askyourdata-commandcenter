"""Invite and reset links: one use, 48 hours, one open link per person, and the password rules,
all held by the server."""

from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient

from tests.database import execute, fetch_mappings, logged

PEOPLE = "/api/v1/command-center/people"
LINKS = "/api/v1/command-center/links"
ACCESS_LINKS = "/api/v1/access-links"
GOOD_PASSWORD = "correct horse 42"


def _invite(client: TestClient, email: str = "ada@college.edu", **fields) -> dict:
    response = client.post(
        PEOPLE, json={"name": "Ada Lovelace", "email": email, "roles": ["StudentSupport"], **fields}
    )
    assert response.status_code == 201, response.text
    return response.json()


def _person(client: TestClient, email: str) -> dict:
    people = client.get(PEOPLE, params={"q": email}).json()["people"]
    assert len(people) == 1
    return people[0]


def _set_password(client: TestClient, token: str, password: str = GOOD_PASSWORD):
    return client.post(f"{ACCESS_LINKS}/{token}", json={"password": password})


def test_an_invite_adds_a_pending_person_whose_link_sets_a_password_once(
    client: TestClient,
) -> None:
    invited = _invite(client, email=" Ada@College.edu ")
    token = invited["token"]

    preview = client.get(f"{ACCESS_LINKS}/{token}")
    pending = _person(client, "ada@college.edu")
    first_use = _set_password(client, token)
    second_use = _set_password(client, token)
    active = _person(client, "ada@college.edu")

    assert invited["link"]["kind"] == "invite" and invited["link"]["person_name"] == "Ada Lovelace"
    assert preview.status_code == 200
    assert preview.json() | {"expires_at": None} == {
        "kind": "invite",
        "name": "Ada Lovelace",
        "email": "ada@college.edu",
        "roles": ["StudentSupport"],
        "expires_at": None,
    }
    assert pending["status"] == "pending" and pending["password_set_at"] is None
    assert first_use.status_code == 204, first_use.text
    assert second_use.status_code == 404
    assert active["status"] == "active" and active["password_set_at"]
    assert client.get(LINKS).json() == []
    assert [row["action"] for row in logged()] == [
        "person.invited",
        "access_link.created",
        "access_link.used",
    ]
    used_by = fetch_mappings(
        "SELECT actor_label FROM activity_log WHERE action = 'access_link.used'"
    )
    assert used_by == [{"actor_label": "Ada Lovelace"}]


def test_only_hashes_are_stored_never_the_token_or_the_password(client: TestClient) -> None:
    token = _invite(client)["token"]
    listed = client.get(LINKS).json()
    _set_password(client, token)

    link = fetch_mappings("SELECT token_hash FROM access_links")[0]
    user = fetch_mappings("SELECT password_hash FROM users")[0]

    assert token not in link["token_hash"] and len(link["token_hash"]) == 64
    assert "token" not in listed[0] and "token_hash" not in listed[0]
    assert user["password_hash"].startswith("$argon2id$")
    assert GOOD_PASSWORD not in user["password_hash"]


def test_the_server_holds_the_password_rules(client: TestClient) -> None:
    token = _invite(client)["token"]

    too_short = _set_password(client, token, "short 1")
    no_number = _set_password(client, token, "no numbers in here")
    no_letter = _set_password(client, token, "1234567890123")
    empty = _set_password(client, token, "")

    assert too_short.status_code == 422
    assert "at least 12 characters" in too_short.json()["error"]["message"]
    assert no_number.status_code == 422 and "number" in no_number.json()["error"]["message"]
    assert no_letter.status_code == 422 and "letter" in no_letter.json()["error"]["message"]
    assert empty.status_code == 422
    assert _person(client, "ada@college.edu")["status"] == "pending"
    assert _set_password(client, token).status_code == 204  # the link still works after a refusal


def test_a_link_stops_working_after_48_hours(client: TestClient) -> None:
    invited = _invite(client)
    expires_at = datetime.fromisoformat(invited["link"]["expires_at"])
    lifetime = expires_at - datetime.now(UTC)

    past = (datetime.now(UTC) - timedelta(minutes=1)).isoformat()
    execute(f"UPDATE access_links SET expires_at = '{past}'")

    assert timedelta(hours=47, minutes=59) < lifetime <= timedelta(hours=48)
    assert client.get(f"{ACCESS_LINKS}/{invited['token']}").status_code == 404
    assert _set_password(client, invited["token"]).status_code == 404
    assert client.get(LINKS).json() == []


def test_a_new_link_replaces_the_open_one(client: TestClient) -> None:
    first = _invite(client)
    person_id = first["link"]["person_id"]

    second = client.post(f"{PEOPLE}/{person_id}/invite")
    open_links = client.get(LINKS).json()

    assert second.status_code == 201, second.text
    assert _set_password(client, first["token"]).status_code == 404
    assert [link["id"] for link in open_links] == [second.json()["link"]["id"]]
    assert _set_password(client, second.json()["token"]).status_code == 204

    reset = client.post(f"{PEOPLE}/{person_id}/reset")
    newer_reset = client.post(f"{PEOPLE}/{person_id}/reset")
    assert reset.status_code == 201 and newer_reset.status_code == 201
    assert _set_password(client, reset.json()["token"]).status_code == 404
    assert _set_password(client, newer_reset.json()["token"], "a new one 2026").status_code == 204


def test_invites_are_for_pending_people_and_resets_for_active_ones(client: TestClient) -> None:
    person_id = _invite(client)["link"]["person_id"]

    reset_while_pending = client.post(f"{PEOPLE}/{person_id}/reset")
    nobody = client.post(f"{PEOPLE}/019a0000-0000-7000-8000-000000000000/reset")

    assert reset_while_pending.status_code == 409
    assert "only active people" in reset_while_pending.json()["error"]["message"]
    assert nobody.status_code == 404


def test_a_reset_keeps_the_old_password_until_the_new_one_is_set(client: TestClient) -> None:
    invited = _invite(client)
    _set_password(client, invited["token"])
    before = fetch_mappings("SELECT password_hash FROM users")[0]["password_hash"]

    reset = client.post(f"{PEOPLE}/{invited['link']['person_id']}/reset").json()
    during = fetch_mappings("SELECT password_hash FROM users")[0]["password_hash"]
    _set_password(client, reset["token"], "another password 7")
    after = fetch_mappings("SELECT password_hash FROM users")[0]["password_hash"]

    assert reset["link"]["kind"] == "reset"
    assert during == before
    assert after != before
    assert _person(client, "ada@college.edu")["status"] == "active"


def test_a_cancelled_link_stops_working(client: TestClient) -> None:
    invited = _invite(client)
    link_id = invited["link"]["id"]

    cancelled = client.post(f"{LINKS}/{link_id}/cancel")
    again = client.post(f"{LINKS}/{link_id}/cancel")
    nothing = client.post(f"{LINKS}/019a0000-0000-7000-8000-000000000000/cancel")

    assert cancelled.status_code == 204 and again.status_code == 204
    assert nothing.status_code == 404
    assert _set_password(client, invited["token"]).status_code == 404
    assert [row["action"] for row in logged()].count("access_link.cancelled") == 1


def test_deactivating_cancels_the_open_link(client: TestClient) -> None:
    invited = _invite(client)
    person_id = invited["link"]["person_id"]

    client.post(f"{PEOPLE}/{person_id}/deactivate", json={"reason": "Invited by mistake"})

    assert _set_password(client, invited["token"]).status_code == 404
    assert client.get(LINKS).json() == []
    assert client.post(f"{PEOPLE}/{person_id}/invite").status_code == 409


def test_an_invite_is_refused_when_the_email_is_taken(client: TestClient) -> None:
    _invite(client)

    taken = client.post(
        PEOPLE, json={"name": "Someone Else", "email": "ADA@college.edu", "roles": ["Analyst"]}
    )
    no_roles = client.post(PEOPLE, json={"name": "X", "email": "x@college.edu", "roles": []})

    assert taken.status_code == 409
    assert no_roles.status_code == 422


def test_faculty_is_no_longer_a_role(client: TestClient) -> None:
    """Faculty became StudentSupport (2026-11-10); the old name is refused, not quietly mapped."""
    old_name = client.post(
        PEOPLE, json={"name": "Ada Lovelace", "email": "ada@college.edu", "roles": ["Faculty"]}
    )

    assert old_name.status_code == 422


def test_askme_with_ai_follows_the_roles_unless_chosen(client: TestClient) -> None:
    _invite(client, email="support@college.edu")
    _invite(client, email="given@college.edu", askme_with_ai=True)
    _invite(client, email="analyst@college.edu", roles=["Analyst"])
    _invite(client, email="taken@college.edu", roles=["Analyst"], askme_with_ai=False)
    _invite(client, email="admin@college.edu", roles=["SuperAdmin"], askme_with_ai=False)

    def given(email: str) -> bool:
        return _person(client, email)["askme_with_ai"]

    assert given("support@") is False
    assert given("given@") is True
    assert given("analyst@") is True
    assert given("taken@") is False
    assert given("admin@") is True  # SuperAdmins always keep it


def test_last_active_comes_from_the_activity_log(client: TestClient) -> None:
    invited = _invite(client)
    before_use = _person(client, "ada@college.edu")["last_active_at"]

    _set_password(client, invited["token"])
    after_use = _person(client, "ada@college.edu")["last_active_at"]

    assert before_use is None  # everything before was done by Anonymous
    assert after_use is not None
