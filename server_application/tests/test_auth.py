"""Sign-in: the session and its cookie, /me, signing out, whose request it is, when a session ends,
and the pause after too many failed sign-ins."""

import hashlib
import json
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, update

from app.cli.sign_in_link import NoLink, link_for
from app.core.access import Role
from app.core.config import settings
from app.models.activity import ActivityLog
from app.models.session import UserSession
from app.models.user import User, UserStatus
from app.services.passwords import hash_password
from app.services.people import new_person
from tests.database import fetch_mappings, with_session

SIGN_IN = "/api/v1/auth/sign-in"
SIGN_OUT = "/api/v1/auth/sign-out"
ME = "/api/v1/me"
PASSWORD = "correct horse 42"
REFUSED = "That email and password don't match."


@pytest.fixture
def client(anonymous_client: TestClient) -> TestClient:
    """Here every client goes the real way: nobody signed in until a test signs someone in.
    `super_admin_client` is for what only a SuperAdmin can do, beside them."""
    return anonymous_client


def _add(
    name: str = "Ada Lovelace",
    email: str = "ada@college.edu",
    roles: tuple[Role, ...] = (Role.ANALYST,),
    status: UserStatus = UserStatus.ACTIVE,
    password: str | None = PASSWORD,
) -> str:
    """Add a person straight to the database, with a password unless it's None. Returns their id."""

    async def work(session) -> str:
        person = new_person(name, email, list(roles), status)
        person.password_hash = hash_password(password) if password else None
        session.add(person)
        await session.flush()
        person_id = str(person.id)  # before the commit expires it
        await session.commit()
        return person_id

    return with_session(work)


def _change_everyone(**values) -> None:
    async def work(session) -> None:
        await session.execute(update(User).values(**values))
        await session.commit()

    with_session(work)


def _sign_in(client: TestClient, email: str = "ada@college.edu", password: str = PASSWORD):
    return client.post(SIGN_IN, json={"email": email, "password": password})


def _same_id(value: object, expected: str) -> bool:
    """A UUID as raw SQL returns it: an object on PostgreSQL, 32 hex digits on SQLite."""
    return uuid.UUID(str(value)) == uuid.UUID(expected)


def test_signing_in_sets_an_http_only_cookie_and_keeps_only_its_hash(client: TestClient) -> None:
    person = _add()

    response = _sign_in(client)

    assert response.status_code == 204, response.text
    cookie = response.headers["set-cookie"].lower()
    assert cookie.startswith(f"{settings.session_cookie_name}=")
    assert "httponly" in cookie and "samesite=lax" in cookie and "path=/" in cookie
    assert f"max-age={settings.SESSION_MAX_HOURS * 3600}" in cookie
    assert "secure" not in cookie  # development and the tests use plain http
    token = client.cookies[settings.session_cookie_name]
    rows = fetch_mappings("SELECT user_id, token_hash, ended_at FROM sessions")
    assert len(rows) == 1 and _same_id(rows[0]["user_id"], person)
    assert rows[0]["token_hash"] == hashlib.sha256(token.encode()).hexdigest()
    assert token not in str(rows)


def test_the_email_matches_however_it_is_written(client: TestClient) -> None:
    _add()

    assert _sign_in(client, email="  ADA@College.edu ").status_code == 204


def test_a_wrong_password_an_unknown_email_and_people_who_cant_sign_in_get_the_same_answer(
    client: TestClient,
) -> None:
    _add()
    _add("Grace Hopper", "grace@college.edu", status=UserStatus.PENDING, password=None)
    _add("Alan Turing", "alan@college.edu", status=UserStatus.DEACTIVATED)

    answers = [
        _sign_in(client, password="wrong horse 42"),
        _sign_in(client, email="nobody@college.edu"),
        _sign_in(client, email="grace@college.edu"),  # pending: no password yet
        _sign_in(client, email="alan@college.edu", password=PASSWORD),  # deactivated
    ]

    assert [answer.status_code for answer in answers] == [401, 401, 401, 401]
    assert {answer.json()["error"]["message"] for answer in answers} == {REFUSED}
    assert not any("set-cookie" in answer.headers for answer in answers)
    assert fetch_mappings("SELECT count(*) AS n FROM sessions") == [{"n": 0}]


def test_me_says_who_is_signed_in_and_what_their_roles_let_them_do(client: TestClient) -> None:
    assert client.get(ME).status_code == 401
    person = _add(roles=(Role.LEADERSHIP,))
    _sign_in(client)

    response = client.get(ME)

    assert response.status_code == 200, response.text
    assert response.json() == {
        "id": person,
        "name": "Ada Lovelace",
        "email": "ada@college.edu",
        "roles": ["Leadership"],
        "permissions": ["dashboards.leadership", "dashboards.student", "share.create"],
        "ai_features": [],  # Leadership doesn't come with Askme with AI
    }


def test_signing_out_ends_the_session_and_clears_the_cookie(client: TestClient) -> None:
    _add()
    _sign_in(client)
    token = client.cookies[settings.session_cookie_name]

    signed_out = client.post(SIGN_OUT)

    assert signed_out.status_code == 204
    assert "max-age=0" in signed_out.headers["set-cookie"].lower()
    session = fetch_mappings("SELECT end_reason, ended_at FROM sessions")[0]
    assert session["end_reason"] == "signed_out" and session["ended_at"] is not None
    # The old token doesn't work again, even sent by hand.
    old_cookie = {"Cookie": f"{settings.session_cookie_name}={token}"}
    assert client.get(ME, headers=old_cookie).status_code == 401
    assert client.post(SIGN_OUT).status_code == 204  # nothing to end, nothing goes wrong


def test_a_session_stops_working_once_it_expires(client: TestClient) -> None:
    _add()
    _sign_in(client)

    async def expire(session) -> None:
        past = datetime.now(UTC) - timedelta(minutes=1)
        await session.execute(update(UserSession).values(expires_at=past))
        await session.commit()

    with_session(expire)

    assert client.get(ME).status_code == 401


def test_a_deactivated_person_is_signed_out_at_their_next_request(client: TestClient) -> None:
    _add()
    _sign_in(client)

    _change_everyone(status=UserStatus.DEACTIVATED)

    assert client.get(ME).status_code == 401


def test_a_role_change_applies_at_the_next_request(client: TestClient) -> None:
    _add(roles=(Role.LEADERSHIP,))
    _sign_in(client)

    _change_everyone(roles=["Analyst"])

    assert "workspace.query" in client.get(ME).json()["permissions"]


def test_what_a_signed_in_person_changes_is_logged_under_their_name(client: TestClient) -> None:
    person = _add(roles=(Role.SUPER_ADMIN,))
    _sign_in(client)

    client.patch("/api/v1/command-center/ai-settings", json={"ai_enabled": False})

    row = fetch_mappings(
        "SELECT actor_id, actor_label FROM activity_log WHERE action = 'ai_settings.updated'"
    )[0]
    assert _same_id(row["actor_id"], person) and row["actor_label"] == "Ada Lovelace"


def test_signing_in_and_out_is_logged_without_the_password_ip_or_browser(
    client: TestClient,
) -> None:
    person = _add()

    _sign_in(client)
    client.post(SIGN_OUT)

    rows = fetch_mappings(
        "SELECT actor_id, actor_label, action, details FROM activity_log ORDER BY occurred_at, id"
    )
    assert [(row["action"], row["actor_label"]) for row in rows] == [
        ("auth.signed_in", "Ada Lovelace"),
        ("auth.signed_out", "Ada Lovelace"),
    ]
    assert all(_same_id(row["actor_id"], person) for row in rows)
    details = [
        json.loads(row["details"]) if isinstance(row["details"], str) else row["details"]
        for row in rows
    ]
    assert details == [{}, {}]
    # The IP address and browser are on the session row, and only there.
    session = fetch_mappings("SELECT ip, user_agent FROM sessions")[0]
    assert session["ip"] and session["user_agent"]
    assert session["user_agent"] not in str(rows) and PASSWORD not in str(rows)
    assert fetch_mappings("SELECT last_signed_in_at FROM users")[0]["last_signed_in_at"]


def test_the_command_line_link_is_an_invite_when_pending_and_a_reset_when_active() -> None:
    _add(password=None)  # active without a password, as the seed adds the first SuperAdmins
    _add("Grace Hopper", "grace@college.edu", status=UserStatus.PENDING, password=None)
    _add("Alan Turing", "alan@college.edu", status=UserStatus.DEACTIVATED)

    reset = with_session(lambda session: link_for(session, "ADA@college.edu"))
    invite = with_session(lambda session: link_for(session, "grace@college.edu"))

    assert reset.startswith(f"{settings.APP_BASE_URL}/welcome/")
    assert invite.startswith(f"{settings.APP_BASE_URL}/welcome/")
    kinds = fetch_mappings("SELECT kind FROM access_links ORDER BY created_at")
    assert [row["kind"] for row in kinds] == ["reset", "invite"]
    logged = fetch_mappings("SELECT DISTINCT actor_label FROM activity_log")
    assert logged == [{"actor_label": "Command line"}]
    for email in ("alan@college.edu", "nobody@college.edu"):
        with pytest.raises(NoLink):
            with_session(lambda session, email=email: link_for(session, email))


def test_a_first_super_admin_sets_a_password_with_the_link_then_signs_in(
    client: TestClient,
) -> None:
    _add(roles=(Role.SUPER_ADMIN,), password=None)
    url = with_session(lambda session: link_for(session, "ada@college.edu"))
    token = url.rsplit("/", 1)[1]

    assert _sign_in(client).status_code == 401  # no password yet
    assert (
        client.post(f"/api/v1/access-links/{token}", json={"password": PASSWORD}).status_code == 204
    )
    assert _sign_in(client).status_code == 204
    assert client.get(ME).json()["roles"] == ["SuperAdmin"]


# --- When a session ends, and the pause after too many failures (iteration 4) ---

PEOPLE = "/api/v1/command-center/people"
WRONG = "wrong horse 42"


def _move_back(model, column: str, minutes: int, **where) -> None:
    """Set a column of every matching row to `minutes` ago."""

    async def work(session) -> None:
        moment = datetime.now(UTC) - timedelta(minutes=minutes)
        query = update(model).values({column: moment})
        for name, value in where.items():
            query = query.where(getattr(model, name) == value)
        await session.execute(query)
        await session.commit()

    with_session(work)


def _last_seen() -> datetime:
    async def work(session) -> datetime:
        return (await session.scalars(select(UserSession.last_seen_at))).one()

    return with_session(work)


def _fail(client: TestClient, times: int, email: str = "ada@college.edu") -> list[int]:
    return [_sign_in(client, email=email, password=WRONG).status_code for _ in range(times)]


def test_a_session_ends_after_an_hour_without_a_request(client: TestClient) -> None:
    _add()
    _sign_in(client)

    _move_back(UserSession, "last_seen_at", minutes=61)

    assert client.get(ME).status_code == 401


def test_a_request_keeps_the_session_going_noted_at_most_once_a_minute(client: TestClient) -> None:
    _add()
    _sign_in(client)
    signed_in_at = _last_seen()

    client.get(ME)
    assert _last_seen() == signed_in_at  # less than a minute later: not written again

    _move_back(UserSession, "last_seen_at", minutes=59)
    assert client.get(ME).status_code == 200
    assert datetime.now(UTC) - _last_seen() < timedelta(minutes=1)


def test_deactivating_someone_ends_their_sessions(
    client: TestClient, super_admin_client: TestClient
) -> None:
    person = _add()
    _sign_in(client)

    deactivated = super_admin_client.post(f"{PEOPLE}/{person}/deactivate", json={"reason": "Left"})

    assert deactivated.status_code == 200, deactivated.text
    assert fetch_mappings("SELECT end_reason FROM sessions") == [{"end_reason": "deactivated"}]
    super_admin_client.post(f"{PEOPLE}/{person}/reactivate", json={"reason": "Back"})
    assert client.get(ME).status_code == 401  # reactivated, but the old session stays ended
    assert _sign_in(client).status_code == 204


def test_a_new_password_from_a_reset_link_ends_the_old_sessions(
    client: TestClient, super_admin_client: TestClient
) -> None:
    person = _add()
    _sign_in(client)
    token = super_admin_client.post(f"{PEOPLE}/{person}/reset").json()["token"]

    new_password = "new horse 43"
    assert (
        client.post(f"/api/v1/access-links/{token}", json={"password": new_password}).status_code
        == 204
    )

    assert fetch_mappings("SELECT end_reason FROM sessions") == [{"end_reason": "password_changed"}]
    assert client.get(ME).status_code == 401
    assert _sign_in(client).status_code == 401  # the old password
    assert _sign_in(client, password=new_password).status_code == 204


def test_ten_failures_pause_sign_in_for_that_email(client: TestClient) -> None:
    _add()

    assert _fail(client, settings.SIGN_IN_FAILURES_ALLOWED) == [401] * 10
    paused = _sign_in(client)  # even with the right password

    assert paused.status_code == 429
    assert "Try again in 15 minutes" in paused.json()["error"]["message"]
    assert _fail(client, 1) == [429]
    failures = "SELECT count(*) AS n FROM activity_log WHERE action = 'auth.sign_in_failed'"
    assert fetch_mappings(failures) == [{"n": 10}]  # attempts while paused aren't counted


def test_an_email_nobody_has_is_paused_the_same_way(client: TestClient) -> None:
    """Otherwise the pause would show which emails have an account."""
    assert _fail(client, 11, email="nobody@college.edu") == [401] * 10 + [429]


def test_the_pause_lifts_once_the_failures_are_out_of_the_window(client: TestClient) -> None:
    _add()
    _fail(client, 10)

    _move_back(ActivityLog, "occurred_at", minutes=16, action="auth.sign_in_failed")

    assert _sign_in(client).status_code == 204


def test_failures_before_a_successful_sign_in_dont_count(client: TestClient) -> None:
    _add()
    _fail(client, 9)
    assert _sign_in(client).status_code == 204

    assert _fail(client, 1) == [401]
    assert _sign_in(client).status_code == 204


def test_failures_are_logged_by_a_hash_of_the_email_never_the_email(client: TestClient) -> None:
    _add()

    _fail(client, 1)
    _fail(client, 1, email="Nobody@College.edu")

    rows = fetch_mappings(
        "SELECT actor_label, subject_type, subject_id, details FROM activity_log "
        "WHERE action = 'auth.sign_in_failed' ORDER BY occurred_at, id"
    )
    assert [row["subject_id"] for row in rows] == [
        hashlib.sha256(b"ada@college.edu").hexdigest(),
        hashlib.sha256(b"nobody@college.edu").hexdigest(),
    ]
    assert {(row["actor_label"], row["subject_type"]) for row in rows} == {("Anonymous", "sign_in")}
    details = [
        json.loads(row["details"]) if isinstance(row["details"], str) else row["details"]
        for row in rows
    ]
    assert details == [{"name": "Ada Lovelace"}, {}]
    assert "nobody" not in str(rows).lower()


def test_usage_and_activity_lists_sign_in_in_its_own_group(
    client: TestClient, super_admin_client: TestClient
) -> None:
    _add()
    _fail(client, 1)
    _sign_in(client)

    page = super_admin_client.get(
        "/api/v1/command-center/activity", params={"group": "sign_in"}
    ).json()

    assert [entry["action"] for entry in page["entries"]] == [
        "auth.signed_in",
        "auth.sign_in_failed",
    ]
    assert {"key": "sign_in", "label": "Sign-in"} in page["groups"]
