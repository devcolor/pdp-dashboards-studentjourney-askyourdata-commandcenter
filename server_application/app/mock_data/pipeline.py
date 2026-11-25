"""Runs the normalized data model's pipeline against the app's own database.

normalized-data-model/ is the datathon's foundation, kept as it came: it maps, fixes and validates
the files, then replaces its tables in one transaction. It runs as its own process because it
imports from its own folder.
"""

import os
import subprocess
import sys
from pathlib import Path

from sqlalchemy.engine import make_url

from app.core.config import settings
from app.mock_data.pdp_files import REPOSITORY_ROOT

NORMALIZED_MODEL_FOLDER = REPOSITORY_ROOT / "normalized-data-model"
# The tables the pipeline owns. Migrations leave them alone: each load drops and rebuilds them.
NORMALIZED_TABLES = frozenset(
    {
        "institution",
        "data_provider",
        "student",
        "cohort_membership",
        "term",
        "course",
        "course_enrollment",
        "student_attribute",
        "institution_event",
        "load_run",
    }
)


class PipelineError(Exception):
    """The pipeline stopped before committing, so the database still holds the last load."""


def _backend_arguments() -> tuple[list[str], dict[str, str]]:
    """Which database to load: the command-line arguments, and any environment they need."""
    url = make_url(settings.async_database_url)
    if settings.database_engine == "sqlite":
        return ["--backend", "sqlite", "--sqlite_path", str(Path(url.database or "").resolve())], {}
    # The loader uses libpq, not asyncpg; retain provider sslmode/channel_binding.
    plain_url = (
        make_url(settings.DATABASE_URL)
        .set(drivername="postgresql")
        .render_as_string(hide_password=False)
    )
    return ["--backend", "postgres"], {"PDP_POSTGRES_URL": plain_url}


def run_pipeline(cohort_file: Path, course_file: Path) -> str:
    """Map, fix, validate and load the two files, and return what the pipeline printed."""
    arguments, environment = _backend_arguments()
    completed = subprocess.run(
        [
            sys.executable,
            "-m",
            "src.pipeline.run",
            "--cohort",
            str(cohort_file),
            "--course",
            str(course_file),
            *arguments,
        ],
        cwd=NORMALIZED_MODEL_FOLDER,
        env={**os.environ, **environment},
        capture_output=True,
        text=True,
    )
    if completed.returncode != 0:
        raise PipelineError(completed.stdout + completed.stderr)
    return completed.stdout
