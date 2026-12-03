"""Load the mock data: every college's PDP files into the normalized tables, the views on them,
and each college's sample tutoring file, uploaded as the college would (tutoring_sample.py). First,
the college's first SuperAdmins, 12 varied sample people and, in development, the team's saved
people with their passwords, whichever aren't there yet (people.py).

uv run python -m app.mock_data.seed            # replace everything
uv run python -m app.mock_data.seed --if-empty # only when nothing is loaded (mise run api:dev)
"""

import argparse
import asyncio

from sqlalchemy import Boolean, bindparam, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import SessionLocal
from app.db.tables import existing_tables
from app.mock_data.analyst_views import create_views, drop_views
from app.mock_data.ar_cohort_file import ORGANIZATION_PROFILES
from app.mock_data.cohort_records import (
    INSTITUTION_IDS,
    MOCK_COLLEGE_INSTITUTION_ID,
    MOCK_COLLEGE_NAME,
    VIEW_NAME,
    records_built,
)
from app.mock_data.pdp_files import write_pdp_files
from app.mock_data.people import add_sample_people, add_saved_people, add_super_admins
from app.mock_data.pipeline import run_pipeline
from app.mock_data.tutoring_sample import upload_samples


async def is_loaded(session: AsyncSession) -> bool:
    """Whether the normalized tables are loaded and the dashboards' view onto them exists."""
    if "load_run" not in await existing_tables(session):
        return False
    if not await records_built(await session.connection()):
        return False
    return (await session.scalar(text(f"SELECT count(*) FROM {VIEW_NAME}")) or 0) > 0


async def _assign_institutions(
    session: AsyncSession, student_organizations: dict[str, str]
) -> None:
    """Name the colleges and point each generated student at theirs.

    The pipeline knows one placeholder institution and loads everyone into it. It stays
    MockCollege's, because the files say nothing about Example Colleges A or B.
    """
    await session.execute(
        text("UPDATE institution SET name = :name WHERE institution_id = :institution_id"),
        {"name": MOCK_COLLEGE_NAME, "institution_id": MOCK_COLLEGE_INSTITUTION_ID},
    )
    await session.execute(
        text(
            "INSERT INTO institution (institution_id, name, is_placeholder) "
            "VALUES (:institution_id, :name, :is_placeholder)"
        ).bindparams(bindparam("is_placeholder", type_=Boolean())),
        [
            {
                "institution_id": INSTITUTION_IDS[profile.code],
                "name": profile.name,
                "is_placeholder": False,
            }
            for profile in ORGANIZATION_PROFILES
        ],
    )
    await session.execute(
        text("UPDATE student SET institution_id = :institution_id WHERE student_id = :student_id"),
        [
            {"student_id": student_id, "institution_id": INSTITUTION_IDS[organization]}
            for student_id, organization in student_organizations.items()
        ],
    )


async def load_normalized_tables(session: AsyncSession, include_mock_college: bool = True) -> str:
    """Replace the normalized tables from every college's files. Returns the pipeline's report."""
    cohort_file, course_file, student_organizations = write_pdp_files(
        include_mock_college=include_mock_college
    )
    await drop_views(session)
    await session.commit()
    report = await asyncio.to_thread(run_pipeline, cohort_file, course_file)
    await _assign_institutions(session, student_organizations)
    await create_views(session)
    await session.commit()
    return report


async def _seed(only_if_empty: bool) -> None:
    async with SessionLocal() as session:
        people = [*await add_super_admins(session), *await add_sample_people(session)]
        for message in [*people, *await add_saved_people(session)]:
            print(message)
        if only_if_empty and await is_loaded(session):
            print("Mock data already loaded.")
            return
        print(await load_normalized_tables(session))
        records = await session.scalar(text(f"SELECT count(*) FROM {VIEW_NAME}"))
        print(f"Made the {VIEW_NAME} view: {records} records.")
        for message in await upload_samples(session):
            print(message)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--if-empty", action="store_true", help="Skip when data is already loaded.")
    asyncio.run(_seed(only_if_empty=parser.parse_args().if_empty))
