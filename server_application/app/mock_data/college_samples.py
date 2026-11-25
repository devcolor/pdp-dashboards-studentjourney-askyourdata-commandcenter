"""Synthetic files for each college's own datasets, to upload by hand in Data Uploads.

`mise run api:college-samples` writes one CSV per dataset with a college prefix
(normalized-data-model/sources/example_a_*/ and example_b_*/) to data/colleges/<college>/samples/,
never committed. Unlike tutoring, the seed doesn't upload them: an analyst does, through Analyst
Workspace › Data Uploads, as a college would.

The students are the generated Example College A and Example College B students the seed loads, with
the same anonymized Student_GUIDs, so every row matches a PDP student. Some patterns are built in on
purpose, so the Student Journey has something to show; each dataset's source.yaml lists them. They
aren't evidence of anything.

Example College A also asked for an instructor evaluation, which is anonymous. It can't be joined
to a student, so it isn't a dataset here.

Class attendance and event attendance each draw from a random sequence of their own, so changing
either moves no other file's rows.
"""

import csv
import math
import random
import sys
import zlib
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

from app.mock_data.ar_cohort_file import generate_mock_ar_cohort_records
from app.mock_data.pdp_files import (
    FAILING_GRADE,
    TERM_DATES,
    _terms_taken,
    to_course_rows,
    to_student_guid,
)
from app.services.uploads.datasets import college_of, find_dataset
from app.services.uploads.filing import COLLEGES_FOLDER

RANDOM_SEED = 2026
TODAY = date(2026, 11, 9)  # nothing is dated after the day the samples were first made
EXAMPLE_A_INSTRUCTORS = 15

Row = dict[str, str]
Student = dict[str, Any]

# Values the generators draw from. Each dataset's source.yaml checks them.
# The orientation survey's "resources they use": Example College A's own needs-assessment list,
# without Barriers, which isn't one of the survey's options, until the college gives the
# survey's options.
EXAMPLE_A_ORIENTATION_RESOURCES = [
    "Elder support / family support",
    "Housing",
    "Childcare",
    "Mental health support",
    "Food",
    "Heat / energy",
    "Transportation",
    "Medical",
    "Grief / cultural support",
    "Trauma-informed care",
    "Technology needs",
]
EXAMPLE_A_COMMUNITY = ["Classmates", "Instructors", "Staff", "Elders", "Family", "Tribal community"]
EXAMPLE_A_CAMPUS_SPACES = ["Library", "Student lounge", "Wellness center", "Cultural spaces"]
EXAMPLE_A_WELLNESS_ACTIVITIES = [
    "Talking circle",
    "Drop-in visit",
    "Workshop",
    "Free store",
    "Referral",
]
EXAMPLE_A_WELLNESS_SUPPORTS = [
    "transportation",
    "housing",
    "talking_circles",
    "free_store",
    "gas_card",
]
EXAMPLE_B_GRAD_PLANS = ["Employed", "Continuing education", "Seeking work", "Military", "Other"]
EXAMPLE_B_ALUMNI_STATUS = [
    "Employed in field",
    "Employed outside field",
    "Continuing education",
    "Seeking work",
    "Other",
]
# How often a student says they need each kind of support, before age and part-time study.
NEED_RATES = {
    "elder_family_support": 0.25,
    "housing": 0.22,
    "barriers": 0.15,
    "childcare": 0.2,
    "mental_health_support": 0.2,
    "food": 0.3,
    "heat_energy": 0.25,
    "transportation": 0.4,
    "medical": 0.12,
    "grief_cultural_support": 0.15,
    "trauma_informed_care": 0.1,
    "technology": 0.3,
}
ACTIVITY_EVENTS = {
    "CAREER": ["Career panel", "Employer visit"],
    "SOCIAL": ["Welcome back social", "Family night", "Open mic"],
    "ATHLETIC": ["Intramural basketball", "Fun run", "Volleyball night"],
    "CLUB": ["Student senate meeting", "Culture club meeting", "STEM club meeting"],
    "OTHER": ["Campus clean-up", "Study night"],
}
CAREER_EVENTS = {
    "RESUME": ["Resume workshop", "Resume review drop-in"],
    "INTERVIEW": ["Mock interviews", "Interview skills workshop"],
    "CAREER FAIR": ["Fall career fair", "Spring career fair"],
    "OTHER": ["Job shadow orientation", "LinkedIn workshop"],
}
# Made-up answers to "Other thing you'd like to see", so the column isn't always empty.
_ORIENTATION_WISHES = [
    "More time to meet other new students.",
    "A walk through the online class system.",
    "Who to call about financial aid.",
    "A longer welcome from the elders.",
]


# ----------------------------------------------------------------------------------- helpers
def _academic_year(year: int) -> str:
    return f"{year}-{str(year + 1)[2:]}"


def _term_span(year: int, term: str) -> tuple[date, date]:
    (begin_month, begin_day), (end_month, end_day), second = TERM_DATES[term]
    calendar = year + 1 if second else year
    return date(calendar, begin_month, begin_day), date(calendar, end_month, end_day)


def _day_in(span: tuple[date, date], g: random.Random, low: float = 0.0, high: float = 1.0) -> date:
    start, end = span
    days = (end - start).days
    return start + timedelta(days=int(days * (low + (high - low) * g.random())))


def _poisson(g: random.Random, mean: float) -> int:
    limit, k, p = math.exp(-mean), 0, 1.0
    while True:
        p *= g.random()
        if p <= limit:
            return k
        k += 1


def _clamp(x: float, low: float, high: float) -> float:
    return max(low, min(high, x))


def _likert(g: random.Random, centre: float) -> str:
    return str(round(_clamp(centre + g.gauss(0, 0.8), 1, 5)))


def _score(value: float) -> str:
    return f"{_clamp(value, 1, 5):.2f}"


def _pick_some(g: random.Random, options: list[str], most: int = 3) -> str:
    return ";".join(g.sample(options, g.randint(1, min(most, len(options)))))


def _stable(text: str) -> int:
    """The same number for the same text in every run, unlike hash()."""
    return zlib.crc32(text.encode())


def _students() -> dict[str, list[Student]]:
    by_college = defaultdict(list)
    for record in generate_mock_ar_cohort_records():
        student = dict(record)
        student["guid"] = to_student_guid(record)
        student["terms"] = _terms_taken(record)
        student["courses"] = list(to_course_rows(record))
        by_college[record["organization"]].append(student)
    return by_college


# ------------------------------------------------------------------- Example College A
def _rating(g: random.Random) -> str:
    """A 1 to 10 rating centred near 7, or blank for a skipped question (about 3%)."""
    if g.random() < 0.03:
        return ""
    return str(round(_clamp(g.gauss(7, 2), 1, 10)))


def _orientation_survey(students: list[Student], g: random.Random) -> list[Row]:
    """One row per answering student, at the fall intake their cohort came in at. New cohorts are
    taken to come in only in fall, so spring and summer entrants have no row."""
    rows = []
    for student in students:
        if student["cohort_term"] != "Fall" or g.random() > 0.85:
            continue
        year = student["cohort_year"]
        # Built in on purpose: students who come back the next fall more often say they've met
        # their faculty advisor.
        met_advisor = g.random() < (0.85 if student["retained_next_year"] else 0.55)
        rows.append(
            {
                "Student_GUID": student["guid"],
                "academic_year": _academic_year(year),
                "academic_term": "FALL",
                "submitted_date": _day_in(_term_span(year, "Fall"), g, 0, 0.1).isoformat(),
                "orientation_experience": _rating(g),
                "information_valuable": _rating(g),
                "other_thing_to_see": g.choice(_ORIENTATION_WISHES) if g.random() < 0.4 else "",
                "resources_used": _pick_some(g, EXAMPLE_A_ORIENTATION_RESOURCES),
                "met_faculty_advisor": "Y" if met_advisor else "N",
            }
        )
    return rows


def _sense_of_belonging(students: list[Student], g: random.Random) -> list[Row]:
    rows = []
    for student in students:
        if g.random() > 0.6:
            continue
        terms = student["terms"]
        second_in_first_year = len(terms) > 1 and terms[1][0] == student["cohort_year"]
        year, term = terms[1] if second_in_first_year else terms[0]
        # Built in on purpose: retained students score about half a point higher.
        centre = 3.2 + (0.5 if student["retained_next_year"] else 0)
        rows.append(
            {
                "Student_GUID": student["guid"],
                "academic_year": _academic_year(year),
                "academic_term": term.upper(),
                "submitted_date": _day_in(_term_span(year, term), g, 0.6, 0.9).isoformat(),
                "community": _pick_some(g, EXAMPLE_A_COMMUNITY),
                **{f"single_choice_{n}": _likert(g, centre) for n in range(1, 6)},
                "multichoice_1": _pick_some(g, EXAMPLE_A_CAMPUS_SPACES, 2)
                if g.random() < 0.9
                else "None",
            }
        )
    return rows


def _needs_assessment(
    students: list[Student], g: random.Random
) -> tuple[list[Row], dict[str, dict[str, bool]]]:
    rows, needs_by_student = [], {}
    for student in students:
        if g.random() > 0.75:
            continue
        older = student["age_group"] == "Older than 24"
        part_time = student["enrollment_intensity"] == "Part-Time"
        needs = {}
        for need, rate in NEED_RATES.items():
            if need in ("childcare", "elder_family_support") and (older or part_time):
                rate *= 1.8
            needs[need] = g.random() < rate
        needs_by_student[student["guid"]] = needs
        span = _term_span(student["cohort_year"], student["cohort_term"])
        rows.append(
            {
                "Student_GUID": student["guid"],
                "academic_year": _academic_year(student["cohort_year"]),
                "academic_term": student["cohort_term"].upper(),
                "submitted_date": _day_in(span, g, 0, 0.15).isoformat(),
                **{f"need_{need}": "Y" if flag else "N" for need, flag in needs.items()},
            }
        )
    return rows, needs_by_student


def _wellness_center_visits(
    students: list[Student], needs_by_student: dict[str, dict[str, bool]], g: random.Random
) -> list[Row]:
    rows = []
    for student in students:
        needs = needs_by_student.get(student["guid"], {})
        # Students with more needs visit more often.
        mean_visits = 0.3 + 0.25 * sum(needs.values())
        for year, term in student["terms"]:
            span = _term_span(year, term)
            for _ in range(_poisson(g, mean_visits)):
                when = datetime.combine(_day_in(span, g), datetime.min.time()) + timedelta(
                    hours=g.randint(9, 16), minutes=g.choice([0, 15, 30, 45])
                )
                if when.date() > TODAY:
                    continue
                activity = g.choice(EXAMPLE_A_WELLNESS_ACTIVITIES)
                # Has and needs are separate: a student can have a support and still need it.
                has_housing = g.random() < 0.8
                needs_transport = needs.get("transportation", False) and g.random() < 0.6
                needs_gas = needs_transport and g.random() < 0.7
                circle = activity == "Talking circle"
                store = activity == "Free store"
                has = {
                    "transportation": g.random() < 0.5,
                    "housing": has_housing,
                    "talking_circles": circle,
                    "free_store": store,
                    "gas_card": needs_gas and g.random() < 0.85,
                }
                wants = {
                    "transportation": needs_transport,
                    # Built in on purpose: about a quarter who have housing still need it.
                    "housing": g.random() < 0.25
                    if has_housing
                    else needs.get("housing", False) or g.random() < 0.5,
                    "talking_circles": circle or g.random() < 0.1,
                    "free_store": store or (needs.get("food", False) and g.random() < 0.3),
                    "gas_card": needs_gas,
                }
                used = [
                    resource
                    for resource, on in [
                        ("Talking circle", circle),
                        ("Free store", store),
                        ("Gas card", has["gas_card"]),
                        ("Transportation", needs_transport and has["transportation"]),
                        ("Housing help", wants["housing"] and g.random() < 0.5),
                        ("Food", needs.get("food", False) and g.random() < 0.5),
                        ("Counseling referral", activity == "Referral"),
                    ]
                    if on
                ]
                rows.append(
                    {
                        "visit_id": f"EXA-WV-{len(rows) + 1:06d}",
                        "Student_GUID": student["guid"],
                        "visit_timestamp": when.strftime("%Y-%m-%dT%H:%M"),
                        "academic_year": _academic_year(year),
                        "academic_term": term.upper(),
                        **{
                            f"{side}_{support}": "Y" if flags[support] else "N"
                            for support in EXAMPLE_A_WELLNESS_SUPPORTS
                            for side, flags in (("has", has), ("needs", wants))
                        },
                        "gas_card_amount": g.choice(["30", "60"]) if has["gas_card"] else "",
                        "activity": activity,
                        "resources_used": ";".join(used),
                    }
                )
    return rows


# Class attendance tells a story, built in on purpose, not evidence of anything. Each class takes
# one of four shapes over its term: how the first third goes, then how the middle third goes, each
# good (at or above 80% of meetings) or poor. Grades come from the PDP files and can't move, so a
# class's shape is drawn from its grade, weighted so that across all classes:
#   - about one class in five starts poorly, and about 40% of those recover in the middle third;
#   - good-then-good classes pass about 90% of the time, good-then-poor about 40%, poor-then-good
#     (recovered) about 70%, and poor-then-poor about 20%.
# The two good-start shares are worked out from the PDP files' own pass rate, so the four add up.
# The last third follows the middle, except that a student who didn't pass has stopped coming.
_POOR_START_SHAPES = {("poor", "good"): (0.08, 0.70), ("poor", "poor"): (0.12, 0.20)}
_GOOD_START_PASS_RATES = {("good", "good"): 0.90, ("good", "poor"): 0.40}
_GOOD_THIRD = (0.93, 1.0)  # a good third's share of meetings Present, drawn per class
_POOR_THIRD = (0.15, 0.6)


def _attendance_shapes(pass_rate: float) -> dict[bool, dict[tuple[str, str], float]]:
    """For a passed and a not-passed class, how likely each shape is, given the share of classes
    passed. The poor-start shapes are fixed; the good-start ones take the rest of the classes, split
    so the overall pass rate comes out."""
    shares = {shape: share for shape, (share, _) in _POOR_START_SHAPES.items()}
    passes = {shape: rate for shape, (_, rate) in _POOR_START_SHAPES.items()}
    good_share = 1 - sum(shares.values())
    good_passed = pass_rate - sum(shares[shape] * passes[shape] for shape in shares)
    (stays, stays_rate), (falls, falls_rate) = _GOOD_START_PASS_RATES.items()
    shares[stays] = (good_passed - falls_rate * good_share) / (stays_rate - falls_rate)
    shares[falls] = good_share - shares[stays]
    passes |= _GOOD_START_PASS_RATES
    return {
        passed: {
            shape: share * (passes[shape] if passed else 1 - passes[shape])
            for shape, share in shares.items()
        }
        for passed in (True, False)
    }


def _third_rate(quality: str, g: random.Random) -> float:
    return g.uniform(*(_GOOD_THIRD if quality == "good" else _POOR_THIRD))


def _section(course: Row) -> tuple[str, str]:
    """A course row's shared class section, 01 or 02, and the section's instructor."""
    section = 1 + _stable(course["Student_GUID"] + course["Course_Prefix"]) % 2
    instructor = (
        1
        + _stable(f"{course['Course_Prefix']}{course['Course_Number']}-{section}")
        % EXAMPLE_A_INSTRUCTORS
    )
    return f"{section:02d}", f"EXA-I{instructor:03d}"


def _class_attendance(students: list[Student]) -> list[Row]:
    """One row per student, section and meeting, Present or Absent. Sections meet twice a week
    through the term, at most once a day, so meeting_number is always 1. Each class follows one of
    the four shapes above. Draws from its own random sequence."""
    g = random.Random(RANDOM_SEED + _stable("example_a_class_attendance"))
    courses = [course for student in students for course in student["courses"]]
    passed_share = sum(course["Grade"] != FAILING_GRADE for course in courses) / len(courses)
    shapes = _attendance_shapes(passed_share)
    attendance = []
    for course in courses:
        section, instructor = _section(course)
        term = course["Academic_Term"].title()
        year = int(course["Academic_Year"][:4])
        prefix, number = course["Course_Prefix"], course["Course_Number"]
        class_id = f"{prefix}{number}-{year}{term[:2].upper()}-{section}"
        start, end = _term_span(year, term)
        end = min(end, TODAY)
        days = (1, 3) if _stable(class_id) % 2 else (0, 2)
        meetings = [
            start + timedelta(d)
            for d in range((end - start).days + 1)
            if (start + timedelta(d)).weekday() in days
        ]
        passed = course["Grade"] != FAILING_GRADE
        weights = shapes[passed]
        first, middle = g.choices(list(weights), list(weights.values()))[0]
        rates = [
            _third_rate(first, g),
            _third_rate(middle, g),
            _third_rate(middle if passed else "poor", g),
        ]
        span = max((_term_span(year, term)[1] - start).days, 1)
        statuses = [
            (
                meeting,
                "Present"
                if g.random() < rates[min(3 * (meeting - start).days // span, 2)]
                else "Absent",
            )
            for meeting in meetings
        ]
        present_dates = [meeting for meeting, status in statuses if status == "Present"]
        last = max(present_dates).isoformat() if present_dates else ""
        for meeting, status in statuses:
            attendance.append(
                {
                    "Student_GUID": course["Student_GUID"],
                    "academic_year": _academic_year(year),
                    "academic_term": term.upper(),
                    "Course_Prefix": prefix,
                    "Course_Number": number,
                    "Section_ID": section,
                    "Instructor_ID": instructor,
                    "class_date": meeting.isoformat(),
                    "meeting_number": "1",
                    "attendance_status": status,
                    "last_date_of_attendance": last,
                }
            )
    return attendance


# -------------------------------------------------------------- Example College B
def _event_catalog(
    kinds: dict[str, list[str]],
    per_term: int,
    g: random.Random,
    terms: set[tuple[int, str]],
    summer: int | None = None,
) -> dict[tuple[int, str], list[tuple[str, date, str]]]:
    catalog = {}
    for year, term in sorted(terms):  # sorted: a set's order changes between runs
        span = _term_span(year, term)
        events = []
        for _ in range(per_term if term != "Summer" else summer or per_term // 3):
            kind = g.choice(list(kinds))
            events.append((g.choice(kinds[kind]), _day_in(span, g, 0.05, 0.95), kind))
        catalog[(year, term)] = sorted(set(events), key=lambda e: (e[1], e[0], e[2]))
    return catalog


# Activities in a student's first year tell a story, built in on purpose, not evidence of anything.
# Retention comes from the PDP files and can't move, so each student's count of first-year
# activities is drawn from their retention and their enrollment intensity, weighted so that across
# all students:
#   - about 80% attend one or more, rising from about 75% of the 2020 cohort to about 85% of 2025;
#   - retention runs about 38% with none, 52% with 1 or 2, 65% with 3 to 5 and 68% with 6 or more:
#     it rises, then levels off;
#   - full-time students take part more (about 85%, about 5 activities each when they do) than
#     part-time students (about 70%, about 3 each);
#   - students at a club are retained about 10 points more than students at none, students at an
#     athletic activity about 8 points less; social, career and other activities are about level.
# Each count band's retention is the lift below over the band of none; the none band's own
# retention is worked out from the PDP files' retention for each intensity and cohort, so the
# bands add up to it. Later years' activities are drawn as before, more for students who persist.
_ACTIVITY_BANDS = ((0, 0), (1, 2), (3, 5), (6, 9))  # lowest and highest count in each band
_BAND_SHARES = {  # each intensity's share of students in each band, before the cohort trend
    "Full-Time": (0.12, 0.16, 0.30, 0.42),
    "Part-Time": (0.27, 0.38, 0.29, 0.06),
}
_BAND_LIFTS = {  # each band's retention over the none band's, within an intensity
    "Full-Time": (0.0, 0.08, 0.22, 0.24),
    "Part-Time": (0.0, 0.16, 0.28, 0.32),
}
_NONE_TREND = (1.2, -0.1)  # the none band's share is scaled by 1.2, less 0.1 a cohort from 2020
# How likely a student is to choose each type, by whether they were retained, and how often they
# keep to one, two or three types. Students who aren't retained spread over more types, so that
# attending more events doesn't by itself lift every type.
_TYPE_LEANS = {
    True: {"CLUB": 1.3, "ATHLETIC": 0.9, "SOCIAL": 1.1, "CAREER": 1.1, "OTHER": 1.1},
    False: {"CLUB": 0.6, "ATHLETIC": 1.6, "SOCIAL": 1.0, "CAREER": 1.0, "OTHER": 1.0},
}
_TYPES_PER_STUDENT = {True: (0.7, 0.25, 0.05), False: (0.2, 0.4, 0.4)}
_SUMMER_ACTIVITIES = 10  # enough for a summer starter to reach the top band


def _first_year_bands(students: list[Student], g: random.Random) -> dict[str, tuple[int, int]]:
    """Each student's count band. Within an intensity and cohort the bands keep their shares, and
    their retention adds up to the PDP files' retention for those students. Bands are dealt out by
    quota within each intensity, cohort and retention, then shuffled, so the shares come out as
    planned rather than near it."""
    groups = defaultdict(list)
    for student in students:
        groups[(student["enrollment_intensity"], student["cohort_year"])].append(student)
    bands = {}
    for (intensity, year), group in sorted(groups.items()):
        none_share = _BAND_SHARES[intensity][0] * (_NONE_TREND[0] + _NONE_TREND[1] * (year - 2020))
        rest = _BAND_SHARES[intensity][1:]
        shares = [none_share] + [share * (1 - none_share) / sum(rest) for share in rest]
        lifts = _BAND_LIFTS[intensity]
        retained = sum(s["retained_next_year"] for s in group) / len(group)
        none_rate = retained - sum(share * lift for share, lift in zip(shares, lifts, strict=True))
        rates = [_clamp(none_rate + lift, 0.02, 0.98) for lift in lifts]
        for kept in (True, False):
            members = [s for s in group if s["retained_next_year"] == kept]
            weights = [
                share * (rate if kept else 1 - rate)
                for share, rate in zip(shares, rates, strict=True)
            ]
            dealt = _deal(_ACTIVITY_BANDS, weights, len(members))
            g.shuffle(dealt)
            bands |= {s["guid"]: band for s, band in zip(members, dealt, strict=True)}
    return bands


def _deal(options: tuple, weights: list[float], n: int) -> list:
    """n options in proportion to the weights, rounding by largest remainder."""
    exact = [n * w / sum(weights) for w in weights]
    counts = [int(x) for x in exact]
    by_remainder = sorted(range(len(exact)), key=lambda i: exact[i] - counts[i], reverse=True)
    for i in by_remainder[: n - sum(counts)]:
        counts[i] += 1
    return [option for option, count in zip(options, counts, strict=True) for _ in range(count)]


def _first_year_activities(
    events: list[tuple[int, str, tuple[str, date, str]]], count: int, kept: bool, g: random.Random
) -> list[tuple[int, str, tuple[str, date, str]]]:
    """`count` of the events, without repeats. A student keeps to one to three types however many
    events they attend; which types is a weighted draw by whether they were retained, and another
    type is added only if the chosen ones run out of events."""
    if count == 0:
        return []
    leans = _TYPE_LEANS[kept]
    offered = sorted({event[2][2] for event in events})
    keyed = sorted(offered, key=lambda kind: g.random() ** (1 / leans[kind]), reverse=True)
    kinds = min(g.choices((1, 2, 3), _TYPES_PER_STUDENT[kept])[0], count)
    while sum(event[2][2] in keyed[:kinds] for event in events) < count:
        kinds += 1
    chosen = [event for event in events if event[2][2] in keyed[:kinds]]
    return sorted(g.sample(chosen, count), key=lambda e: (e[2][1], e[2][0]))


# The event-attendance draws' own seed: the draws that plant the club and athletics story the tests
# check. A fixed number, so renaming the dataset doesn't reshuffle them.
_EVENT_ATTENDANCE_SEED = 2_886_558_043


def _event_attendance(
    students: list[Student],
) -> tuple[list[Row], dict[str, dict[int, int]], dict[str, int]]:
    """Activities and career prep, in one file: event_category tells them apart. First-year
    activities follow the story above; later years', students who persist attend more; career prep
    is mostly after the first term. Draws from its own random sequence."""
    g = random.Random(RANDOM_SEED + _EVENT_ATTENDANCE_SEED)
    terms = {term for student in students for term in student["terms"]}
    activities = _event_catalog(ACTIVITY_EVENTS, 15, g, terms, _SUMMER_ACTIVITIES)
    careers = _event_catalog(CAREER_EVENTS, 5, g, terms)
    bands = _first_year_bands(students, g)
    rows = []
    events_by_year = defaultdict(lambda: defaultdict(int))
    club_social = defaultdict(int)

    def attend(student: Student, year: int, term: str, event: tuple, category: str) -> None:
        name, day, kind = event
        rows.append(
            {
                "Student_GUID": student["guid"],
                "event_name": name,
                "event_date": day.isoformat(),
                "academic_year": _academic_year(year),
                "academic_term": term.upper(),
                "event_category": category,
                "event_type": kind,
            }
        )
        events_by_year[student["guid"]][year] += 1
        if category == "ACTIVITY":
            club_social[student["guid"]] += kind in ("CLUB", "SOCIAL")

    for student in students:
        first_year = student["cohort_year"]
        kept = student["retained_next_year"]
        offered = [
            (year, term, event)
            for year, term in student["terms"]
            if year == first_year
            for event in activities[(year, term)]
            if event[1] <= TODAY
        ]
        low, high = bands[student["guid"]]
        count = min(g.randint(low, high), len(offered))
        for year, term, event in _first_year_activities(offered, count, kept, g):
            attend(student, year, term, event, "ACTIVITY")
        p = 0.12 + (0.12 if student["persisted_next_year"] else 0)
        for year, term in student["terms"]:
            if year != first_year:
                for event in activities[(year, term)]:
                    if event[1] <= TODAY and g.random() < p:
                        attend(student, year, term, event, "ACTIVITY")
            later = year > first_year or term == "Spring"
            for event in careers[(year, term)]:
                if event[1] <= TODAY and g.random() < (0.3 if later else 0.05):
                    attend(student, year, term, event, "CAREER_PREP")
    return rows, events_by_year, club_social


def _belonging_survey(
    students: list[Student], club_social: dict[str, int], g: random.Random
) -> list[Row]:
    rows = []
    for student in students:
        if g.random() > 0.65:
            continue
        year, term = [t for t in student["terms"] if t[0] == student["cohort_year"]][-1]
        # Built in on purpose: students at more club and social events score higher on culture.
        events = club_social[student["guid"]]
        rows.append(
            {
                "Student_GUID": student["guid"],
                "academic_year": _academic_year(year),
                "academic_term": term.upper(),
                "submitted_date": _day_in(_term_span(year, term), g, 0.6, 0.9).isoformat(),
                "culture_score": _score(3.0 + 0.12 * events + g.gauss(0, 0.5)),
                "self_efficacy_mindset_score": _score(3.2 + 0.06 * events + g.gauss(0, 0.5)),
            }
        )
    return rows


def _mindset_survey(
    students: list[Student], events_by_year: dict[str, dict[int, int]], g: random.Random
) -> list[Row]:
    rows = []
    for student in students:
        for year in sorted({y for y, _ in student["terms"]}):
            taken = [t for y, t in student["terms"] if y == year]
            if "Fall" not in taken or g.random() > 0.7:
                continue
            pre = 3.0 + g.gauss(0, 0.5)
            fall = _term_span(year, "Fall")
            rows.append(
                {
                    "Student_GUID": student["guid"],
                    "academic_year": _academic_year(year),
                    "administration": "PRE",
                    "submitted_date": _day_in(fall, g, 0, 0.1).isoformat(),
                    "mindset_score": _score(pre),
                }
            )
            spring_end = _term_span(year, "Spring")[1]
            if "Spring" in taken and spring_end <= TODAY and g.random() < 0.8:
                # Built in on purpose: the gain grows with the events attended that year.
                gain = 0.04 * events_by_year[student["guid"]][year] + g.gauss(0, 0.25)
                submitted = spring_end - timedelta(g.randint(5, 20))
                rows.append(
                    {
                        "Student_GUID": student["guid"],
                        "academic_year": _academic_year(year),
                        "administration": "POST",
                        "submitted_date": submitted.isoformat(),
                        "mindset_score": _score(pre + gain),
                    }
                )
    return rows


def _grad_and_alumni_surveys(
    students: list[Student], g: random.Random
) -> tuple[list[Row], list[Row]]:
    grads, alumni = [], []
    for student in students:
        years = student["years_to_credential"]
        if years is None:
            continue
        grad_year = student["cohort_year"] + math.ceil(years) - 1
        submitted = date(grad_year + 1, 4, 1) + timedelta(g.randint(0, 40))
        if submitted > TODAY:
            continue
        centre = 3.8 + g.gauss(0, 0.3)
        if g.random() < 0.7:
            grads.append(
                {
                    "Student_GUID": student["guid"],
                    "graduation_year": _academic_year(grad_year),
                    "submitted_date": submitted.isoformat(),
                    **{f"likert_{n}": _likert(g, centre) for n in range(1, 6)},
                    "multichoice_1": g.choices(EXAMPLE_B_GRAD_PLANS, [5, 2, 2, 0.5, 0.5])[0],
                }
            )
        alumni_date = submitted + timedelta(365)
        if alumni_date <= TODAY and g.random() < 0.35:
            alumni.append(
                {
                    "response_id": f"EXB-AL-{len(alumni) + 1:05d}",
                    "Student_GUID": student["guid"],
                    "graduation_year": _academic_year(grad_year) if g.random() < 0.9 else "",
                    "submitted_date": alumni_date.isoformat(),
                    **{f"likert_{n}": _likert(g, centre) for n in range(1, 4)},
                    "multichoice_1": g.choices(EXAMPLE_B_ALUMNI_STATUS, [4, 2, 2, 1, 0.5])[0],
                }
            )
    return grads, alumni


# ------------------------------------------------------------------------------------ writing
def sample_rows() -> dict[str, list[Row]]:
    """Every college dataset's rows, by dataset. The same on every run."""
    g = random.Random(RANDOM_SEED)
    students = _students()
    example_a, example_b = students["EXAMPLE_A"], students["EXAMPLE_B"]
    # The order of the draws is fixed: changing it changes every file after it.
    needs, needs_by_student = _needs_assessment(example_a, g)
    attendance = _class_attendance(example_a)
    events, events_by_year, club_social = _event_attendance(example_b)
    grads, alumni = _grad_and_alumni_surveys(example_b, g)
    orientation = _orientation_survey(example_a, g)
    belonging = _sense_of_belonging(example_a, g)
    visits = _wellness_center_visits(example_a, needs_by_student, g)
    scores = _belonging_survey(example_b, club_social, g)
    mindset = _mindset_survey(example_b, events_by_year, g)
    return {
        "example_a_orientation_survey": orientation,
        "example_a_sense_of_belonging": belonging,
        "example_a_needs_assessment": needs,
        "example_a_wellness_center_visit": visits,
        "example_a_class_attendance": attendance,
        "example_b_event_attendance": events,
        "example_b_belonging_survey": scores,
        "example_b_mindset_survey": mindset,
        "example_b_grad_survey": grads,
        "example_b_alumni_survey": alumni,
    }


def sample_path(dataset: str, folder: Path | None = None) -> Path:
    """data/colleges/<college>/samples/<dataset>.csv, the college being the dataset's prefix."""
    college = college_of(dataset)
    if college is None:
        raise LookupError(f"{dataset} isn't one college's own dataset")
    return (folder or COLLEGES_FOLDER) / college / "samples" / f"{dataset}.csv"


def write_samples(folder: Path | None = None) -> dict[str, Path]:
    """Write every college dataset's sample, columns in its source.yaml's order. Returns where."""
    written = {}
    for dataset, rows in sample_rows().items():
        spec = find_dataset(dataset)
        if spec is None:
            raise LookupError(f"No source.yaml for {dataset} in normalized-data-model/sources/")
        target = sample_path(dataset, folder)
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=[column.name for column in spec.columns])
            writer.writeheader()
            writer.writerows(rows)
        written[dataset] = target
    return written


def main() -> int:
    for dataset, path in write_samples().items():
        rows = sum(1 for _ in path.open(encoding="utf-8")) - 1
        print(f"{dataset:28} {rows:>7,} rows  {path.relative_to(COLLEGES_FOLDER.parent.parent)}")
    print("Upload each in Analyst Workspace › Data Uploads, choosing the dataset's college.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
