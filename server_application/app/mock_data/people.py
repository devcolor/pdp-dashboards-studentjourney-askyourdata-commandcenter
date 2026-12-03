"""The college's people at the start: the first SuperAdmins, then sample people.

The first SuperAdmins are made-up people, so Command Center has the two active SuperAdmins it must
always keep (services/people.py: MIN_SUPER_ADMINS).

The sample people are 12 of them, varied on purpose so there's something to find, filter, edit,
deactivate and reactivate (and, in SQL Playground, something to see masked): every role, one person
with two roles, AI features given and not given, and people who are active, pending
(invited, yet to set a password) or deactivated.

Nobody has a password: sign-in gives them a way to set one. Adding them again changes nothing, so
the seed can run any number of times.

The saved people (saved_people.json, if a team makes one) are the team's own test accounts,
saved from a development database with `mise run api:save-people`: the seed adds them back to a
fresh one, with their passwords (Argon2 hashes), so they sign in as before. Only in development
and only to a database on this computer: cloud dev runs as development too, and mustn't get
SuperAdmins anyone could sign in as.
"""

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import NamedTuple

from sqlalchemy import func, select
from sqlalchemy.engine import URL, make_url
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.access import AiFeature, Role
from app.core.config import Environment, settings
from app.models.user import User, UserStatus
from app.services.activity import Actor, record_activity
from app.services.people import new_person, normalize_email

ACTIVE = UserStatus.ACTIVE
PENDING = UserStatus.PENDING
DEACTIVATED = UserStatus.DEACTIVATED

SEED = Actor(id=None, label="Seed")


class Person(NamedTuple):
    name: str
    email: str
    roles: tuple[Role, ...]
    status: UserStatus = ACTIVE
    # Askme with AI, None to leave it to the roles: Analysts and SuperAdmins have it.
    askme_with_ai: bool | None = None
    # Why they were deactivated; only for DEACTIVATED.
    reason: str | None = None
    # Their Argon2 hash, never the password: only the saved people have one.
    password_hash: str | None = None


SUPER_ADMINS = [
    ("Guardian Soul", "guardian.soul@soul.io"),
    ("Steward Soul", "steward.soul@soul.io"),
    ("Keeper Soul", "keeper.soul@soul.io"),
    ("Anchor Soul", "anchor.soul@soul.io"),
]

STUDENT_SUPPORT = (Role.STUDENT_SUPPORT,)
LEADERSHIP = (Role.LEADERSHIP,)
ANALYST = (Role.ANALYST,)
# Every AI feature, given beyond their roles or taken though their roles have them.
GIVEN_EVERY = {feature.value: True for feature in AiFeature}
TAKEN_EVERY = {feature.value: False for feature in AiFeature}

SAMPLE_PEOPLE = [
    Person("Beautiful Soul", "beautiful.soul@human.io", STUDENT_SUPPORT),
    Person("Brave Soul", "brave.soul@human.io", STUDENT_SUPPORT, **GIVEN_EVERY),
    Person("Curious Soul", "curious.soul@human.io", STUDENT_SUPPORT, PENDING),
    Person(
        "Gentle Soul",
        "gentle.soul@human.io",
        STUDENT_SUPPORT,
        DEACTIVATED,
        reason="Left the college",
    ),
    Person("Amazing Soul", "amazing@human.io", LEADERSHIP),
    Person("Wise Soul", "wise.soul@human.io", LEADERSHIP, **GIVEN_EVERY),
    Person("Steady Soul", "steady.soul@human.io", LEADERSHIP, PENDING),
    Person("Patient Soul", "patient.soul@soul.io", ANALYST),
    Person("Honest Soul", "honest.soul@soul.io", ANALYST, **TAKEN_EVERY),
    Person("Thoughtful Soul", "thoughtful.soul@soul.io", ANALYST, DEACTIVATED, reason="On leave"),
    Person("Radiant Soul", "radiant.soul@soul.io", (Role.LEADERSHIP, Role.ANALYST)),
    Person("Compassionate Soul", "compassion@soul.io", (Role.SUPER_ADMIN,)),
]


async def add_super_admins(session: AsyncSession) -> list[str]:
    """Add whichever of them isn't there yet. Returns what it did, a line each."""
    return await _add_people(
        session, [Person(name, email, (Role.SUPER_ADMIN,)) for name, email in SUPER_ADMINS]
    )


async def add_sample_people(session: AsyncSession) -> list[str]:
    """Add whichever sample people aren't there yet. Returns what it did, a line each."""
    return await _add_people(session, SAMPLE_PEOPLE)


SAVED_PEOPLE_FILE = Path(__file__).with_name("saved_people.json")
LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}


def saved_people(path: Path | None = None) -> list[Person]:
    """The people in saved_people.json (or `path`), in its order; none when there's no file."""
    path = path or SAVED_PEOPLE_FILE
    if not path.exists():
        return []
    return [
        Person(
            name=entry["name"],
            email=entry["email"],
            roles=tuple(Role(role) for role in entry["roles"]),
            status=UserStatus(entry["status"]),
            **{feature.value: entry.get(feature.value) for feature in AiFeature},
            password_hash=entry.get("password_hash"),
        )
        for entry in json.loads(path.read_text(encoding="utf-8"))["people"]
    ]


def is_local_database(url: str | URL) -> bool:
    """Whether the database is a server on this computer (localhost), not one in the cloud."""
    return make_url(url).host in LOCAL_HOSTS


async def add_saved_people(session: AsyncSession) -> list[str]:
    """Add whichever saved people aren't there yet, with their passwords: only in development, to
    a database on this computer. Returns what it did, a line each."""
    people = saved_people()
    if not people:
        return []
    if settings.APP_ENV is not Environment.DEVELOPMENT:
        return [
            f"The saved people are for development only, and this is {settings.APP_ENV}: "
            "none were added."
        ]
    url = (await session.connection()).engine.url
    if not is_local_database(url):
        return [
            "The saved people are for a database server on this computer (localhost), and this "
            "one isn't: none were added."
        ]
    return await _add_people(session, people)


def added_message(person: Person) -> str:
    roles = " and ".join(person.roles)
    return f"Added {person.name} with the {roles} {'roles' if len(person.roles) > 1 else 'role'}."


async def _add_people(session: AsyncSession, people: list[Person]) -> list[str]:
    existing = set(await session.scalars(select(func.lower(User.email))))
    messages = []
    for each in people:
        if normalize_email(each.email) in existing:
            messages.append(f"{each.name} is already a person here.")
            continue
        person = new_person(
            each.name,
            each.email,
            list(each.roles),
            each.status,
            {feature: getattr(each, feature.value) for feature in AiFeature},
        )
        if each.password_hash:
            person.password_hash = each.password_hash
            person.password_set_at = datetime.now(UTC)
        if each.status == DEACTIVATED:
            person.deactivated_at = datetime.now(UTC)
            person.deactivation = {
                "deactivated_by_id": None,
                "deactivated_by_label": SEED.label,
                "reason": each.reason,
            }
        session.add(person)
        await session.flush()  # gives them their id, for the log
        details = {"name": each.name}
        record_activity(session, SEED, "person.added", "user", person.id, details=details)
        if each.status == DEACTIVATED:
            record_activity(
                session,
                SEED,
                "person.deactivated",
                "user",
                person.id,
                details={**details, "reason": each.reason},
            )
        messages.append(added_message(each))
    await session.commit()
    return messages
