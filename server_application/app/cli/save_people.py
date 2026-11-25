"""Save people from this database for the seed to add back: mise run api:save-people you@college.edu

For the team's own test accounts. Each person's name, email, roles, status, AI features and
password hash (never the password) go into app/mock_data/saved_people.json, and the seed adds them
to a fresh database, so they sign in as before (mock_data/people.py: add_saved_people). Someone
saved already is saved again, as they are now. Deactivated people and the seed's own people aren't
saved.
"""

import argparse
import asyncio
import json
import sys
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.access import AiFeature
from app.db.session import SessionLocal
from app.mock_data.people import SAMPLE_PEOPLE, SAVED_PEOPLE_FILE, SUPER_ADMINS
from app.models.user import User, UserStatus
from app.services.people import normalize_email

ABOUT = (
    "The team's test accounts, saved with mise run api:save-people. The seed adds them to a fresh "
    "development database with their passwords (Argon2 hashes, never the passwords), and only to "
    "one on this computer. Mock data: not for staging or production."
)

SEEDED = {normalize_email(email) for _, email in SUPER_ADMINS} | {
    normalize_email(each.email) for each in SAMPLE_PEOPLE
}


def _read_saved(path: Path) -> list[dict]:
    return json.loads(path.read_text(encoding="utf-8"))["people"] if path.exists() else []


def _write_saved(path: Path, people: list[dict]) -> None:
    document = {"about": ABOUT, "people": people}
    path.write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")


async def save_people(
    session: AsyncSession, emails: list[str], path: Path
) -> tuple[list[str], bool]:
    """Save these people to `path`, keeping whoever is there already. Returns what it did, a line
    each, and whether every email was found."""
    wanted = list(dict.fromkeys(normalize_email(email) for email in emails))
    found = {
        normalize_email(person.email): person
        for person in await session.scalars(select(User).where(func.lower(User.email).in_(wanted)))
    }
    saved = await asyncio.to_thread(_read_saved, path)
    entries = {normalize_email(entry["email"]): entry for entry in saved}
    messages, all_found = [], True
    for email in wanted:
        person = found.get(email)
        if email in SEEDED:
            messages.append(f"{email} is one of the seed's own people, so it isn't saved.")
        elif person is None:
            messages.append(f"No one here has the email {email}.")
            all_found = False
        elif person.status == UserStatus.DEACTIVATED:
            messages.append(f"{person.name} is deactivated, so isn't saved.")
        else:
            entries[email] = {
                "name": person.name,
                "email": person.email,
                "roles": person.roles,
                "status": person.status,
                **{feature.value: person.has_ai_feature(feature) for feature in AiFeature},
                "password_hash": person.password_hash,
            }
            with_password = (
                "with their password" if person.password_hash else "with no password yet"
            )
            messages.append(f"Saved {person.name} <{person.email}>, {with_password}.")
    await asyncio.to_thread(_write_saved, path, list(entries.values()))
    return messages, all_found


async def _main(emails: list[str]) -> int:
    async with SessionLocal() as session:
        messages, all_found = await save_people(session, emails, SAVED_PEOPLE_FILE)
    for message in messages:
        print(message)
    print(
        "In app/mock_data/saved_people.json: commit it, and every local database gets them. "
        "Only to a private repository: it holds real emails and password hashes."
    )
    return 0 if all_found else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("emails", nargs="+", help="Their emails, as in Command Center")
    sys.exit(asyncio.run(_main(parser.parse_args().emails)))
