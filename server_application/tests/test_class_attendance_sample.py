"""Example College A's class attendance: Present or Absent only, and the story the sample tells."""

import csv
import io
import json
from collections import defaultdict
from datetime import date

import pytest

from app.mock_data.college_samples import _students, sample_rows
from app.services.uploads.checks import check_file
from app.services.uploads.datasets import find_dataset

DATASET = "example_a_class_attendance"
GUID = "B" * 32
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
GOOD = 0.8  # a third is good at or above this share of meetings Present


def _csv(rows: list[list[str]]) -> bytes:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(HEADER)
    writer.writerows(rows)
    return buffer.getvalue().encode()


def _meeting(day: str, status: str) -> list[str]:
    return [GUID, "2024-25", "FALL", "MATH", "1100", "01", "EXA-I001", day, "1", status, ""]


def test_an_excused_meeting_is_refused_by_row_number_not_id() -> None:
    rows = [
        _meeting("2024-08-26", "Present"),
        _meeting("2024-08-28", "Excused"),
        _meeting("2024-09-02", "Absent"),
    ]

    result = check_file(_csv(rows), find_dataset(DATASET))

    [excused] = result.errors
    assert (excused.rule, excused.column, excused.rows) == (
        "allowed_values",
        "attendance_status",
        [3],
    )
    assert GUID not in json.dumps(excused.model_dump())


def test_present_and_absent_upload_cleanly() -> None:
    rows = [_meeting("2024-08-26", "Present"), _meeting("2024-08-28", "Absent")]

    assert check_file(_csv(rows), find_dataset(DATASET)).errors == []


@pytest.fixture(scope="module")
def classes() -> list[tuple[bool, float, float, float]]:
    """Each finished class in the sample: whether it passed, and its share of meetings Present over
    the whole term, the first third and the middle third."""
    grades = {
        (
            c["Student_GUID"],
            c["Course_Prefix"],
            c["Course_Number"],
            c["Academic_Year"],
            c["Academic_Term"],
        ): c["Grade"]
        for student in _students()["EXAMPLE_A"]
        for c in student["courses"]
    }
    meetings = defaultdict(list)
    for row in sample_rows()[DATASET]:
        key = (row["Student_GUID"], row["Course_Prefix"], row["Course_Number"])
        meetings[(*key, row["academic_year"], row["academic_term"])].append(
            (date.fromisoformat(row["class_date"]), row["attendance_status"] == "Present")
        )
    latest = max(key[3:] for key in meetings)
    found = []
    for key, held in meetings.items():
        if key[3:] == latest:  # still running when the sample was made
            continue
        held.sort()
        first, last = held[0][0], held[-1][0]
        span = max((last - first).days, 1)
        thirds = [
            [p for d, p in held if min(3 * (d - first).days // span, 2) == i] for i in range(3)
        ]
        passed = grades[key] != "F"
        found.append(
            (
                passed,
                sum(p for _, p in held) / len(held),
                sum(thirds[0]) / len(thirds[0]),
                sum(thirds[1]) / len(thirds[1]),
            )
        )
    return found


def test_the_sample_has_no_excused_meeting() -> None:
    statuses = {row["attendance_status"] for row in sample_rows()[DATASET]}

    assert statuses == {"Present", "Absent"}


def test_planted_about_one_class_in_five_starts_poorly_and_about_40_percent_recover(
    classes,
) -> None:
    poor = [middle for _, _, first, middle in classes if first < GOOD]

    assert 0.15 <= len(poor) / len(classes) <= 0.26
    assert 0.33 <= sum(middle >= GOOD for middle in poor) / len(poor) <= 0.52


def test_planted_recovering_from_a_poor_start_goes_with_passing(classes) -> None:
    def pass_rate(start_good: bool, middle_good: bool) -> float:
        group = [
            passed
            for passed, _, first, middle in classes
            if (first >= GOOD) == start_good and (middle >= GOOD) == middle_good
        ]
        return sum(group) / len(group)

    assert pass_rate(True, True) == pytest.approx(0.90, abs=0.06)
    assert pass_rate(True, False) == pytest.approx(0.40, abs=0.08)
    assert pass_rate(False, True) == pytest.approx(0.70, abs=0.08)
    assert pass_rate(False, False) == pytest.approx(0.20, abs=0.08)


def test_planted_passed_classes_attend_far_more_than_classes_not_passed(classes) -> None:
    def average(passed: bool) -> float:
        rates = [whole for p, whole, _, _ in classes if p == passed]
        return sum(rates) / len(rates)

    assert average(True) == pytest.approx(0.90, abs=0.04)
    assert average(False) == pytest.approx(0.55, abs=0.06)
