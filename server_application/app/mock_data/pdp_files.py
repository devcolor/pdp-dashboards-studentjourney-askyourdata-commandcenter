"""Every college's students as one pair of PDP files, for the normalized data model to load.

MockCollege's rows are the datathon's synthetic files (data/raw/), copied as they are. Example
Colleges A and B's generated records are written in the same 85 and 35 columns, so all three take
the same path through the pipeline: mapped, fixed and validated the same way. Columns the generator
doesn't model stay blank, Pell and financial aid among them.
"""

import csv
import hashlib
import hmac
import json
from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import Any

from app.core.config import SERVER_ROOT
from app.mock_data.ar_cohort_file import CREDITS_PER_COURSE, generate_mock_ar_cohort_records

REPOSITORY_ROOT = SERVER_ROOT.parent
RAW_COHORT_FILE = REPOSITORY_ROOT / "data" / "raw" / "pdp_cohort_data.csv"
RAW_COURSE_FILE = REPOSITORY_ROOT / "data" / "raw" / "pdp_course_data.csv"
MANIFEST_FILE = REPOSITORY_ROOT / "data" / "manifest.json"
PDP_FILES_FOLDER = SERVER_ROOT / "data" / "pdp_files"
COHORT_FILE_NAME = "pdp_cohort_data.csv"
COURSE_FILE_NAME = "pdp_course_data.csv"

AGE_CODES = {"21 to 24": ">20 - 24"}
RACE_CODES = {"Hispanic or Latino": "Hispanic"}
ENROLLMENT_TYPE_CODES = {"Re-Admit": "Re-admit"}
GENDER_CODES = {"Female": "F", "Male": "M"}
DELIVERY_METHOD_CODES = {"On campus": "F", "Online": "O", "Hybrid": "H"}
# When a term's courses run, as (month, day), and whether it's in the academic year's second
# calendar year.
TERM_DATES = {
    "Fall": ((8, 25), (12, 15), False),
    "Spring": ((1, 15), (5, 10), True),
    "Summer": ((6, 1), (8, 1), True),
}
MATH_GATEWAY = ("MATH", "1100", "College Algebra", "27.0101", "M")
ENGLISH_GATEWAY = ("ENGL", "1010", "College Composition", "23.1301", "E")
# Prefix, number, name, CIP code and gateway code, in the order a student takes them.
OTHER_COURSES = (
    ("NAS", "1010", "Introduction to Native American Studies", "05.0202", "N"),
    ("BIOL", "1110", "Concepts of Biology", "26.0101", "N"),
    ("PSYC", "1010", "General Psychology", "42.0101", "N"),
    ("HIST", "1200", "Tribal History", "54.0101", "N"),
    ("BUSN", "1000", "Introduction to Business", "52.0101", "N"),
    ("ARTS", "1050", "Traditional Arts", "50.0701", "N"),
    ("CSCI", "1000", "Computer Applications", "11.0101", "N"),
    ("SOCI", "1100", "Introduction to Sociology", "45.1101", "N"),
    ("COMM", "1100", "Public Speaking", "09.0101", "N"),
    ("ENVS", "1200", "Environmental Science", "03.0104", "N"),
    ("EDUC", "1000", "College Success", "13.0101", "N"),
    ("HLTH", "1300", "Community Health", "51.2208", "N"),
)
PASSING_GRADE = "3"
FAILING_GRADE = "F"


# Each generated college's demo key: its Student_GUIDs are its made-up student numbers anonymized
# with it, the way a real college anonymizes its IDs. The upload form knows these keys too
# (client_application/src/lib/college-keys.ts), so a demo file of student numbers anonymizes into
# GUIDs that match. Demo only: a real college's key never leaves the college.
DEMO_COLLEGE_KEYS = {
    "EXAMPLE_B": "demo-key-example_b",
    "EXAMPLE_A": "demo-key-example_a",
}


def anonymize_id(key: str, student_id: str) -> str:
    """HMAC-SHA256 of the trimmed ID, keyed by the trimmed key, as 32 hex characters in capitals.

    The same hash as normalized-data-model/tools/anonymize_ids.py, which a college runs on its own
    computer with nothing installed, so it can't import this; a test checks the two agree.
    """
    digest = hmac.new(key.strip().encode(), student_id.strip().encode(), hashlib.sha256)
    return digest.hexdigest()[:32].upper()


def to_student_guid(record: dict[str, Any]) -> str:
    """A generated student's Student_GUID: their student number, anonymized with the demo key."""
    return anonymize_id(DEMO_COLLEGE_KEYS[record["organization"]], record["student_number"])


def _cohort_label(cohort_year: int) -> str:
    return f"{cohort_year}-{str(cohort_year + 1)[2:]}"


def _number(value: float | None) -> str:
    return "." if value is None else f"{value:g}"


def _flag(value: bool) -> str:
    return "1" if value else "0"


def _yes_no(value: bool | None) -> str:
    return "" if value is None else ("Y" if value else "N")


def _gateway(value: bool | None) -> str:
    return "" if value is None else ("C" if value else "D")


def _shared_student_columns(record: dict[str, Any]) -> dict[str, str]:
    """The columns both files repeat for a student."""
    race = record["race_ethnicity"]
    return {
        "Student_GUID": to_student_guid(record),
        "Student_Age": AGE_CODES.get(record["age_group"], record["age_group"]),
        "Race": RACE_CODES.get(race, race),
        "Ethnicity": "H" if race == "Hispanic or Latino" else "N",
        "Gender": GENDER_CODES[record["gender"]],
        "Cohort": _cohort_label(record["cohort_year"]),
        "Cohort_Term": record["cohort_term"].upper(),
    }


def to_cohort_row(record: dict[str, Any]) -> dict[str, str]:
    """One generated record as a row of the cohort file."""
    enrollment_type = record["enrollment_type"]
    return {
        **_shared_student_columns(record),
        "Enrollment_Type": ENROLLMENT_TYPE_CODES.get(enrollment_type, enrollment_type),
        "Enrollment_Intensity_First_Term": record["enrollment_intensity"],
        "First_Gen": _yes_no(record["first_generation"]),
        "Number_of_Credits_Attempted_Yr_1": _number(record["credits_attempted_year_1"]),
        "Number_of_Credits_Earned_Yr_1": _number(record["credits_earned_year_1"]),
        "CompletedGatewayMathYear1": _gateway(record["completed_gateway_math_year_1"]),
        "CompletedGatewayEnglishYear1": _gateway(record["completed_gateway_english_year_1"]),
        "Retention": _flag(record["retained_next_year"]),
        "Persistence": _flag(record["persisted_next_year"]),
        "Time_to_Credential": _number(record["years_to_credential"]),
    }


def _choose_first_year_courses(record: dict[str, Any]) -> list[tuple[tuple[str, ...], bool]]:
    """Each first-year course and whether it was passed, matching the record's credits and gateways.

    A gateway course is taken only when a course's result can agree with the record's gateway
    result: a student who completed math has a passed math course, and one who didn't has a failed
    one, or none if every course was passed.
    """
    course_count = round(record["credits_attempted_year_1"] / CREDITS_PER_COURSE)
    passed_count = round(record["credits_earned_year_1"] / CREDITS_PER_COURSE)
    results = [True] * passed_count + [False] * (course_count - passed_count)

    courses: list[tuple[tuple[str, ...], bool]] = []
    for gateway, completed in (
        (MATH_GATEWAY, record["completed_gateway_math_year_1"]),
        (ENGLISH_GATEWAY, record["completed_gateway_english_year_1"]),
    ):
        if completed in results:
            results.remove(completed)
            courses.append((gateway, completed))
    courses += [
        (OTHER_COURSES[index % len(OTHER_COURSES)], passed) for index, passed in enumerate(results)
    ]
    return courses


# Courses a retained student takes the next fall.
NEXT_FALL_COURSE_COUNT = 2


def _terms_taken(record: dict[str, Any]) -> list[tuple[int, str]]:
    """The (academic year, term) a student takes courses in, from their own flags: the entry term;
    spring too for a fall starter who stays; and the next fall for one retained."""
    cohort_year, entry = record["cohort_year"], record["cohort_term"]
    stays = record["retained_next_year"]
    first_year = [(cohort_year, entry)] + (
        [(cohort_year, "Spring")] if entry == "Fall" and stays else []
    )
    return first_year + ([(cohort_year + 1, "Fall")] if stays else [])


def to_course_rows(record: dict[str, Any]) -> Iterator[dict[str, str]]:
    """One generated record as rows of the course file: its first-year courses spread over the
    first year's terms (so the year-1 totals still match), then the next fall's for one retained."""
    terms = _terms_taken(record)
    first_year = [term for term in terms if term[0] == record["cohort_year"]]
    first_year_courses = _choose_first_year_courses(record)
    courses = [
        (first_year[index % len(first_year)], course, passed)
        for index, (course, passed) in enumerate(first_year_courses)
    ]
    if len(terms) > len(first_year):
        results = [passed for _, passed in first_year_courses] or [True]
        courses += [
            (
                terms[-1],
                OTHER_COURSES[(len(first_year_courses) + index) % len(OTHER_COURSES)],
                results[index % len(results)],
            )
            for index in range(NEXT_FALL_COURSE_COUNT)
        ]
    shared = _shared_student_columns(record)
    for section, ((academic_year, term), course, passed) in enumerate(courses, start=1):
        yield _course_row(shared, academic_year, term, section, course, passed, record)


def _course_row(
    shared: dict[str, str],
    academic_year: int,
    term: str,
    section: int,
    course: tuple[str, ...],
    passed: bool,
    record: dict[str, Any],
) -> dict[str, str]:
    (begin_month, begin_day), (end_month, end_day), is_second_year = TERM_DATES[term]
    calendar_year = academic_year + 1 if is_second_year else academic_year
    prefix, number, name, cip, gateway = course
    return {
        **shared,
        "Academic_Year": _cohort_label(academic_year),
        "Academic_Term": term.upper(),
        "Course_Prefix": prefix,
        "Course_Number": number,
        "Section_ID": f"{8000 + section}",
        "Course_Name": name,
        "Course_CIP": cip,
        "Course_Type": "CU",
        "Math_or_English_Gateway": gateway,
        "Course_Begin_Date": f"{calendar_year}{begin_month:02}{begin_day:02}",
        "Course_End_Date": f"{calendar_year}{end_month:02}{end_day:02}",
        "Grade": PASSING_GRADE if passed else FAILING_GRADE,
        "Number_of_Credits_Attempted": f"{CREDITS_PER_COURSE}",
        "Number_of_Credits_Earned": f"{CREDITS_PER_COURSE if passed else 0}",
        "Delivery_Method": DELIVERY_METHOD_CODES[record["course_modality"]],
        "Enrolled_at_Other_Institution_s_": "N",
    }


def _write_file(
    path: Path, columns: list[str], raw_file: Path | None, rows: Iterable[dict[str, str]]
) -> None:
    with path.open("w", newline="", encoding="utf-8") as output:
        writer = csv.writer(output)
        writer.writerow(columns)
        if raw_file:
            with raw_file.open(newline="", encoding="utf-8") as raw:
                reader = csv.reader(raw)
                next(reader)
                writer.writerows(reader)
        writer.writerows([row.get(column, "") for column in columns] for row in rows)


def write_pdp_files(
    folder: Path = PDP_FILES_FOLDER, include_mock_college: bool = True
) -> tuple[Path, Path, dict[str, str]]:
    """Write the two files. Returns their paths, and each generated student's organization by id."""
    folder.mkdir(parents=True, exist_ok=True)
    manifest = json.loads(MANIFEST_FILE.read_text())["files"]
    records = generate_mock_ar_cohort_records()
    cohort_file, course_file = folder / COHORT_FILE_NAME, folder / COURSE_FILE_NAME
    _write_file(
        cohort_file,
        manifest["data/raw/pdp_cohort_data.csv"]["column_names"],
        RAW_COHORT_FILE if include_mock_college else None,
        (to_cohort_row(record) for record in records),
    )
    _write_file(
        course_file,
        manifest["data/raw/pdp_course_data.csv"]["column_names"],
        RAW_COURSE_FILE if include_mock_college else None,
        (row for record in records for row in to_course_rows(record)),
    )
    return cohort_file, course_file, {to_student_guid(r): r["organization"] for r in records}
