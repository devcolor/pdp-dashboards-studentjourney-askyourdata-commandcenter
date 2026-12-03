"""Whether a file's Student_GUIDs are the college's own PDP students, which its rows join by."""

from collections.abc import Iterable

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.tables import existing_tables
from app.mock_data.cohort_records import INSTITUTION_IDS
from app.schemas.college_uploads import UploadIssue, UploadMatch
from app.services.uploads.datasets import STUDENT_ID_COLUMN
from app.services.uploads.guidance import issue

# Below this share of IDs matching the college's students, the file is probably for another college
# or hashed with another key: it fails. Below the second, it passes with a warning.
MATCH_FAILS_BELOW = 0.5
MATCH_WARNS_BELOW = 0.95


async def match_students(
    session: AsyncSession, college: str, student_ids: Iterable[str]
) -> UploadMatch | None:
    """How many of the file's distinct IDs are this college's PDP students, or None without PDP."""
    ids = {student_id.upper() for student_id in student_ids if student_id}
    if not ids or "student" not in await existing_tables(session):
        return None
    known = set(
        await session.scalars(
            text("SELECT student_id FROM student WHERE institution_id = :institution_id"),
            {"institution_id": INSTITUTION_IDS[college.upper()]},
        )
    )
    matched = len(ids & known)
    return UploadMatch(student_ids=len(ids), matched=matched, rate=round(matched / len(ids), 4))


def match_issue(match: UploadMatch | None, college_name: str) -> tuple[bool, UploadIssue] | None:
    """(is_error, issue): an error when most IDs aren't the college's students, a warning when
    some aren't or they couldn't be checked; None when they all match."""
    if match is None:
        return False, issue("match_skipped", "IDs weren't matched to students")
    unmatched = match.student_ids - match.matched
    if match.rate < MATCH_FAILS_BELOW:
        message = (
            f"Only {match.rate:.0%} of IDs are {college_name} students: it may be another "
            "college's file, or IDs made with another key"
        )
        return True, issue("match", message, STUDENT_ID_COLUMN, count=unmatched)
    if match.rate < MATCH_WARNS_BELOW:
        message = f"{unmatched:,} IDs aren't {college_name} students"
        return False, issue("match", message, STUDENT_ID_COLUMN, count=unmatched)
    return None
