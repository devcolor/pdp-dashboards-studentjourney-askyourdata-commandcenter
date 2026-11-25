"""Upload a college's own data: check it, load it into its table, keep it, and log it.

What Analyst Workspace › Data Uploads uses. Every endpoint is for someone signed in whose roles
allow uploading (an Analyst or a SuperAdmin): `401` for Anonymous, `403` for anyone else.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status

from app.api.dependencies import ActorDep, SessionDep, require
from app.core.access import Permission
from app.schemas.college_uploads import UploadLog, UploadOptions, UploadReport
from app.services.uploads import ingest
from app.services.uploads.datasets import colleges, datasets, find_college, find_dataset

# For those who upload data (Analysts and SuperAdmins).
router = APIRouter(
    prefix="/uploads",
    tags=["Analyst Workspace"],
    dependencies=[Depends(require(Permission.UPLOAD_DATA))],
)


@router.get("/options")
async def upload_options() -> UploadOptions:
    """The colleges and datasets an upload can be for, with the columns each dataset needs. A
    dataset with a college is only that college's; one without is any college's."""
    return UploadOptions(colleges=colleges(), datasets=datasets(), max_bytes=ingest.MAX_BYTES)


@router.get("")
async def list_uploads(
    session: SessionDep,
    limit: Annotated[int, Query(ge=1, le=ingest.LOG_MAX_ENTRIES)] = ingest.LOG_PAGE_SIZE,
    college: Annotated[
        str | None, Query(description="mock, example_b or example_a: only that college's uploads")
    ] = None,
) -> UploadLog:
    """The latest uploads, newest first, passed or not, and how many there are in all: one
    college's when `college` is given, otherwise every college's."""
    known_college = None
    if college is not None:
        known_college = find_college(college)
        if known_college is None:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT, f"Unknown college '{college}'"
            )
    return await ingest.upload_log(session, limit, known_college)


@router.post(
    "",
    responses={
        413: {"description": "The file is too large"},
        422: {"description": "Unknown college or dataset, or another college's dataset"},
    },
)
async def upload(
    session: SessionDep,
    actor: ActorDep,
    college: Annotated[str, Form(description="mock, example_b or example_a")],
    dataset: Annotated[str, Form(description="e.g. tutoring_participation")],
    file: Annotated[UploadFile, File(description="A CSV file, UTF-8")],
    uploaded_by: Annotated[
        str | None,
        Form(
            max_length=255,
            description="The uploader's name, for the upload log and its rows. Without one, "
            "the signed-in person's.",
        ),
    ] = None,
) -> UploadReport:
    """Check a CSV, and if it passes, replace the college's rows in the dataset's table and keep it.

    Every upload is logged. A failed one is kept in the college's rejected/ folder with its report.
    Each problem in the report says what's wrong, why, and how to fix it.
    """
    known_college, known_dataset = find_college(college), find_dataset(dataset)
    if known_college is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, f"Unknown college '{college}'")
    if known_dataset is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, f"Unknown dataset '{dataset}'")
    owner = find_college(known_dataset.college) if known_dataset.college else None
    if owner is not None and owner.code != known_college.code:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            f"{known_dataset.key} is {owner.name}'s dataset, so it can't be uploaded for "
            f"{known_college.name}. Choose {owner.name}, or another dataset.",
        )
    content = await file.read(ingest.MAX_BYTES + 1)
    if len(content) > ingest.MAX_BYTES:
        raise HTTPException(
            status.HTTP_413_CONTENT_TOO_LARGE,
            f"The file is over {ingest.MAX_BYTES // (1024 * 1024)} MB. Split it by term, then "
            "upload each part.",
        )
    # The browser's file name is reported back, never used as a path.
    return await ingest.ingest(
        session,
        known_college,
        known_dataset,
        file.filename or "upload.csv",
        content,
        actor,
        (uploaded_by or "").strip() or None,
    )
