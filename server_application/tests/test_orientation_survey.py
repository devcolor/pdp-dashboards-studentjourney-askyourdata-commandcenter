"""Example College A's orientation survey: one row per student, no demographics, fall intake
only."""

import csv
import io
import json

import pytest
from fastapi.testclient import TestClient

from app.mock_data.college_samples import _students, sample_rows
from app.services.uploads import filing
from app.services.uploads.checks import check_file
from app.services.uploads.datasets import find_dataset
from tests.database import fetch_mappings

UPLOADS = "/api/v1/uploads"


@pytest.fixture
def client(analyst_client: TestClient) -> TestClient:
    """Uploading takes an Analyst's sign-in, so every request here comes from one."""
    return analyst_client


DATASET = "example_a_orientation_survey"
GUID = "B" * 32
HEADER = [
    "Student_GUID",
    "academic_year",
    "academic_term",
    "submitted_date",
    "orientation_experience",
    "information_valuable",
    "other_thing_to_see",
    "resources_used",
    "met_faculty_advisor",
]
ROW = [GUID, "2024-25", "FALL", "2024-08-27", "8", "6", "", "Housing;Food", "Y"]


def _csv(header: list[str], rows: list[list[str]]) -> bytes:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(header)
    writer.writerows(rows)
    return buffer.getvalue().encode()


def test_a_second_response_for_one_student_is_refused_by_row_number_not_id() -> None:
    later = [GUID, "2025-26", "FALL", "2025-08-28", "9", "9", "", "Medical", "N"]

    result = check_file(_csv(HEADER, [ROW, later]), find_dataset(DATASET))

    [repeat] = [issue for issue in result.errors if issue.rule == "duplicate_key"]
    assert repeat.rows == [3]  # the repeat, by its row number in the file
    assert GUID not in json.dumps(repeat.model_dump())


def test_ratings_run_from_1_to_10_and_resources_come_from_the_needs_list() -> None:
    rows = [
        [GUID, "2024-25", "FALL", "", "0", "11", "", "Housing;Gym", "Maybe"],
        ["C" * 32, "2024-25", "FALL", "", "1", "10", "", "Technology needs", "N"],
        ["D" * 32, "2024-25", "FALL", "", "5", "5", "", "Food;Barriers", "Y"],
    ]

    result = check_file(_csv(HEADER, rows), find_dataset(DATASET))

    failed = {(issue.rule, issue.column): issue.rows for issue in result.errors}
    assert failed == {
        ("minimum", "orientation_experience"): [2],
        ("maximum", "information_valuable"): [2],
        ("allowed_values", "resources_used"): [2, 4],  # Barriers isn't a survey option
        ("allowed_values", "met_faculty_advisor"): [2],
    }


def test_the_table_holds_no_demographics() -> None:
    columns = {column.name.lower() for column in find_dataset(DATASET).columns}

    assert not columns & {"gender", "age", "race", "ethnicity", "gpa", "name", "email"}


@pytest.fixture
def colleges_folder(tmp_path, monkeypatch):
    """Uploads land in a temporary folder, never in the repository's data/colleges/."""
    monkeypatch.setattr(filing, "COLLEGES_FOLDER", tmp_path / "data" / "colleges")


@pytest.mark.usefixtures("normalized_tables", "colleges_folder")
def test_a_gender_column_in_the_file_is_warned_about_and_not_stored(client: TestClient) -> None:
    answer = sample_rows()[DATASET][0]  # a real Example College A student, so the ID matches PDP
    content = _csv([*HEADER, "gender"], [[*(answer[column] for column in HEADER), "Female"]])

    report = client.post(
        UPLOADS,
        data={"college": "example_a", "dataset": DATASET},
        files={"file": ("orientation.csv", content, "text/csv")},
    ).json()

    assert report["passed"] and report["loaded"], report["errors"]
    assert [(w["rule"], w["column"]) for w in report["warnings"]] == [("extra_column", "gender")]
    stored = fetch_mappings(f"SELECT * FROM {DATASET}")
    assert len(stored) == 1 and "gender" not in stored[0]
    assert stored[0]["resources_used"] == answer["resources_used"]


def test_the_sample_is_one_fall_response_per_answering_fall_entrant() -> None:
    rows = sample_rows()[DATASET]
    entry_term = {student["guid"]: student["cohort_term"] for student in _students()["EXAMPLE_A"]}

    assert len({row["Student_GUID"] for row in rows}) == len(rows)
    assert {row["academic_term"] for row in rows} == {"FALL"}
    assert {entry_term[row["Student_GUID"]] for row in rows} == {"Fall"}
    assert all("gender" not in row for row in rows)


def test_planted_the_sample_links_meeting_an_advisor_to_coming_back() -> None:
    """Built in on purpose, so the Student Journey has something to show: not a finding."""
    retained = {
        student["guid"]: student["retained_next_year"] for student in _students()["EXAMPLE_A"]
    }
    rows = sample_rows()[DATASET]

    def retention(answer: str) -> float:
        group = [
            retained[row["Student_GUID"]] for row in rows if row["met_faculty_advisor"] == answer
        ]
        return sum(group) / len(group)

    assert retention("Y") - retention("N") > 0.2
