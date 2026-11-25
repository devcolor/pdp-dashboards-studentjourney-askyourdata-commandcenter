"""Command Center › People: find, edit, deactivate and reactivate, and the server's rules."""

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import update

from app.cli.save_people import save_people
from app.core.access import Role
from app.core.config import Environment, settings
from app.mock_data import people as seed_people
from app.mock_data.people import (
    SAMPLE_PEOPLE,
    SUPER_ADMINS,
    add_sample_people,
    add_saved_people,
    add_super_admins,
    is_local_database,
    saved_people,
)
from app.models.user import User, UserStatus
from app.services.passwords import hash_password
from app.services.people import new_person
from tests.database import fetch_mappings, logged, with_session

PEOPLE = "/api/v1/command-center/people"
SIGN_IN = "/api/v1/auth/sign-in"


def _add(name: str, email: str, roles: list[Role], status=UserStatus.ACTIVE) -> str:
    """Add a person straight to the database, as invites will (Step 3). Returns their id."""

    async def work(session) -> str:
        person = new_person(name, email, roles, status)
        session.add(person)
        await session.flush()
        person_id = str(person.id)  # before the commit expires it
        await session.commit()
        return person_id

    return with_session(work)


def _super_admins(count: int) -> list[str]:
    return [_add(f"Admin {n}", f"admin{n}@college.edu", [Role.SUPER_ADMIN]) for n in range(count)]


def _list(client: TestClient, **params) -> dict:
    response = client.get(PEOPLE, params=params)
    assert response.status_code == 200, response.text
    return response.json()


def _deactivate(client: TestClient, person_id: str, reason: str = "Left the college"):
    return client.post(f"{PEOPLE}/{person_id}/deactivate", json={"reason": reason})


def _reactivate(client: TestClient, person_id: str, reason: str = "Came back"):
    return client.post(f"{PEOPLE}/{person_id}/reactivate", json={"reason": reason})


def test_people_are_searched_by_name_or_email_one_page_at_a_time(client: TestClient) -> None:
    _add("Ada Lovelace", "ada@college.edu", [Role.ANALYST])
    _add("Grace Hopper", "grace@navy.mil", [Role.STUDENT_SUPPORT])
    _add("Alan Turing", "alan@college.edu", [Role.LEADERSHIP], UserStatus.PENDING)

    everyone = _list(client)
    by_email = _list(client, q="COLLEGE.edu")
    by_name = _list(client, q="hop")
    pending = _list(client, status="pending")
    second_page = _list(client, page=2, page_size=2)

    assert [person["name"] for person in everyone["people"]] == [
        "Ada Lovelace",
        "Alan Turing",
        "Grace Hopper",
    ]
    assert [person["name"] for person in by_email["people"]] == ["Ada Lovelace", "Alan Turing"]
    assert [person["name"] for person in by_name["people"]] == ["Grace Hopper"]
    assert [person["name"] for person in pending["people"]] == ["Alan Turing"]
    assert second_page["total"] == 3 and len(second_page["people"]) == 1
    assert "password_hash" not in everyone["people"][0]
    assert everyone["min_super_admins"] == 2 and everyone["active_super_admins"] == 0


def test_analysts_and_super_admins_get_askme_with_ai(client: TestClient) -> None:
    _add("Ada Lovelace", "ada@college.edu", [Role.ANALYST])
    _add("Grace Hopper", "grace@college.edu", [Role.STUDENT_SUPPORT])

    people = {person["name"]: person for person in _list(client)["people"]}

    assert people["Ada Lovelace"]["askme_with_ai"] is True
    assert people["Grace Hopper"]["askme_with_ai"] is False


def test_a_person_is_edited_and_the_change_is_logged(client: TestClient) -> None:
    ada = _add("Ada Lovelace", "ada@college.edu", [Role.STUDENT_SUPPORT])

    edited = client.patch(
        f"{PEOPLE}/{ada}",
        json={
            "name": " Ada King ",
            "email": " Ada.King@College.edu ",
            "roles": ["SuperAdmin", "Analyst"],
        },
    )
    unchanged = client.patch(f"{PEOPLE}/{ada}", json={"name": "Ada King"})

    assert edited.status_code == 200, edited.text
    person = edited.json()
    assert person["name"] == "Ada King" and person["email"] == "ada.king@college.edu"
    assert person["roles"] == ["Analyst", "SuperAdmin"]  # in the roles' own order
    assert person["askme_with_ai"] is True  # SuperAdmins always have it
    assert unchanged.status_code == 200
    assert [(row["action"], row["subject_id"]) for row in logged()] == [("person.updated", ada)]


def test_an_edit_is_refused_when_the_email_is_taken_or_the_status_is_sent(
    client: TestClient,
) -> None:
    ada = _add("Ada Lovelace", "ada@college.edu", [Role.ANALYST])
    _add("Grace Hopper", "grace@college.edu", [Role.STUDENT_SUPPORT])

    taken = client.patch(f"{PEOPLE}/{ada}", json={"email": "GRACE@college.edu"})
    with_status = client.patch(f"{PEOPLE}/{ada}", json={"status": "deactivated"})
    no_roles = client.patch(f"{PEOPLE}/{ada}", json={"roles": []})
    not_an_email = client.patch(f"{PEOPLE}/{ada}", json={"email": "ada"})
    nobody = client.patch(f"{PEOPLE}/019a0000-0000-7000-8000-000000000000", json={"name": "X"})

    assert taken.status_code == 409
    assert "grace@college.edu" in taken.json()["error"]["message"]
    assert with_status.status_code == 422
    assert no_roles.status_code == 422
    assert not_an_email.status_code == 422
    assert nobody.status_code == 404
    assert logged() == []


def test_deactivating_keeps_who_and_why_and_reactivating_gives_access_back(
    client: TestClient,
) -> None:
    ada = _add("Ada Lovelace", "ada@college.edu", [Role.ANALYST])

    deactivated = _deactivate(client, ada, " Left the college in October ")
    again = _deactivate(client, ada)
    reactivated = _reactivate(client, ada, "Rehired for spring")
    not_deactivated = _reactivate(client, ada)

    assert deactivated.status_code == 200, deactivated.text
    person = deactivated.json()
    assert person["status"] == "deactivated" and person["deactivated_at"]
    assert person["deactivation"] == {
        "deactivated_by_id": None,
        "deactivated_by_label": "Test SuperAdmin",
        "reason": "Left the college in October",
    }
    assert again.status_code == 409
    back = reactivated.json()
    assert back["status"] == "active" and back["roles"] == ["Analyst"]
    assert back["deactivated_at"] is None and back["deactivation"] is None
    assert not_deactivated.status_code == 409
    assert [row["action"] for row in logged()] == ["person.deactivated", "person.reactivated"]
    reasons = fetch_mappings("SELECT details FROM activity_log ORDER BY occurred_at, id")
    assert [_details(row)["reason"] for row in reasons] == [
        "Left the college in October",
        "Rehired for spring",
    ]


def test_deactivating_and_reactivating_need_a_reason(client: TestClient) -> None:
    ada = _add("Ada Lovelace", "ada@college.edu", [Role.ANALYST])

    assert _deactivate(client, ada, "   ").status_code == 422
    assert client.post(f"{PEOPLE}/{ada}/deactivate", json={}).status_code == 422
    _deactivate(client, ada)
    assert _reactivate(client, ada, "").status_code == 422


def test_a_college_always_keeps_two_active_super_admins(client: TestClient) -> None:
    first, second, third = _super_admins(3)

    third_goes = _deactivate(client, third)
    second_goes = _deactivate(client, second)
    second_demoted = client.patch(f"{PEOPLE}/{second}", json={"roles": ["Analyst"]})
    first_stays_admin = client.patch(f"{PEOPLE}/{first}", json={"roles": ["SuperAdmin", "Analyst"]})

    assert third_goes.status_code == 200
    assert second_goes.status_code == 409
    assert "at least 2 active SuperAdmins" in second_goes.json()["error"]["message"]
    assert second_demoted.status_code == 409
    assert first_stays_admin.status_code == 200
    assert _list(client)["active_super_admins"] == 2


def test_inactive_super_admins_dont_count_toward_the_minimum(client: TestClient) -> None:
    first, _ = _super_admins(2)
    _add("Pending Admin", "pending@college.edu", [Role.SUPER_ADMIN], UserStatus.PENDING)

    assert _deactivate(client, first).status_code == 409


def test_the_seed_adds_the_first_super_admins_once(client: TestClient) -> None:
    first = with_session(add_super_admins)
    second = with_session(add_super_admins)
    people = _list(client)["people"]

    assert len(people) == len(SUPER_ADMINS)
    assert all(person["roles"] == ["SuperAdmin"] for person in people)
    assert all(person["status"] == "active" for person in people)
    assert all(line.startswith("Added") for line in first)
    assert all(line.endswith("already a person here.") for line in second)
    assert {row["actor_label"] for row in logged()} == {"Seed"}


def test_the_seed_adds_12_varied_sample_people_once(client: TestClient) -> None:
    first = with_session(add_sample_people)
    second = with_session(add_sample_people)
    people = {person["email"]: person for person in _list(client, page_size=100)["people"]}

    assert len(SAMPLE_PEOPLE) == len(people) == 12
    assert {role for each in SAMPLE_PEOPLE for role in each.roles} == set(Role)
    assert {each.status for each in SAMPLE_PEOPLE} == set(UserStatus)
    assert {email: (person["roles"], person["status"]) for email, person in people.items()} == {
        each.email: ([str(role) for role in Role if role in each.roles], str(each.status))
        for each in SAMPLE_PEOPLE
    }
    assert all(line.startswith("Added") for line in first)
    assert all(line.endswith("already a person here.") for line in second)
    assert {row["actor_label"] for row in logged()} == {"Seed"}


def test_the_sample_people_differ_in_ai_features_and_in_why_they_were_deactivated(
    client: TestClient,
) -> None:
    with_session(add_sample_people)
    people = {person["name"]: person for person in _list(client, page_size=100)["people"]}

    given = {name: person["askme_with_ai"] for name, person in people.items()}
    assert given["Beautiful Soul"] is False  # StudentSupport, by default
    assert given["Brave Soul"] is True  # StudentSupport, given it
    assert given["Patient Soul"] is True  # Analyst
    assert given["Honest Soul"] is False  # Analyst, taken
    assert given["Compassionate Soul"] is True  # SuperAdmins always have it
    assert people["Radiant Soul"]["roles"] == ["Leadership", "Analyst"]
    assert people["Gentle Soul"]["deactivation"]["reason"] == "Left the college"
    assert people["Gentle Soul"]["deactivated_at"] is not None
    assert people["Beautiful Soul"]["deactivation"] is None


def _details(row: dict) -> dict:
    """activity_log.details: a dict on PostgreSQL, JSON text on SQLite."""
    details = row["details"]
    return json.loads(details) if isinstance(details, str) else details


# The team's saved people: their test accounts, added back to a fresh local database.

THEIR_PASSWORD = "their own choice 1"


def _saved_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, people: list[dict]) -> Path:
    path = tmp_path / "saved_people.json"
    path.write_text(json.dumps({"about": "test", "people": people}), encoding="utf-8")
    monkeypatch.setattr(seed_people, "SAVED_PEOPLE_FILE", path)
    return path


def _saved(name: str, email: str, roles: list[str], status: str = "active", password: bool = True):
    return {
        "name": name,
        "email": email,
        "roles": roles,
        "status": status,
        "askme_with_ai": None,
        "password_hash": hash_password(THEIR_PASSWORD) if password else None,
    }


def _set_password(email: str, password: str) -> None:
    async def work(session) -> None:
        await session.execute(
            update(User).where(User.email == email).values(password_hash=hash_password(password))
        )
        await session.commit()

    with_session(work)


@pytest.mark.skipif(
    settings.database_engine != "postgresql",
    reason="Saved people go only to a PostgreSQL server on this computer.",
)
def test_saved_people_come_back_once_and_sign_in_with_their_passwords(
    client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _saved_file(
        tmp_path,
        monkeypatch,
        [
            _saved("Tess Admin", "tess@college.edu", ["SuperAdmin"]),
            _saved("Pat Pending", "pat@college.edu", ["StudentSupport"], "pending", password=False),
        ],
    )
    first = with_session(add_saved_people)
    second = with_session(add_saved_people)
    people = {person["email"]: person for person in _list(client)["people"]}
    added_by = {row["actor_label"] for row in logged()}

    assert first == [
        "Added Tess Admin with the SuperAdmin role.",
        "Added Pat Pending with the StudentSupport role.",
    ]
    assert all(line.endswith("already a person here.") for line in second)
    assert added_by == {"Seed"}
    sign_in = {"email": "tess@college.edu", "password": THEIR_PASSWORD}
    assert client.post(SIGN_IN, json=sign_in).status_code == 204
    assert people["pat@college.edu"]["status"] == "pending"


def test_saved_people_are_added_only_in_development(
    client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _saved_file(tmp_path, monkeypatch, [_saved("Tess Admin", "tess@college.edu", ["SuperAdmin"])])
    monkeypatch.setattr(settings, "APP_ENV", Environment.STAGING)

    assert with_session(add_saved_people) == [
        "The saved people are for development only, and this is staging: none were added."
    ]
    assert _list(client)["people"] == []


@pytest.mark.parametrize(
    ("url", "is_local"),
    [
        ("postgresql://kit:secret@localhost:5435/kit", True),
        ("postgresql+asyncpg://kit:secret@127.0.0.1:5432/kit", True),
        ("postgresql://kit:secret@[::1]:5432/kit", True),
        ("postgresql://admin:secret@app-dev.abc123.us-east-1.rds.amazonaws.com:5432/app", False),
        ("postgresql://kit:secret@db:5432/kit", False),
    ],
)
def test_saved_people_go_only_to_a_database_on_this_computer(url: str, is_local: bool) -> None:
    assert is_local_database(url) is is_local


def test_saving_people_keeps_them_as_they_are_now(client: TestClient, tmp_path: Path) -> None:
    path = tmp_path / "saved_people.json"
    _add("Tess Admin", "tess@college.edu", [Role.SUPER_ADMIN])
    _set_password("tess@college.edu", THEIR_PASSWORD)
    _add("Dee Gone", "dee@college.edu", [Role.ANALYST], UserStatus.DEACTIVATED)
    with_session(add_sample_people)

    emails = ["TESS@college.edu", "dee@college.edu", "patient.soul@soul.io", "nobody@college.edu"]
    messages, all_found = with_session(lambda session: save_people(session, emails, path))
    # Saving again replaces their entry rather than adding a second.
    with_session(lambda session: save_people(session, ["tess@college.edu"], path))

    assert messages == [
        "Saved Tess Admin <tess@college.edu>, with their password.",
        "Dee Gone is deactivated, so isn't saved.",
        "patient.soul@soul.io is one of the seed's own people, so it isn't saved.",
        "No one here has the email nobody@college.edu.",
    ]
    assert all_found is False
    [tess] = saved_people(path)
    assert (tess.name, tess.roles, tess.status) == ("Tess Admin", (Role.SUPER_ADMIN,), "active")
    assert tess.password_hash and tess.password_hash.startswith("$argon2")


def test_the_saved_people_file_is_sound() -> None:
    if not seed_people.SAVED_PEOPLE_FILE.exists():
        pytest.skip("No one is saved yet: mise run api:save-people makes the file.")
    people = saved_people()
    emails = [person.email for person in people]
    seeded = {email for _, email in SUPER_ADMINS} | {each.email for each in SAMPLE_PEOPLE}

    assert people, "app/mock_data/saved_people.json has nobody in it"
    assert len(set(emails)) == len(emails)
    assert not seeded & set(emails)
    assert all(person.status != UserStatus.DEACTIVATED for person in people)
    # Hashes only, never a password.
    assert all(
        person.password_hash is None or person.password_hash.startswith("$argon2id$")
        for person in people
    )
