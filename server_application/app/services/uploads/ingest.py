"""Run an upload end to end, and list the upload log.

1. Check the file (checks) and its IDs against the college's students (matching).
2. If it passed, replace the college's rows in the dataset's table and refresh the dashboards'
   records, in one transaction with its entry in the upload log (data_uploads). Migrations make
   the tables before any upload.
3. Only once that's committed, keep the file (filing), so the folder never holds a file the table
   doesn't.
"""

import hashlib
import secrets
import uuid
from collections.abc import Iterable
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import delete, func, insert, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.tables import existing_tables
from app.mock_data.cohort_records import (
    INSTITUTION_IDS,
    ORGANIZATION_CODES,
    refresh_cohort_records,
)
from app.models import Base
from app.models.college_data import DataUpload, StudentKey
from app.schemas.college_uploads import (
    UploadCollege,
    UploadColumn,
    UploadDataset,
    UploadLog,
    UploadLogEntry,
    UploadReport,
)
from app.services.activity import Actor, record_activity
from app.services.uploads import filing
from app.services.uploads.checks import check_file
from app.services.uploads.datasets import STUDENT_ID_COLUMN
from app.services.uploads.guidance import GUIDANCE, issue
from app.services.uploads.matching import match_issue, match_students

MAX_BYTES = 10 * 1024 * 1024
UPLOAD_LOG_TABLE = DataUpload.__tablename__
# The upload log, newest first: the page asks for the latest `limit`, 5 at first, then more. A
# request returns at most LOG_MAX_ENTRIES.
LOG_PAGE_SIZE = 5
LOG_MAX_ENTRIES = 500


async def ingest(
    session: AsyncSession,
    college: UploadCollege,
    dataset: UploadDataset,
    file_name: str,
    content: bytes,
    actor: Actor,
    uploaded_by: str | None = None,
) -> UploadReport:
    """Check an upload, then load it, keep it and log it. Reports what happened.

    `actor` is who sent it, for the activity log: Anonymous until sign-in. `uploaded_by` is the
    name the uploader gave, for the upload log and its rows; without one, the actor's.
    """
    result = check_file(content, dataset)
    errors, warnings = list(result.errors), list(result.warnings)
    match = None
    if STUDENT_ID_COLUMN in result.columns and result.rows:
        ids = (row[STUDENT_ID_COLUMN] for row in result.rows)
        match = await match_students(session, college.code, ids)
        if found := match_issue(match, college.name):
            is_error, match_problem = found
            (errors if is_error else warnings).append(match_problem)

    report = UploadReport(
        college=college.code,
        dataset=dataset.key,
        file_name=file_name,
        row_count=len(result.rows),
        columns=result.columns,
        passed=not errors,
        loaded=False,
        errors=errors,
        warnings=warnings,
        match=match,
        stored_as=None,
        next_step="",
    )

    table = Base.metadata.tables.get(dataset.key)
    tables = await existing_tables(session)
    if UPLOAD_LOG_TABLE not in tables or table is None or table.name not in tables:
        missing = issue("table_missing", f"The table for {dataset.key} doesn't exist yet")
        report.errors.append(missing)
        report.passed = False
        # No log to write to: keep the file and its report, and say how to fix it.
        target = filing.destination(college.code, dataset.key, passed=False)
        filing.file_upload(target, content, report)
        return report.model_copy(
            update={"stored_as": filing.relative(filing.stored_path(target, report))}
        )

    target = filing.destination(college.code, dataset.key, report.passed)
    replaced_existing = report.passed and target.exists()
    stored_as = filing.relative(filing.stored_path(target, report))
    institution_id = INSTITUTION_IDS[college.code.upper()]
    upload = DataUpload(
        institution_id=institution_id,
        dataset=dataset.key,
        file_name=file_name,
        sha256=hashlib.sha256(content).hexdigest(),
        row_count=report.row_count,
        passed=report.passed,
        loaded=report.passed,
        report={},
        stored_as=stored_as,
        uploaded_by=uploaded_by or actor.label,
    )
    session.add(upload)
    await session.flush()  # gives the upload its id, for its rows to point at
    if report.passed:
        # Each row says when and by whom it was uploaded: the same values as its log entry.
        await session.refresh(upload, ["uploaded_at"])
        audit = {"uploaded_at": upload.uploaded_at, "uploaded_by": upload.uploaded_by}
        await session.execute(delete(table).where(table.c.institution_id == institution_id))
        if result.rows:
            await session.execute(
                insert(table), _table_rows(dataset, result.rows, upload.id, institution_id, audit)
            )
            if STUDENT_ID_COLUMN in result.columns:
                ids = (row[STUDENT_ID_COLUMN].upper() for row in result.rows)
                await add_student_keys(session, institution_id, ids)
        # Every dataset reaches the dashboards' records here, so a new one needs no refresh code.
        await refresh_cohort_records(session)
    report.upload_id = upload.id
    report.loaded = report.passed
    report.loaded_rows = report.row_count if report.passed else 0
    upload.report = report.model_dump(mode="json")
    record_activity(
        session,
        actor,
        "upload.loaded" if report.passed else "upload.rejected",
        "data_upload",
        upload.id,
        organization=college.code.upper(),
        details={"dataset": dataset.key, "file_name": file_name, "rows": report.row_count},
    )
    await session.commit()  # the log entries and the rows together, or none of them

    filing.file_upload(target, content, report)
    next_step = (
        f"Loaded {report.loaded_rows:,} rows, replacing {college.name}'s earlier ones. Query "
        f"them in Analyst Workspace › SQL Playground: SELECT * FROM {dataset.key}."
        if report.loaded
        else "Fix the errors and upload again."
    )
    return report.model_copy(
        update={
            "stored_as": stored_as,
            "replaced_existing": replaced_existing,
            "next_step": next_step,
        }
    )


async def add_student_keys(
    session: AsyncSession, institution_id: int, student_ids: Iterable[str]
) -> None:
    """A key for each of the college's students who has none yet. A student's key never changes,
    so the same student has the same key in every dataset and after every re-upload."""
    wanted = {student_id for student_id in student_ids if student_id}
    if not wanted:
        return
    known = set(
        (
            await session.execute(
                select(StudentKey.student_id).where(StudentKey.institution_id == institution_id)
            )
        ).scalars()
    )
    new = sorted(wanted - known)
    if new:
        await session.execute(
            insert(StudentKey),
            [
                {
                    "institution_id": institution_id,
                    "student_id": student_id,
                    "student_key": secrets.token_hex(8),
                }
                for student_id in new
            ],
        )


def table_column(file_column: str) -> str:
    """Where a file's column is stored: Student_GUID in student_id, every other column under its
    own name in lower case, so analysts never have to quote it (Section_ID is section_id)."""
    return "student_id" if file_column == STUDENT_ID_COLUMN else file_column.lower()


def _typed(column: UploadColumn, raw: str) -> Any:
    """A checked value as its column stores it: blanks as nulls, Student_GUID in capitals (as PDP
    writes it), numbers, dates and times as such, and everything else as given."""
    if not raw:
        return None
    if column.name == STUDENT_ID_COLUMN:
        return raw.upper()
    match column.type:
        case "integer":
            return int(raw)
        case "decimal":
            return Decimal(raw)
        case "date":
            return date.fromisoformat(raw)
        case "datetime":
            return datetime.fromisoformat(raw)
    return raw


def _table_rows(
    dataset: UploadDataset,
    rows: list[dict[str, str]],
    upload_id: uuid.UUID | None,
    institution_id: int,
    audit: dict[str, Any],
) -> list[dict[str, Any]]:
    """The file's rows as the dataset's table takes them, each with its upload, its college, and
    when and by whom it was uploaded (`audit`). Columns the dataset doesn't list are left out. One
    loader for every dataset, so a new one needs a source.yaml and a migration, not code."""
    return [
        {
            "upload_id": upload_id,
            "institution_id": institution_id,
            **audit,
            **{
                table_column(column.name): _typed(column, row.get(column.name, ""))
                for column in dataset.columns
            },
        }
        for row in rows
    ]


async def upload_log(
    session: AsyncSession, limit: int = LOG_PAGE_SIZE, college: UploadCollege | None = None
) -> UploadLog:
    """The latest `limit` uploads, newest first, and how many there are in all: one college's, if
    given, otherwise every college's. Says why, and how to fix it, when the log's table doesn't
    exist yet."""
    if UPLOAD_LOG_TABLE not in await existing_tables(session):
        fix = GUIDANCE["table_missing"][1]
        return UploadLog(
            items=[],
            ready=False,
            message=f"The upload log's table, {UPLOAD_LOG_TABLE}, doesn't exist yet. {fix}",
        )
    only_college = (
        [DataUpload.institution_id == INSTITUTION_IDS[college.code.upper()]] if college else []
    )
    uploads = await session.scalars(
        select(DataUpload)
        .where(*only_college)
        .order_by(DataUpload.uploaded_at.desc(), DataUpload.id.desc())
        .limit(limit)
    )
    total = await session.scalar(select(func.count()).select_from(DataUpload).where(*only_college))
    return UploadLog(
        ready=True,
        total=total or 0,
        items=[
            UploadLogEntry(
                id=upload.id,
                college=ORGANIZATION_CODES[upload.institution_id].lower(),
                dataset=upload.dataset,
                file_name=upload.file_name,
                row_count=upload.row_count,
                passed=upload.passed,
                loaded=upload.loaded,
                error_count=len(upload.report.get("errors", [])),
                warning_count=len(upload.report.get("warnings", [])),
                uploaded_by=upload.uploaded_by,
                uploaded_at=upload.uploaded_at,
            )
            for upload in uploads
        ],
    )
