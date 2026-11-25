"""From PDP files to dashboards: each college's files, the normalized tables, the records."""

import csv
import hashlib
import sqlite3

import pytest
import yaml
from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app
from app.mock_data import analyst_views
from app.mock_data.ar_cohort_file import generate_mock_ar_cohort_records
from app.mock_data.cohort_records import (
    VIEW_NAME,
    cohort_records_drift,
    cohort_records_view_sql,
    refresh_cohort_records,
)
from app.mock_data.pdp_files import (
    MANIFEST_FILE,
    RAW_COHORT_FILE,
    RAW_COURSE_FILE,
    to_course_rows,
    to_student_guid,
    write_pdp_files,
)
from app.mock_data.pipeline import NORMALIZED_MODEL_FOLDER, NORMALIZED_TABLES
from tests.database import execute, fetch_mappings, with_session


def test_raw_files_are_the_ones_the_manifest_describes() -> None:
    manifest = yaml.safe_load(MANIFEST_FILE.read_text())["files"]
    for name, path in (("pdp_cohort_data", RAW_COHORT_FILE), ("pdp_course_data", RAW_COURSE_FILE)):
        entry = manifest[f"data/raw/{name}.csv"]
        assert hashlib.sha256(path.read_bytes()).hexdigest() == entry["sha256"]


def test_normalized_tables_list_matches_the_pipelines_schema() -> None:
    schema_file = NORMALIZED_MODEL_FOLDER / "config" / "destination_schema.yaml"
    assert set(yaml.safe_load(schema_file.read_text())) == NORMALIZED_TABLES


def test_generated_course_rows_agree_with_their_record() -> None:
    for record in generate_mock_ar_cohort_records()[:200]:
        all_rows = list(to_course_rows(record))
        first_year = f"{record['cohort_year']}-{str(record['cohort_year'] + 1)[2:]}"
        rows = [row for row in all_rows if row["Academic_Year"] == first_year]
        # Only a retained student takes courses the next fall.
        assert (len(rows) < len(all_rows)) == record["retained_next_year"]
        attempted = sum(float(row["Number_of_Credits_Attempted"]) for row in rows)
        earned = sum(float(row["Number_of_Credits_Earned"]) for row in rows)
        assert attempted == record["credits_attempted_year_1"]
        assert earned == record["credits_earned_year_1"]
        for code, field in (
            ("M", "completed_gateway_math_year_1"),
            ("E", "completed_gateway_english_year_1"),
        ):
            for row in (row for row in rows if row["Math_or_English_Gateway"] == code):
                assert (row["Grade"] != "F") == record[field]


def test_generated_files_keep_every_column_and_no_pell_values(tmp_path) -> None:
    cohort_file, course_file, _ = write_pdp_files(tmp_path, include_mock_college=False)
    manifest = yaml.safe_load(MANIFEST_FILE.read_text())["files"]

    with cohort_file.open(newline="") as file:
        rows = list(csv.DictReader(file))
    with course_file.open(newline="") as file:
        course_columns = next(csv.reader(file))

    assert list(rows[0]) == manifest["data/raw/pdp_cohort_data.csv"]["column_names"]
    assert course_columns == manifest["data/raw/pdp_course_data.csv"]["column_names"]
    assert {row["Pell_Status_First_Year"] for row in rows} == {""}


_STUDENT = {
    "institution_id": 1,
    "student_age": None,
    "race": None,
    "gender": None,
    "first_gen": None,
}
_MEMBERSHIP = dict.fromkeys(
    (
        "cohort_term",
        "enrollment_type",
        "enrollment_intensity_first_term",
        "number_of_credits_attempted_yr_1",
        "number_of_credits_earned_yr_1",
        "completed_gateway_math_year1",
        "completed_gateway_english_year1",
        "retention",
        "persistence",
        "time_to_credential",
        "pell_status_first_year",
    )
)


def _view_rows(
    students: list[dict],
    memberships: list[dict],
    courses: list[tuple[str, str, str]] = (),
    tutoring: list[tuple[int, str, str]] = (),
) -> list[sqlite3.Row]:
    """The ar_cohort_records view's rows over a few hand-made rows, in an in-memory SQLite database.

    Only the columns the view reads. Courses are (student, cohort, delivery method), all in the
    cohort's first year. Tutoring rows are (institution, student, academic year).
    """
    database = sqlite3.connect(":memory:")
    database.row_factory = sqlite3.Row
    database.executescript(
        "CREATE TABLE student (student_id, institution_id, student_age, race, gender, first_gen);"
        f"CREATE TABLE cohort_membership (student_id, cohort, {', '.join(_MEMBERSHIP)});"
        "CREATE TABLE term (term_id, academic_year);"
        "CREATE TABLE course_enrollment (student_id, cohort, term_id, delivery_method);"
        "CREATE TABLE tutoring_participation (institution_id, student_id, academic_year);"
    )
    database.executemany("INSERT INTO tutoring_participation VALUES (?, ?, ?)", tutoring)
    for table, rows in (("student", students), ("cohort_membership", memberships)):
        for row in rows:
            database.execute(
                f"INSERT INTO {table} ({', '.join(row)}) VALUES ({', '.join('?' * len(row))})",
                list(row.values()),
            )
    for index, (student, cohort, method) in enumerate(courses):
        database.execute("INSERT INTO term VALUES (?, ?)", (index, cohort))
        database.execute(
            "INSERT INTO course_enrollment VALUES (?, ?, ?, ?)", (student, cohort, index, method)
        )
    database.execute(f"CREATE VIEW ar_cohort_records AS {cohort_records_view_sql()}")
    return database.execute("SELECT * FROM ar_cohort_records ORDER BY cohort_year").fetchall()


def test_the_view_translates_stored_codes_to_our_vocabulary() -> None:
    student = _STUDENT | {
        "student_id": "A1",
        "student_age": ">20 - 24",
        "race": "Hispanic",
        "gender": "X",
    }
    membership = _MEMBERSHIP | {
        "student_id": "A1",
        "cohort": "2022-23",
        "cohort_term": "WINTER",
        "enrollment_type": "Re-admit",
        "enrollment_intensity_first_term": "UNKNOWN",
        "number_of_credits_attempted_yr_1": 12.0,
        "completed_gateway_math_year1": "C",
        "completed_gateway_english_year1": "NA",
        "retention": 1,
        "time_to_credential": 2.3,
        "pell_status_first_year": "Y",
    }

    [record] = _view_rows([student], [membership], courses=[("A1", "2022-23", "O")])

    assert record["organization"] == "MOCK"
    assert (record["cohort_year"], record["cohort_term"]) == (2022, "Winter")
    assert (record["age_group"], record["enrollment_type"]) == ("21 to 24", "Re-Admit")
    assert (record["race_ethnicity"], record["enrollment_intensity"]) == (
        "Hispanic or Latino",
        "Unknown",
    )
    assert (record["gender"], record["first_generation"]) == ("Non-Binary", None)
    assert record["course_modality"] == "Online"
    assert (
        record["completed_gateway_math_year_1"],
        record["completed_gateway_english_year_1"],
    ) == (1, 0)
    assert (record["retained_next_year"], record["persisted_next_year"]) == (1, 1)
    assert record["credits_earned_year_1"] is None
    # No Pell or other financial aid, and no ids. sqlite3.Row's `in` checks values, so compare the
    # column names themselves.
    names = set(record.keys())
    assert not {name for name in names if "pell" in name or "aid" in name}
    assert not {"student_id", "student_key"} & names


def test_persistence_is_continuing_anywhere_while_retention_is_staying_here() -> None:
    students = [_STUDENT | {"student_id": name} for name in ("A", "B", "C")]
    memberships = [
        _MEMBERSHIP | {"student_id": "A", "cohort": "2020-21", "retention": 1, "persistence": 0},
        _MEMBERSHIP | {"student_id": "B", "cohort": "2021-22", "retention": 0, "persistence": 1},
        _MEMBERSHIP | {"student_id": "C", "cohort": "2022-23", "retention": 0, "persistence": 0},
    ]

    flags = [
        (row["retained_next_year"], row["persisted_next_year"])
        for row in _view_rows(students, memberships)
    ]

    assert flags == [(1, 1), (0, 1), (0, 0)]


def test_most_common_modality_breaks_ties_by_code() -> None:
    students = [_STUDENT | {"student_id": name} for name in ("A", "B", "C")]
    memberships = [
        _MEMBERSHIP | {"student_id": "A", "cohort": "2020-21"},
        _MEMBERSHIP | {"student_id": "B", "cohort": "2021-22"},
        _MEMBERSHIP | {"student_id": "C", "cohort": "2022-23"},
    ]
    courses = [
        ("A", "2020-21", "O"),
        ("A", "2020-21", "O"),
        ("A", "2020-21", "F"),
        ("B", "2021-22", "O"),
        ("B", "2021-22", "F"),
    ]

    modalities = [row["course_modality"] for row in _view_rows(students, memberships, courses)]

    assert modalities == ["Online", "On campus", "Unknown"]  # C has no first-year courses


@pytest.mark.usefixtures("normalized_tables")
def test_every_generated_student_reaches_the_dashboards_through_the_normalized_tables() -> None:
    generated = generate_mock_ar_cohort_records()

    assert fetch_mappings("SELECT count(*) AS n FROM cohort_membership")[0]["n"] == len(generated)
    assert fetch_mappings("SELECT count(*) AS n FROM ar_cohort_records")[0]["n"] == len(generated)
    assert {row["n"] for row in fetch_mappings("SELECT count(*) AS n FROM load_run")} == {1}


@pytest.mark.usefixtures("normalized_tables")
def test_records_match_what_the_generator_made() -> None:
    generated = generate_mock_ar_cohort_records()
    by_group = fetch_mappings(
        "SELECT organization, cohort_year, gender, enrollment_type, course_modality, "
        "count(*) AS n, sum(credits_earned_year_1) AS earned FROM ar_cohort_records "
        "GROUP BY organization, cohort_year, gender, enrollment_type, course_modality"
    )
    expected: dict[tuple, list[float]] = {}
    for record in generated:
        key = (
            record["organization"],
            record["cohort_year"],
            record["gender"],
            record["enrollment_type"],
            record["course_modality"],
        )
        totals = expected.setdefault(key, [0, 0.0])
        totals[0] += 1
        totals[1] += record["credits_earned_year_1"]

    assert {
        (
            r["organization"],
            r["cohort_year"],
            r["gender"],
            r["enrollment_type"],
            r["course_modality"],
        ): [
            r["n"],
            r["earned"],
        ]
        for r in by_group
    } == expected


@pytest.mark.usefixtures("normalized_tables")
def test_students_belong_to_their_own_college() -> None:
    generated = generate_mock_ar_cohort_records()[0]
    rows = fetch_mappings(
        "SELECT i.name FROM student s JOIN institution i ON i.institution_id = s.institution_id "
        f"WHERE s.student_id = '{to_student_guid(generated)}'"
    )

    assert rows == [{"name": "Example College B"}]
    assert {row["name"] for row in fetch_mappings("SELECT name FROM institution")} == {
        "MockCollege",
        "Example College B",
        "Example College A",
    }


@pytest.mark.usefixtures("normalized_tables")
def test_the_api_remakes_the_dashboards_view_when_it_starts(monkeypatch) -> None:
    monkeypatch.setattr(settings, "REFRESH_VIEWS_ON_STARTUP", True)  # off for the other tests

    # As if the view's definition had changed in code since the last load: every view gone.
    async def drop_every_view(session) -> None:
        await analyst_views.drop_views(session)
        await session.commit()

    with_session(drop_every_view)

    with TestClient(app):  # starting the API runs its startup
        pass

    assert fetch_mappings(f"SELECT count(*) AS n FROM {VIEW_NAME}")[0]["n"] > 0


def test_nothing_is_remade_before_the_pdp_data_is_loaded(monkeypatch) -> None:
    async def no_tables(session):
        return set()

    monkeypatch.setattr(analyst_views, "existing_tables", no_tables)

    assert "isn't loaded" in with_session(analyst_views.refresh_views)


@pytest.mark.usefixtures("normalized_tables")
@pytest.mark.skipif(settings.database_engine != "postgresql", reason="a plain view can't drift")
def test_the_drift_check_finds_a_write_that_skipped_the_refresh() -> None:
    assert with_session(cohort_records_drift) == 0

    # A write to the tables that doesn't refresh the stored copy: one student retained no more.
    execute(
        "UPDATE cohort_membership SET retention = NOT retention "
        "WHERE student_id = (SELECT min(student_id) FROM cohort_membership)"
    )
    try:
        assert with_session(cohort_records_drift) > 0
    finally:
        execute(
            "UPDATE cohort_membership SET retention = NOT retention "
            "WHERE student_id = (SELECT min(student_id) FROM cohort_membership)"
        )

        async def refresh(session) -> None:
            await refresh_cohort_records(session)
            await session.commit()

        with_session(refresh)

    assert with_session(cohort_records_drift) == 0


def test_tutored_in_year_1_is_known_only_for_a_college_that_sent_tutoring_data() -> None:
    students = [
        _STUDENT | {"student_id": "T1", "institution_id": 2},
        _STUDENT | {"student_id": "T2", "institution_id": 2},
        _STUDENT | {"student_id": "L1", "institution_id": 3},
    ]
    memberships = [
        _MEMBERSHIP | {"student_id": student, "cohort": "2022-23"} for student in ("T1", "T2", "L1")
    ]
    # T1 tutored in year 1; T2 only in year 2, which isn't year 1. Example College A sent nothing.
    tutoring = [(2, "T1", "2022-23"), (2, "T2", "2023-24")]

    rows = _view_rows(students, memberships, tutoring=tutoring)

    assert [(row["organization"], row["tutored_year_1"]) for row in rows] == [
        ("EXAMPLE_B", 1),
        ("EXAMPLE_B", 0),
        ("EXAMPLE_A", None),
    ]
