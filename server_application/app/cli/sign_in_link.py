"""Print a link for someone to set their password: mise run api:sign-in-link you@college.edu

For the college's first SuperAdmins, whom the seed adds active but without a password, and for
anyone who can't be sent a link from Command Center. Someone pending gets an invite link, someone
active a reset link: the same one-time, 48-hour links Command Center makes
(services/access_links.py), replacing any open one, and logged as made from the command line.
"""

import argparse
import asyncio
import sys

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.service_errors import ServiceError
from app.db.session import SessionLocal
from app.models.access_link import AccessLinkKind
from app.models.user import User, UserStatus
from app.services import access_links
from app.services.activity import Actor
from app.services.people import normalize_email

COMMAND_LINE = Actor(id=None, label="Command line")


class NoLink(ServiceError):
    """Nobody to make a link for, or someone who can't have one."""


async def link_for(session: AsyncSession, email: str) -> str:
    """A new invite or reset link for the person with this email, as the app opens it."""
    person = await session.scalar(
        select(User).where(func.lower(User.email) == normalize_email(email))
    )
    if person is None:
        raise NoLink(f"Nobody here has the email {email}.")
    if person.status == UserStatus.DEACTIVATED:
        raise NoLink(f"{person.name} is deactivated: reactivate them in Command Center first.")
    kind = AccessLinkKind.INVITE if person.status == UserStatus.PENDING else AccessLinkKind.RESET
    created = await access_links.issue_link(session, person, kind, COMMAND_LINE)
    await session.commit()
    return f"{settings.APP_BASE_URL.rstrip('/')}/welcome/{created.token}"


async def _main(email: str) -> int:
    async with SessionLocal() as session:
        try:
            url = await link_for(session, email)
        except NoLink as refused:
            print(refused, file=sys.stderr)
            return 1
    print(f"Open this to set a password. It works once, for 48 hours:\n{url}")
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("email", help="Their email, as in Command Center")
    sys.exit(asyncio.run(_main(parser.parse_args().email)))
