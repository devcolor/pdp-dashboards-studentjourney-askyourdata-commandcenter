"""The colleges' own datasets: column types, each college's datasets, their tables and views."""

import csv
import io
import json
import re
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

import pytest
import yaml
from fastapi.testclient import TestClient
from sqlalchemy import Date, DateTime, Integer, Numeric, String, Text, UniqueConstraint

from app.api.v1.routes import uploads as uploads_route
from app.core.config import settings
from app.mock_data import analyst_views
from app.mock_data.college_samples import write_samples
from app.mock_data.tutoring_sample import upload_samples
from app.models import Base
from app.schemas.college_uploads import UploadColumn, UploadDataset
from app.services.uploads import filing
from app.services.uploads.checks import check_file
from app.services.uploads.datasets import (
    PACKAGED_SOURCES_FOLDER,
    REPOSITORY_SOURCES_FOLDER,
    SOURCES_FOLDER,
    college_of,
    datasets,
    find_dataset,
    read_datasets,
)
from app.services.uploads.ingest import _table_rows, table_column
from tests.database import fetch_mappings, with_session

UPLOADS = "/api/v1/uploads"


@pytest.fixture
def client(analyst_client: TestClient) -> TestClient:
    """Uploading takes an Analyst's sign-in, so every request here comes from one."""
    return analyst_client


GUID = "A" * 32


def _csv(header: list[str], rows: list[list[str]]) -> bytes:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(header)
    writer.writerows(rows)
    return buffer.getvalue().encode()


def _typed_dataset() -> UploadDataset:
    return UploadDataset(
        key="typed",
        description="Every kind of column.",
        columns=[
            UploadColumn(name="Student_GUID", description="", required=True),
            UploadColumn(
                name="Section_ID",
                description="",
                required=True,
                pattern=r"^\d{2}$",
                pattern_description="2 digits, like 02",
            ),
            UploadColumn(name="class_date", description="", required=True, type="date"),
            UploadColumn(name="visited_at", description="", required=False, type="datetime"),
            UploadColumn(
                name="score", description="", required=False, type="decimal", minimum=1, maximum=5
            ),
            UploadColumn(
                name="likert",
                description="",
                required=False,
                type="integer",
                allowed_values=["1", "2", "3", "4", "5"],
            ),
            UploadColumn(
                name="spaces",
                description="",
                required=False,
                allowed_values=["Library", "Student lounge"],
                separator=";",
            ),
        ],
    )


HEADER = ["Student_GUID", "Section_ID", "class_date", "visited_at", "score", "likert", "spaces"]


def test_dates_times_decimals_and_options_are_checked_in_plain_words() -> None:
    content = _csv(
        HEADER,
        [
            [GUID, "02", "2025-02-28", "2025-02-28T09:30", "4.25", "3", "Library;Student lounge"],
            [GUID, "2", "2025-02-30", "2025-02-28 9:30", "5.10", "6", "Library;Gym"],  # row 3
            [GUID, "02", "28/02/2025", "2025-02-28T25:00", "high", "3", "Library;"],  # row 4
            [GUID, "02", "2025-03-01", "", "0.50", "", ""],  # row 5: under the minimum
        ],
    )

    result = check_file(content, _typed_dataset())

    errors = {(issue.rule, issue.column): issue for issue in result.errors}
    assert errors[("date", "class_date")].rows == [3, 4]
    assert "YYYY-MM-DD" in errors[("date", "class_date")].message
    assert errors[("datetime", "visited_at")].rows == [3, 4]
    assert "YYYY-MM-DDTHH:MM" in errors[("datetime", "visited_at")].message
    assert errors[("maximum", "score")].rows == [3]
    assert "over 5" in errors[("maximum", "score")].message
    assert errors[("minimum", "score")].rows == [5]
    assert errors[("decimal", "score")].rows == [4]
    assert errors[("allowed_values", "likert")].rows == [3]
    options = errors[("allowed_values", "spaces")]
    assert options.rows == [3, 4]
    assert "isn't one of: Library, Student lounge" in options.message
    assert "^" not in options.message and "(" not in options.message  # no regular expression
    # A pattern with words says the words, not the expression.
    assert "2 digits, like 02" in errors[("pattern", "Section_ID")].message
    assert all(issue.why and issue.fix for issue in result.errors)
    assert len(result.errors) == 8
    assert "Gym" not in json.dumps([issue.model_dump() for issue in result.errors])


def test_typed_values_load_as_dates_times_and_numbers_into_lower_case_columns() -> None:
    dataset = _typed_dataset()
    row = dict(
        zip(
            HEADER,
            [
                GUID.lower(),
                "02",
                "2025-02-28",
                "2025-02-28T09:30",
                "4.25",
                "3",
                "Library;Student lounge",
            ],
            strict=True,
        )
    )

    [loaded] = _table_rows(dataset, [row], upload_id=None, institution_id=3, audit={})

    assert loaded["student_id"] == GUID  # in capitals, as PDP writes it
    assert loaded["section_id"] == "02"
    assert loaded["class_date"] == date(2025, 2, 28)
    assert loaded["visited_at"] == datetime(2025, 2, 28, 9, 30)
    assert loaded["score"] == Decimal("4.25")
    assert loaded["likert"] == 3
    assert loaded["spaces"] == "Library;Student lounge"  # stored as given
    assert "Section_ID" not in loaded


def test_a_datasets_college_is_its_name_prefix() -> None:
    assert college_of("example_a_class_attendance") == "example_a"
    assert college_of("example_b_event_attendance") == "example_b"
    assert college_of("tutoring_participation") is None  # any college uploads it
    assert college_of("example_ax_attendance") is None


def test_an_upload_of_another_colleges_dataset_is_refused(client: TestClient, monkeypatch) -> None:
    attendance = UploadDataset(
        key="example_a_class_attendance", description="", columns=[], college="example_a"
    )
    monkeypatch.setattr(uploads_route, "find_dataset", lambda key: attendance)

    response = client.post(
        UPLOADS,
        data={"college": "example_b", "dataset": "example_a_class_attendance"},
        files={"file": ("attendance.csv", b"Student_GUID\n", "text/csv")},
    )

    assert response.status_code == 422
    assert "Example College A's dataset" in response.json()["error"]["message"]


SHARED_DATASETS = {"tutoring_participation"}  # any college uploads these
SQL_TYPES = {
    "text": (String, Text),
    "integer": (Integer,),
    "decimal": (Numeric,),
    "date": (Date,),
    "datetime": (DateTime,),
}


def test_every_source_yaml_has_its_table_and_a_known_college() -> None:
    spec_files = sorted(SOURCES_FOLDER.glob("*/source.yaml"))
    known = {dataset.key: dataset for dataset in datasets()}

    assert len(spec_files) == len(known) == 11  # every one parsed: none skipped
    for spec_file in spec_files:
        dataset = known[spec_file.parent.name]
        assert dataset.college or dataset.key in SHARED_DATASETS, dataset.key
        table = Base.metadata.tables[dataset.key]
        for column in dataset.columns:
            stored = table.c[table_column(column.name)]
            assert isinstance(stored.type, SQL_TYPES[column.type]), (dataset.key, column.name)
            assert stored.nullable == (not column.required), (dataset.key, column.name)
        unique = next(c for c in table.constraints if isinstance(c, UniqueConstraint))
        assert [c.name for c in unique.columns] == [
            "institution_id",
            *(table_column(name) for name in dataset.unique_key),
        ]
        assert {"uploaded_at", "uploaded_by", "upload_id", "institution_id"} <= set(table.c.keys())


def test_every_college_dataset_requires_a_student_id() -> None:
    for dataset in datasets():
        guid = next(column for column in dataset.columns if column.name == "Student_GUID")
        assert guid.required, dataset.key
        assert not Base.metadata.tables[dataset.key].c.student_id.nullable
        others = [column.name for column in dataset.columns if column.name != "Student_GUID"]
        result = check_file(_csv(others, []), dataset)
        missing = [issue.message for issue in result.errors if issue.rule == "missing_column"]
        assert missing == ["The column Student_GUID is missing"], dataset.key


def test_names_start_with_the_college_and_columns_are_lower_case() -> None:
    for dataset in datasets():
        if dataset.college:
            assert dataset.key.startswith(f"{dataset.college}_")
        table = Base.metadata.tables[dataset.key]
        assert all(column.name == column.name.lower() for column in table.c)
    attendance = Base.metadata.tables["example_a_class_attendance"]
    assert {"section_id", "instructor_id", "course_prefix"} <= set(attendance.c.keys())


def test_each_college_is_offered_its_own_datasets_and_tutoring(client: TestClient) -> None:
    options = client.get(f"{UPLOADS}/options").json()

    def offered(college: str) -> set[str]:
        return {d["key"] for d in options["datasets"] if d["college"] in (None, college)}

    assert offered("example_a") == {
        "tutoring_participation",
        "example_a_orientation_survey",
        "example_a_sense_of_belonging",
        "example_a_needs_assessment",
        "example_a_wellness_center_visit",
        "example_a_class_attendance",
    }
    assert offered("example_b") == {
        "tutoring_participation",
        "example_b_event_attendance",
        "example_b_belonging_survey",
        "example_b_mindset_survey",
        "example_b_grad_survey",
        "example_b_alumni_survey",
    }
    assert offered("mock") == {"tutoring_participation"}


def test_the_real_dataset_of_another_college_is_refused(client: TestClient) -> None:
    response = client.post(
        UPLOADS,
        data={"college": "example_a", "dataset": "example_b_event_attendance"},
        files={"file": ("events.csv", b"Student_GUID\n", "text/csv")},
    )

    assert response.status_code == 422
    assert "Example College B's dataset" in response.json()["error"]["message"]


SAMPLE_ROWS = {
    "example_a_orientation_survey": 211,
    "example_a_sense_of_belonging": 222,
    "example_a_needs_assessment": 286,
    "example_a_wellness_center_visit": 528,
    "example_a_class_attendance": 81_592,
    "example_b_event_attendance": 7_706,
    "example_b_belonging_survey": 710,
    "example_b_mindset_survey": 1_097,
    "example_b_grad_survey": 179,
    "example_b_alumni_survey": 71,
}


def _moment(value: datetime | str) -> datetime:
    """A stored time as a moment in UTC. SQLite keeps times as text, in more than one form."""
    moment = value if isinstance(value, datetime) else datetime.fromisoformat(value)
    return moment if moment.tzinfo else moment.replace(tzinfo=UTC)


@pytest.fixture(scope="module")
def samples(tmp_path_factory) -> dict[str, Path]:
    return write_samples(tmp_path_factory.mktemp("samples") / "colleges")


@pytest.fixture
def colleges_folder(tmp_path, monkeypatch):
    """Uploads land in a temporary folder, never in the repository's data/colleges/."""
    monkeypatch.setattr(filing, "COLLEGES_FOLDER", tmp_path / "data" / "colleges")


def test_the_samples_are_one_file_per_dataset_and_the_same_every_time(
    samples: dict[str, Path], tmp_path
) -> None:
    assert set(samples) == set(SAMPLE_ROWS) == {d.key for d in datasets() if d.college}
    for dataset, path in samples.items():
        assert path.parts[-3:] == (college_of(dataset), "samples", f"{dataset}.csv")
    again = write_samples(tmp_path / "colleges")
    assert all(again[key].read_bytes() == path.read_bytes() for key, path in samples.items())


@pytest.mark.usefixtures("normalized_tables", "colleges_folder")
def test_every_sample_loads_for_its_college_with_every_student_matched(
    client: TestClient, samples: dict[str, Path]
) -> None:
    for dataset, path in samples.items():
        college = college_of(dataset)
        report = client.post(
            UPLOADS,
            data={"college": college, "dataset": dataset},
            files={"file": (path.name, path.read_bytes(), "text/csv")},
        ).json()

        assert report["passed"] and report["loaded"], (dataset, report["errors"])
        assert report["loaded_rows"] == SAMPLE_ROWS[dataset]
        assert report["match"]["rate"] == 1.0, dataset
        assert report["warnings"] == [], dataset
        [stored] = fetch_mappings(
            f"SELECT count(*) AS n, count(DISTINCT institution_id) AS colleges FROM {dataset}"
        )
        assert stored == {"n": SAMPLE_ROWS[dataset], "colleges": 1}

    # Each row says when and by whom it was uploaded: the same as its upload's log entry.
    [audit] = fetch_mappings(
        "SELECT a.uploaded_at, a.uploaded_by, d.uploaded_at AS logged_at, "
        "d.uploaded_by AS logged_by FROM example_b_alumni_survey a "
        "JOIN data_uploads d ON d.id = a.upload_id LIMIT 1"
    )
    assert _moment(audit["uploaded_at"]) == _moment(audit["logged_at"])
    assert audit["uploaded_by"] == audit["logged_by"] == "Signed-in Analyst"
    [typed] = fetch_mappings(
        "SELECT min(culture_score) AS low, max(culture_score) AS high, "
        "min(submitted_date) AS first FROM example_b_belonging_survey"
    )
    assert Decimal(1) <= typed["low"] <= typed["high"] <= Decimal(5)
    assert date.fromisoformat(str(typed["first"])) >= date(2020, 1, 1)


@pytest.mark.usefixtures("normalized_tables", "colleges_folder")
def test_uploading_a_dataset_again_replaces_only_that_colleges_rows(
    client: TestClient, samples: dict[str, Path]
) -> None:
    lines = samples["example_b_grad_survey"].read_text().splitlines()

    def upload(rows: list[str]) -> dict:
        content = "\n".join([lines[0], *rows]).encode()
        return client.post(
            UPLOADS,
            data={"college": "example_b", "dataset": "example_b_grad_survey"},
            files={"file": ("grad.csv", content, "text/csv")},
        ).json()

    assert upload(lines[1:21])["loaded_rows"] == 20
    again = upload(lines[1:6])

    assert again["replaced_existing"] and again["loaded_rows"] == 5
    assert fetch_mappings("SELECT count(*) AS n FROM example_b_grad_survey") == [{"n": 5}]


@pytest.mark.usefixtures("normalized_tables", "colleges_folder")
def test_the_seed_leaves_the_college_datasets_empty() -> None:
    with_session(upload_samples)

    for dataset in SAMPLE_ROWS:
        assert fetch_mappings(f"SELECT count(*) AS n FROM {dataset}") == [{"n": 0}]


needs_postgresql = pytest.mark.skipif(
    settings.database_engine != "postgresql", reason="Analyst views need PostgreSQL."
)
NEVER_IN_A_VIEW = {"student_id", "instructor_id", "section_id"}


def test_every_dataset_has_an_analyst_view() -> None:
    assert {d.key for d in datasets()} == set(analyst_views.COLLEGE_DATA_VIEWS)


@needs_postgresql
@pytest.mark.usefixtures("normalized_tables", "colleges_folder")
def test_each_view_shows_its_columns_and_outcomes_but_no_ids_or_instructors(
    client: TestClient, samples: dict[str, Path]
) -> None:
    def run(sql: str) -> dict:
        return client.post("/api/v1/sql/query", json={"sql": sql}).json()

    for dataset, path in samples.items():
        college = college_of(dataset)
        client.post(
            UPLOADS,
            data={"college": college, "dataset": dataset},
            files={"file": (path.name, path.read_bytes(), "text/csv")},
        )
        definition = find_dataset(dataset)
        shown = {table_column(column.name) for column in definition.columns} - NEVER_IN_A_VIEW
        result = run(
            f"SELECT *, count(*) OVER () AS rows, "
            f"sum((NOT matched_to_pdp)::int) OVER () AS unmatched FROM {dataset} LIMIT 1"
        )

        # The analyst role reads it, as the SQL Playground does.
        assert "error" not in result, (dataset, result)
        columns = {column["name"] for column in result["columns"]} - {"rows", "unmatched"}
        assert columns == shown | {
            "student_key",
            "institution_id",
            "uploaded_at",
            "uploaded_by",
            "organization",
            "cohort",
            "matched_to_pdp",
        }, dataset
        assert not columns & NEVER_IN_A_VIEW
        row = dict(
            zip([column["name"] for column in result["columns"]], result["rows"][0], strict=True)
        )
        assert row["rows"] == SAMPLE_ROWS[dataset] and row["unmatched"] == 0
        assert row["organization"] == college.upper() and row["cohort"]

    # Tutoring's own view: the college's id as the others have it, and the student's age kept.
    tutoring = run(
        "SELECT institution_id, organization, student_age, uploaded_at, uploaded_by "
        "FROM tutoring_participation LIMIT 0"
    )
    assert "error" not in tutoring, tutoring
    denied = run("SELECT * FROM public.example_a_class_attendance")["error"]["message"]
    assert "permission denied" in denied


def test_a_repeated_row_is_explained_by_its_own_datasets_grain() -> None:
    for dataset in datasets():
        assert dataset.grain, dataset.key
        header = [column.name for column in dataset.columns]
        row = ["X"] * len(header)

        result = check_file(_csv(header, [row, row]), dataset)

        [repeat] = [issue for issue in result.errors if issue.rule == "duplicate_key"]
        assert dataset.grain in repeat.why, dataset.key
        assert ", ".join(dataset.unique_key) in repeat.why, dataset.key
        if dataset.key != "tutoring_participation":
            text = f"{repeat.why} {repeat.fix}"
            assert "program" not in text and "sessions" not in text, dataset.key


def test_a_value_too_long_for_its_table_column_fails_the_check() -> None:
    for dataset in datasets():
        table = Base.metadata.tables[dataset.key]
        for column in dataset.columns:
            length = getattr(table.c[table_column(column.name)].type, "length", None)
            if length is None:
                continue
            result = check_file(_csv([column.name], [["A" * (length + 1)]]), dataset)
            assert any(issue.column == column.name for issue in result.errors), (
                dataset.key,
                column.name,
            )


def test_each_college_dataset_records_its_decisions_assumptions_and_questions() -> None:
    for dataset in datasets():
        if not dataset.college:
            continue
        spec = yaml.safe_load((SOURCES_FOLDER / dataset.key / "source.yaml").read_text())
        assert {"decisions", "assumptions", "open_questions"} <= set(spec), dataset.key
        assert spec["decisions"], dataset.key


STUDENTS_IN_ATTENDANCE = 360


@needs_postgresql
@pytest.mark.usefixtures("normalized_tables", "colleges_folder")
def test_a_student_key_counts_and_joins_students_without_their_id(
    client: TestClient, samples: dict[str, Path]
) -> None:
    def upload(dataset: str) -> None:
        path = samples[dataset]
        report = client.post(
            UPLOADS,
            data={"college": "example_a", "dataset": dataset},
            files={"file": (path.name, path.read_bytes(), "text/csv")},
        ).json()
        assert report["loaded"], report["errors"]

    def run(sql: str) -> list[list]:
        result = client.post("/api/v1/sql/query", json={"sql": sql}).json()
        assert "error" not in result, result
        return result["rows"]

    upload("example_a_class_attendance")
    upload("example_a_needs_assessment")

    # Counted without an ID: students, not rows.
    [[students]] = run("SELECT count(DISTINCT student_key) FROM example_a_class_attendance")
    assert students == STUDENTS_IN_ATTENDANCE
    # The same student has the same key in another dataset, so the two join.
    [[joined]] = run(
        "SELECT count(DISTINCT a.student_key) FROM example_a_class_attendance a "
        "JOIN example_a_needs_assessment n ON n.student_key = a.student_key"
    )
    assert 0 < joined <= STUDENTS_IN_ATTENDANCE
    # Uploading again keeps every student's key.
    before = run("SELECT DISTINCT student_key FROM example_a_needs_assessment ORDER BY 1")
    upload("example_a_needs_assessment")
    assert run("SELECT DISTINCT student_key FROM example_a_needs_assessment ORDER BY 1") == before
    # The key isn't the ID, and the analyst can't read the table that pairs them.
    assert all(re.fullmatch(r"[0-9a-f]{16}", key) for [key] in before)
    denied = client.post("/api/v1/sql/query", json={"sql": "SELECT * FROM public.student_keys"})
    assert "permission denied" in denied.json()["error"]["message"]


@pytest.mark.usefixtures("normalized_tables", "colleges_folder")
def test_an_upload_records_the_name_its_uploader_gives(
    client: TestClient, samples: dict[str, Path]
) -> None:
    path = samples["example_b_alumni_survey"]

    def upload(**named: str) -> None:
        client.post(
            UPLOADS,
            data={"college": "example_b", "dataset": "example_b_alumni_survey", **named},
            files={"file": (path.name, path.read_bytes(), "text/csv")},
        )

    upload(uploaded_by="  Test Analyst  ")
    logged = fetch_mappings("SELECT uploaded_by FROM data_uploads")
    stored = fetch_mappings("SELECT DISTINCT uploaded_by FROM example_b_alumni_survey")
    assert logged == stored == [{"uploaded_by": "Test Analyst"}]

    upload()  # no name given: whoever is signed in
    assert fetch_mappings("SELECT DISTINCT uploaded_by FROM example_b_alumni_survey") == [
        {"uploaded_by": "Signed-in Analyst"}
    ]


def test_the_packaged_dataset_rules_match_the_originals() -> None:
    """The hosted API has only server_application/, so it reads packaged copies of each
    source.yaml. If this fails, run: mise run api:sync-dataset-rules"""
    originals = {
        spec.parent.name: spec.read_bytes()
        for spec in REPOSITORY_SOURCES_FOLDER.glob("*/source.yaml")
    }
    copies = {
        spec.parent.name: spec.read_bytes()
        for spec in PACKAGED_SOURCES_FOLDER.glob("*/source.yaml")
    }
    assert originals, "no source.yaml found in normalized-data-model/sources"
    assert copies == originals, "Out of date: run mise run api:sync-dataset-rules"


def test_without_the_repository_the_packaged_rules_give_the_same_datasets() -> None:
    packaged = read_datasets(PACKAGED_SOURCES_FOLDER)
    assert packaged == read_datasets(REPOSITORY_SOURCES_FOLDER) == datasets()
    assert len(packaged) >= 11
