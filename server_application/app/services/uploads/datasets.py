"""The colleges an upload can be for, and the datasets, each with its rules from its source.yaml."""

from functools import cache
from pathlib import Path

import yaml

from app.mock_data.ar_cohort_file import ORGANIZATION_PROFILES
from app.mock_data.cohort_records import MOCK_COLLEGE_CODE, MOCK_COLLEGE_NAME
from app.mock_data.pdp_files import REPOSITORY_ROOT
from app.schemas.college_uploads import UploadCollege, UploadColumn, UploadDataset

# The originals. The hosted API is bundled from server_application/ alone, so it doesn't have them
# and reads the copies in the API's own package (mise run api:sync-dataset-rules makes them; a test
# fails while they differ). Locally the originals are read, so a change shows at once.
REPOSITORY_SOURCES_FOLDER = REPOSITORY_ROOT / "normalized-data-model" / "sources"
PACKAGED_SOURCES_FOLDER = Path(__file__).resolve().parents[2] / "dataset_rules"
SOURCES_FOLDER = (
    REPOSITORY_SOURCES_FOLDER if REPOSITORY_SOURCES_FOLDER.is_dir() else PACKAGED_SOURCES_FOLDER
)
# The column every college file joins to PDP by: the anonymized student ID.
STUDENT_ID_COLUMN = "Student_GUID"


def colleges() -> list[UploadCollege]:
    """The simulated colleges, by folder: MockCollege, then each generated college."""
    return [UploadCollege(code=MOCK_COLLEGE_CODE.lower(), name=MOCK_COLLEGE_NAME)] + [
        UploadCollege(code=profile.code.lower(), name=profile.name)
        for profile in ORGANIZATION_PROFILES
    ]


def college_of(dataset_key: str) -> str | None:
    """The college a dataset belongs to, from the prefix of its name (example_a_class_attendance is
    example_a's), or None for one any college uploads (tutoring_participation). Its table holds only
    that college's rows, so no other college may upload it. A college's code can itself hold an
    underscore, so the prefix is the code followed by one."""
    codes = sorted((college.code for college in colleges()), key=len, reverse=True)
    return next((code for code in codes if dataset_key.startswith(f"{code}_")), None)


@cache
def datasets() -> list[UploadDataset]:
    """Every dataset with a source.yaml that lists its columns. Read once: they change by deploy."""
    return read_datasets(SOURCES_FOLDER)


def read_datasets(folder: Path) -> list[UploadDataset]:
    """The datasets whose source.yaml in `folder` lists its columns."""
    found = []
    for spec_file in sorted(folder.glob("*/source.yaml")):
        spec = yaml.safe_load(spec_file.read_text(encoding="utf-8"))
        if not spec.get("columns"):
            continue
        found.append(
            UploadDataset(
                key=spec["dataset"],
                college=college_of(spec["dataset"]),
                description=" ".join(str(spec.get("description", "")).split()),
                unique_key=spec.get("unique_key", []),
                grain=" ".join(str(spec["grain"]).split()) if spec.get("grain") else None,
                columns=[
                    UploadColumn(
                        name=column["name"],
                        description=column.get("description", ""),
                        required=bool(column.get("required", False)),
                        type=column.get("type", "text"),
                        pattern=column.get("pattern"),
                        pattern_description=column.get("pattern_description"),
                        allowed_values=[str(value) for value in column["allowed_values"]]
                        if "allowed_values" in column
                        else None,
                        separator=column.get("separator"),
                        minimum=column.get("minimum"),
                        maximum=column.get("maximum"),
                    )
                    for column in spec["columns"]
                ],
            )
        )
    return found


def find_college(code: str) -> UploadCollege | None:
    return next((college for college in colleges() if college.code == code), None)


def find_dataset(key: str) -> UploadDataset | None:
    return next((dataset for dataset in datasets() if dataset.key == key), None)
