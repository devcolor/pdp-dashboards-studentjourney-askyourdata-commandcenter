"""Keep each upload's file, standing in for S3 until the app has a bucket (data/colleges/README.md).

A passed file replaces the college's last one in internal/<dataset>/; a failed one goes to rejected/
with its report. A file whose Student_GUIDs aren't anonymized may hold real student IDs: only its
report is kept, never the file.
"""

import json
from datetime import UTC, datetime
from pathlib import Path

from app.mock_data.pdp_files import REPOSITORY_ROOT
from app.schemas.college_uploads import UploadReport

# Where uploads land: data/colleges/ in the repository. Tests point this at a temporary folder.
COLLEGES_FOLDER = REPOSITORY_ROOT / "data" / "colleges"


def destination(college: str, dataset: str, passed: bool) -> Path:
    if passed:
        return COLLEGES_FOLDER / college / "internal" / dataset / f"{dataset}.csv"
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
    return COLLEGES_FOLDER / college / "rejected" / f"{stamp}_{dataset}.csv"


def keeps_contents(report: UploadReport) -> bool:
    """False when the IDs weren't anonymized: the file may hold real student IDs."""
    return not any(error.rule == "student_id_format" for error in report.errors)


def stored_path(target: Path, report: UploadReport) -> Path:
    """Where the upload ends up: the file itself, or only its report."""
    return target if keeps_contents(report) else target.with_suffix(".report.json")


def relative(path: Path) -> str:
    """A path from the repository root, as the log and the report show it."""
    return str(path.relative_to(COLLEGES_FOLDER.parent.parent))


def file_upload(target: Path, content: bytes, report: UploadReport) -> None:
    """Write the file (unless it may hold real IDs) and, for a failed one, its report beside it."""
    target.parent.mkdir(parents=True, exist_ok=True)
    if keeps_contents(report):
        target.write_bytes(content)
    if not report.passed:
        target.with_suffix(".report.json").write_text(
            json.dumps(report.model_dump(mode="json"), indent=2), encoding="utf-8"
        )
