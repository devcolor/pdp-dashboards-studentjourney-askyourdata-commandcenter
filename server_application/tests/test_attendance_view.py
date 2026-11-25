"""Student Journey's "Class attendance and grades": class attendance joined to PDP course grades."""

import csv
import io
import re
import uuid
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.mock_data.cohort_records import INSTITUTION_IDS
from app.mock_data.college_samples import _students, write_samples
from app.services.attendance_settings import attendance_settings
from app.services.attendance_view import (
    DID_NOT_PASS,
    NO_GRADE,
    PASSED,
    POOR_GOOD,
    POOR_POOR,
    outcome_of,
)
from app.services.uploads import filing
from tests.database import execute, fetch_mappings

DASHBOARD = "/api/v1/dashboards/student-journey-attendance"
UPLOADS = "/api/v1/uploads"


@pytest.fixture
def client(analyst_client: TestClient) -> TestClient:
    """Uploading takes an Analyst's sign-in, so every request here comes from one."""
    return analyst_client


DATASET = "example_a_class_attendance"
HEADER = [
    "Student_GUID",
    "academic_year",
    "academic_term",
    "Course_Prefix",
    "Course_Number",
    "Section_ID",
    "Instructor_ID",
    "class_date",
    "meeting_number",
    "attendance_status",
    "last_date_of_attendance",
]
WHOLE_TERM = "over the whole term"
FIRST_THIRD = "in the first third"
RECOVERY = "After a poor start"
METERS = "Attendance and pass rates"
LEFT_OUT = "Left out of the meters and charts"
TERM_STARTS = {"FALL": (0, 9, 1), "SPRING": (1, 1, 15), "SUMMER": (1, 6, 1)}


@pytest.fixture
def colleges_folder(tmp_path, monkeypatch):
    """Uploads land in a temporary folder, never in the repository's data/colleges/."""
    monkeypatch.setattr(filing, "COLLEGES_FOLDER", tmp_path / "data" / "colleges")


@pytest.fixture(scope="module")
def sample(tmp_path_factory) -> Path:
    return write_samples(tmp_path_factory.mktemp("samples") / "colleges")[DATASET]


def _upload(client: TestClient, content: bytes) -> None:
    report = client.post(
        UPLOADS,
        data={"college": "example_a", "dataset": DATASET},
        files={"file": ("attendance.csv", content, "text/csv")},
    ).json()
    assert report["passed"] and report["loaded"], report["errors"]


def _dashboard(client: TestClient, **filters: str) -> dict:
    response = client.get(DASHBOARD, params={"organization": "EXAMPLE_A", **filters})
    assert response.status_code == 200, response.json()
    return response.json()


def _panel(dashboard: dict, words: str) -> dict:
    return next(panel for panel in dashboard["panels"] if words in panel["title"])


def _rows(panel: dict) -> dict[str, dict]:
    """A chart's columns by their label."""
    return {row[panel["x_key"]]: row for row in panel["rows"]}


def _meter(dashboard: dict, label: str) -> dict:
    return next(item for item in _panel(dashboard, METERS)["items"] if item["label"] == label)


def _left_out(dashboard: dict) -> str:
    return next((note for note in dashboard["notes"] if LEFT_OUT in note), "")


# --- Classes made up for a test, on PDP's own course records


def _course_records() -> list[dict]:
    """Example College A's PDP course records, each with its course and term, oldest term first."""
    return fetch_mappings(
        "SELECT e.enrollment_id, e.student_id, e.grade, e.section_id, c.course_prefix, "
        "c.course_number, t.academic_year, upper(t.academic_term) AS academic_term "
        "FROM course_enrollment e JOIN course c ON c.course_id = e.course_id "
        "JOIN term t ON t.term_id = e.term_id JOIN student s ON s.student_id = e.student_id "
        f"WHERE s.institution_id = {INSTITUTION_IDS['EXAMPLE_A']} "
        "ORDER BY t.sort_order, e.enrollment_id"
    )


@pytest.fixture(scope="module")
def records(normalized_tables) -> list[dict]:
    return _course_records()


def _term_start(record: dict) -> date:
    years_on, month, day = TERM_STARTS[record["academic_term"]]
    return date(int(record["academic_year"][:4]) + years_on, month, day)


def _meetings(record: dict, statuses: str, section: str = "01") -> list[list[str]]:
    """A class's meetings two days apart from the start of its term: P is Present, A Absent."""
    start = _term_start(record)
    return [
        [
            record["student_id"],
            record["academic_year"],
            record["academic_term"],
            record["course_prefix"],
            record["course_number"],
            section,
            "EXA-I001",
            (start + timedelta(days=2 * index)).isoformat(),
            "1",
            "Present" if status == "P" else "Absent",
            "",
        ]
        for index, status in enumerate(statuses)
    ]


def _running(student_id: str) -> list[list[str]]:
    """One meeting in a term long after the rest, so the classes a test makes aren't the latest
    term's, which is left out as still running."""
    later = {
        "student_id": student_id,
        "academic_year": "2030-31",
        "academic_term": "FALL",
        "course_prefix": "ZZZZ",
        "course_number": "9999",
    }
    return _meetings(later, "P")


def _csv(rows: list[list[str]]) -> bytes:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(HEADER)
    writer.writerows(rows)
    return buffer.getvalue().encode()


def _upload_classes(client: TestClient, classes: list[list[list[str]]]) -> None:
    rows = [row for meetings in classes for row in meetings]
    _upload(client, _csv(rows + _running(rows[0][0])))


def _one_student_with(records: list[dict], count: int) -> list[dict]:
    """`count` of one student's course records, none in the latest term."""
    by_student = defaultdict(list)
    for record in records:
        by_student[record["student_id"]].append(record)
    return next(found[:count] for found in by_student.values() if len(found) >= count)


def _count(detail: str, word: str) -> int:
    return int(re.search(rf"([\d,]+) {word}", detail).group(1).replace(",", ""))


# --- What's refused or empty


@pytest.mark.usefixtures("normalized_tables")
def test_no_college_is_refused_rather_than_pooled(client: TestClient) -> None:
    response = client.get(DASHBOARD)

    assert response.status_code == 400
    assert "Choose a college" in response.json()["error"]["message"]


@pytest.mark.usefixtures("normalized_tables")
def test_before_an_upload_it_says_which_upload_fills_it_and_shows_no_numbers(
    client: TestClient,
) -> None:
    dashboard = _dashboard(client)

    assert dashboard["student_count"] > 0
    assert all(not panel.get("rows", panel.get("items")) for panel in dashboard["panels"])
    assert all(
        "Upload example_a_class_attendance in Analyst Workspace › Data Uploads"
        in panel["empty_message"]
        for panel in dashboard["panels"]
    )
    assert not _left_out(dashboard)


@pytest.mark.usefixtures("normalized_tables", "colleges_folder")
def test_another_college_is_told_this_view_is_example_college_as(
    client: TestClient, sample: Path
) -> None:
    _upload(client, sample.read_bytes())

    dashboard = _dashboard(client, organization="EXAMPLE_B")

    assert dashboard["student_count"] > 0
    assert all(not panel.get("rows", panel.get("items")) for panel in dashboard["panels"])
    assert all(
        "Choose Example College A" in panel["empty_message"] for panel in dashboard["panels"]
    )
    assert not _left_out(dashboard)


# --- The page's shape


@pytest.mark.usefixtures("normalized_tables", "colleges_folder")
def test_no_tiles_then_six_meters_and_three_column_charts_without_captions_or_targets(
    client: TestClient, sample: Path
) -> None:
    _upload(client, sample.read_bytes())

    dashboard = _dashboard(client)

    assert dashboard["stats"] == []
    assert [panel["kind"] for panel in dashboard["panels"]] == [
        "progress",
        "columns",
        "columns",
        "columns",
    ]
    meters = dashboard["panels"][0]
    assert meters["wide"] and meters["show_target_line"] is False
    assert [item["label"] for item in meters["items"]] == [
        "Average attendance",
        "Classes passed",
        "Attendance in the first third",
        "Classes off to a poor start",
        "Poor starts that recovered",
        "Passed after recovering",
    ]
    assert all(item["target"] is None for item in meters["items"])
    assert [panel["wide"] for panel in dashboard["panels"][1:]] == [False, False, True]
    assert all(panel["caption"] is None for panel in dashboard["panels"])
    bands = attendance_settings().band_labels
    assert list(_rows(_panel(dashboard, WHOLE_TERM))) == bands
    assert list(_rows(_panel(dashboard, FIRST_THIRD))) == bands
    assert list(_rows(_panel(dashboard, RECOVERY))) == [
        "Good start, good middle",
        "Good start, poor middle",
        POOR_GOOD,
        POOR_POOR,
    ]


@pytest.mark.usefixtures("normalized_tables", "colleges_folder")
def test_every_band_shows_even_with_no_classes_in_it(client: TestClient, records) -> None:
    _upload_classes(client, [_meetings(records[0], "PPPP")])

    rows = _rows(_panel(_dashboard(client), WHOLE_TERM))

    assert list(rows) == attendance_settings().band_labels
    assert rows["0–49%"]["pass_rate"] is None
    assert rows["0–49%"]["detail"] == "0 classes, 0 students"


# --- Which classes are counted


@pytest.mark.usefixtures("normalized_tables", "colleges_folder")
def test_a_class_joins_although_its_sections_differ(client: TestClient, records) -> None:
    record = records[0]
    assert record["section_id"] != "99"
    _upload_classes(client, [_meetings(record, "PPPP", section="99")])

    dashboard = _dashboard(client)

    assert _rows(_panel(dashboard, WHOLE_TERM))["90–100%"]["classes"] == 1
    assert "no PDP course record" not in _left_out(dashboard)


@pytest.mark.parametrize("grade", ["4", "3", "2", "1.7", "P", "p", "4.0"])
def test_a_c_minus_and_above_or_p_passes(grade: str) -> None:
    assert outcome_of(grade, attendance_settings().pass_mark) == PASSED


@pytest.mark.parametrize("grade", ["1.3", "1", "0", "F", "W", "I"])
def test_a_d_plus_and_below_f_w_and_i_do_not_pass(grade: str) -> None:
    assert outcome_of(grade, attendance_settings().pass_mark) == DID_NOT_PASS


@pytest.mark.parametrize("grade", ["A", "M", "O", "", None, "UNKNOWN"])
def test_audit_m_o_and_blank_are_no_grade(grade: str | None) -> None:
    assert outcome_of(grade, attendance_settings().pass_mark) == NO_GRADE


@pytest.mark.usefixtures("normalized_tables", "colleges_folder")
def test_grades_fall_in_their_group_and_ungraded_classes_stay_out_of_pass_rates(
    client: TestClient, records
) -> None:
    grades = ["4", "3", "2", "1.7", "P", "1.3", "1", "0", "F", "W", "I", "A", "M", "O", None]
    chosen = records[: len(grades)]
    # The PDP rows are shared by every test: note their grades, and put them back after.
    before = {record["enrollment_id"]: record["grade"] for record in chosen}
    _set_grades(dict(zip(before, grades, strict=True)))
    try:
        _upload_classes(client, [_meetings(record, "PPPP") for record in chosen])
        dashboard = _dashboard(client)
    finally:
        _set_grades(before)

    assert _meter(dashboard, "Classes passed")["display"] == "45%"  # 5 of 11
    top = _rows(_panel(dashboard, WHOLE_TERM))["90–100%"]
    assert top["classes"] == 11
    assert "4 classes with no pass or fail grade" in _left_out(dashboard)


def _set_grades(grades: dict[int, str | None]) -> None:
    def literal(grade: str | None) -> str:
        return "NULL" if grade is None else f"'{grade}'"

    cases = " ".join(f"WHEN {key} THEN {literal(grade)}" for key, grade in grades.items())
    execute(
        f"UPDATE course_enrollment SET grade = CASE enrollment_id {cases} END "
        f"WHERE enrollment_id IN ({', '.join(str(key) for key in grades)})"
    )


@pytest.mark.usefixtures("normalized_tables", "colleges_folder")
def test_unmatched_classes_and_the_latest_term_are_named_and_kept_out_of_the_numbers(
    client: TestClient, records
) -> None:
    earlier, later = records[0], records[-1]
    assert (earlier["academic_year"], earlier["academic_term"]) != (
        later["academic_year"],
        later["academic_term"],
    )
    no_course = {**earlier, "course_prefix": "ZZZ", "course_number": "0001"}
    _upload(
        client,
        _csv(
            _meetings(earlier, "PPPP")
            + _meetings(no_course, "AAAA")
            + _meetings(later, "AAAA")  # in the latest term: still running
        ),
    )

    # Every class in the latest term is still running, with attendance or without.
    running = [r for r in records if r["academic_year"] == later["academic_year"]]
    running = [r for r in running if r["academic_term"] == later["academic_term"]]

    dashboard = _dashboard(client)

    note = _left_out(dashboard)
    assert f"{len(running)} classes in the latest term of the attendance upload" in note
    assert "1 class with attendance but no PDP course record" in note
    no_attendance = len(records) - 1 - len(running)
    assert f"{no_attendance:,} classes with a PDP course record but no attendance" in note
    assert _meter(dashboard, "Average attendance")["display"] == "100%"
    assert sum(row["classes"] for row in _panel(dashboard, WHOLE_TERM)["rows"]) == 1


@pytest.mark.usefixtures("normalized_tables", "colleges_folder")
def test_no_note_when_no_class_is_left_out(client: TestClient, records) -> None:
    # Every course record has attendance, and the latest term holds only the one made up here.
    _upload_classes(client, [_meetings(record, "PPAP") for record in records])

    dashboard = _dashboard(client)

    assert _left_out(dashboard) == (
        "Left out of the meters and charts, which need both attendance and a grade: "
        "1 class in the latest term of the attendance upload, still running."
    )


# --- The numbers


@pytest.mark.usefixtures("normalized_tables", "colleges_folder")
def test_average_attendance_averages_classes_not_meetings(client: TestClient, records) -> None:
    short, long = _one_student_with(records, 2)
    _upload_classes(client, [_meetings(short, "PPPP"), _meetings(long, "PA" * 10)])

    dashboard = _dashboard(client)

    assert _meter(dashboard, "Average attendance")["display"] == "75%"  # not 14 of 24 meetings


@pytest.mark.usefixtures("normalized_tables", "colleges_folder")
def test_a_column_of_three_classes_shows_with_its_value_and_count(
    client: TestClient, records
) -> None:
    three = _one_student_with(records, 3)
    _upload_classes(client, [_meetings(record, "PAAA") for record in three])

    lowest = _rows(_panel(_dashboard(client), WHOLE_TERM))["0–49%"]

    assert lowest["pass_rate"] is not None
    assert lowest["detail"] == "3 classes, 1 student"
    assert _panel(_dashboard(client), WHOLE_TERM)["detail_key"] == "detail"


@pytest.mark.usefixtures("normalized_tables", "colleges_folder")
def test_old_excused_meetings_are_ignored(client: TestClient, records) -> None:
    record = records[0]
    _upload_classes(client, [_meetings(record, "PPPP")])
    # Uploads refuse Excused now; rows from before that may still hold it.
    for row in fetch_mappings(
        f"SELECT * FROM {DATASET} WHERE student_id = '{record['student_id']}' "
        f"AND course_prefix = '{record['course_prefix']}' "
        f"AND course_number = '{record['course_number']}'"
    ):
        execute(
            f"INSERT INTO {DATASET} (id, upload_id, institution_id, student_id, uploaded_at, "
            "uploaded_by, academic_year, academic_term, course_prefix, course_number, "
            "section_id, instructor_id, class_date, meeting_number, attendance_status, "
            "last_date_of_attendance) "
            f"SELECT '{uuid.uuid4().hex}', upload_id, institution_id, student_id, uploaded_at, "
            "uploaded_by, academic_year, academic_term, course_prefix, course_number, "
            "section_id, instructor_id, class_date, 2, 'Excused', last_date_of_attendance "
            f"FROM {DATASET} WHERE id = '{_id(row['id'])}'"
        )

    dashboard = _dashboard(client)

    assert _meter(dashboard, "Average attendance")["display"] == "100%"


def _id(value: object) -> str:
    """A row's id as the database compares it: SQLite keeps it as 32 hex characters."""
    return value.hex if isinstance(value, uuid.UUID) else str(value)


@pytest.mark.usefixtures("normalized_tables", "colleges_folder")
def test_the_student_count_counts_students_not_classes(client: TestClient, sample: Path) -> None:
    _upload(client, sample.read_bytes())

    dashboard = _dashboard(client)
    one_cohort = _dashboard(client, cohort_year="2024")

    students = _students()["EXAMPLE_A"]
    assert dashboard["student_count"] == len(students)
    assert one_cohort["student_count"] == sum(s["cohort_year"] == 2024 for s in students)
    classes = sum(row["classes"] for row in _panel(dashboard, WHOLE_TERM)["rows"])
    assert classes > dashboard["student_count"]


# --- The sample's story, through the view


@pytest.mark.usefixtures("normalized_tables", "colleges_folder")
def test_planted_pass_rates_rise_with_attendance_and_recovering_goes_with_passing(
    client: TestClient, sample: Path
) -> None:
    """Built in on purpose in the sample, to check the join: not a finding."""
    _upload(client, sample.read_bytes())

    dashboard = _dashboard(client)

    for words in (WHOLE_TERM, FIRST_THIRD):
        rates = [row["pass_rate"] for row in _panel(dashboard, words)["rows"]]
        assert rates[0] < rates[-1], words
    recovery = _rows(_panel(dashboard, RECOVERY))
    assert recovery[POOR_GOOD]["pass_rate"] > recovery[POOR_POOR]["pass_rate"]


@pytest.mark.usefixtures("normalized_tables", "colleges_folder")
def test_the_last_three_meters_agree_with_the_recovery_chart(
    client: TestClient, sample: Path
) -> None:
    _upload(client, sample.read_bytes())

    dashboard = _dashboard(client)

    groups = {label: row["classes"] for label, row in _rows(_panel(dashboard, RECOVERY)).items()}
    poor = groups[POOR_GOOD] + groups[POOR_POOR]
    assert _meter(dashboard, "Classes off to a poor start")["value"] == pytest.approx(
        poor / sum(groups.values()) * 100, abs=0.05
    )
    assert _meter(dashboard, "Poor starts that recovered")["value"] == pytest.approx(
        groups[POOR_GOOD] / poor * 100, abs=0.05
    )
    recovered = _rows(_panel(dashboard, RECOVERY))[POOR_GOOD]["pass_rate"]
    assert round(_meter(dashboard, "Passed after recovering")["value"]) == recovered


@pytest.mark.usefixtures("normalized_tables", "colleges_folder")
def test_no_instructor_section_student_id_or_date_leaves_the_server(
    client: TestClient, sample: Path
) -> None:
    _upload(client, sample.read_bytes())
    rows = list(csv.DictReader(io.StringIO(sample.read_text())))

    body = client.get(DASHBOARD, params={"organization": "EXAMPLE_A"}).text

    assert "instructor" not in body.lower()
    assert "section" not in body.lower()
    for row in rows:
        assert row["Student_GUID"] not in body
        assert row["Instructor_ID"] not in body
        assert row["class_date"] not in body
