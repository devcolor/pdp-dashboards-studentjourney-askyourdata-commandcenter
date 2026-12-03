"""Uploading a college's own data: what can be uploaded, the check report, and the upload log."""

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class UploadCollege(BaseModel):
    code: str = Field(
        description="The college's folder under data/colleges/: mock, example_b, example_a."
    )
    name: str


class UploadColumn(BaseModel):
    name: str
    description: str
    required: bool
    type: Literal["text", "integer", "decimal", "date", "datetime"] = Field(
        default="text",
        description="date is YYYY-MM-DD, datetime YYYY-MM-DDTHH:MM (no time zone); integer and "
        "decimal are numbers, stored as such.",
    )
    pattern: str | None = None
    pattern_description: str | None = Field(
        default=None, description="The pattern in words, shown instead of the expression."
    )
    allowed_values: list[str] | None = None
    separator: str | None = Field(
        default=None,
        description="Set for a column that holds several options in a cell, such as ;. Each "
        "option must be one of allowed_values; the cell is stored as given.",
    )
    minimum: int | float | None = None
    maximum: int | float | None = None


class UploadDataset(BaseModel):
    key: str = Field(description="The dataset's folder and table, e.g. tutoring_participation.")
    description: str
    columns: list[UploadColumn]
    unique_key: list[str] = Field(default=[], description="Columns no two rows may share.")
    grain: str | None = Field(
        default=None, description="What one row is, in words: One row per student per assessment."
    )
    college: str | None = Field(
        default=None,
        description="The college whose dataset it is, from its name's prefix: example_a for "
        "example_a_class_attendance. None for one any college uploads, such as "
        "tutoring_participation.",
    )


class UploadOptions(BaseModel):
    colleges: list[UploadCollege]
    datasets: list[UploadDataset]
    max_bytes: int


class UploadIssue(BaseModel):
    """One kind of problem: what it is, why it matters, how to fix it, and the rows it's on.

    Row numbers only, never values, so a report can't show a student's ID.
    """

    rule: str = Field(description="missing_column, blank, pattern, duplicate_key, match, ...")
    column: str | None = None
    message: str = Field(description="What's wrong.")
    why: str = Field(description="Why it stops the file, or why it matters.")
    fix: str = Field(description="How to resolve it, and who can.")
    count: int = 1
    rows: list[int] = Field(
        default=[], description="The first row numbers, counting the header as row 1."
    )


class UploadMatch(BaseModel):
    """How many distinct Student_GUIDs in the file are the college's own PDP students."""

    student_ids: int
    matched: int
    rate: float


class UploadReport(BaseModel):
    upload_id: uuid.UUID | None = Field(default=None, description="Its entry in the upload log.")
    college: str
    dataset: str
    file_name: str
    row_count: int
    columns: list[str]
    passed: bool
    loaded: bool = Field(description="Whether its rows are now in the dataset's table.")
    loaded_rows: int = 0
    errors: list[UploadIssue]
    warnings: list[UploadIssue]
    match: UploadMatch | None
    stored_as: str | None = Field(description="Where the file was saved, from the repository root.")
    replaced_existing: bool = False
    next_step: str


class UploadLogEntry(BaseModel):
    id: uuid.UUID
    college: str
    dataset: str
    file_name: str
    row_count: int
    passed: bool
    loaded: bool
    error_count: int
    warning_count: int
    uploaded_by: str | None = Field(
        description='Who uploaded it: the name the uploader gave, else "Anonymous" until '
        'sign-in; "seed" for the samples; empty for uploads from before the activity log.'
    )
    uploaded_at: datetime


class UploadLog(BaseModel):
    items: list[UploadLogEntry]
    # Every upload in the log, so the page can say "5 of 23" and offer more.
    total: int = 0
    # False when the log's table doesn't exist yet; `message` then says why and how to fix it.
    ready: bool
    message: str | None = None
