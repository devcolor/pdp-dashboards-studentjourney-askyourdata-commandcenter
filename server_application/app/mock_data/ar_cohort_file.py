"""A mock PDP AR cohort file: made-up students, shaped like the real file, for every dashboard.

Example Colleges A and B are shaped like two-year tribal and community colleges:
mostly part-time, many students older than 24, many re-admits, modest persistence and gateway math,
and a little over two years to a credential. Seeded, so every run produces the same rows. Each
organization has its own profile, so filtering by organization changes the numbers. No financial aid
or Pell fields. Never real data.
"""

import hashlib
import random
from dataclasses import dataclass
from typing import Any

COHORT_YEARS = range(2020, 2026)
# The latest year a credential could have been earned, for "years to credential".
LATEST_DATA_YEAR = 2026
RANDOM_SEED = 2026
# Each generated organization stays at or under this many students across all cohorts. Cohort sizes
# follow discovery: Example College A serves about 150–200 students, Example College B 500–600.
MAX_STUDENTS_PER_ORGANIZATION = 2_500

CREDITS_PER_COURSE = 3

# Shared by both community colleges; each profile nudges them.
ENTRY_TERM_WEIGHTS = {"Fall": 0.62, "Spring": 0.28, "Summer": 0.10}
ENROLLMENT_TYPE_WEIGHTS = {"First-Time": 0.55, "Transfer-In": 0.20, "Re-Admit": 0.25}
COURSE_MODALITY_WEIGHTS = {"On campus": 0.55, "Online": 0.30, "Hybrid": 0.15}
FIRST_GENERATION_SHARE = 0.62
# Starting rates before each student's lean: credits earned of attempted, enrolled anywhere the next
# fall, staying here of those, gateway math and English in year 1, earning a credential.
BASE_CREDIT_COMPLETION = 0.74
BASE_PERSISTENCE = 0.62
RETAINED_SHARE_OF_PERSISTERS = 0.82
BASE_GATEWAY_MATH = 0.38
BASE_GATEWAY_ENGLISH = 0.56
BASE_CREDENTIAL = 0.45


@dataclass(frozen=True)
class OrganizationProfile:
    code: str
    name: str
    students_per_cohort: int
    full_time_share: float
    older_student_share: float
    # Nudges every outcome up or down, so each organization's dashboards look like its own.
    outcome_lean: float
    race_ethnicity_weights: dict[str, float]


ORGANIZATION_PROFILES = (
    OrganizationProfile(
        code="EXAMPLE_B",
        name="Example College B",
        students_per_cohort=180,
        full_time_share=0.42,
        older_student_share=0.38,
        outcome_lean=0.03,
        race_ethnicity_weights={
            "American Indian or Alaska Native": 0.90,
            "Two or More Races": 0.04,
            "White": 0.03,
            "Hispanic or Latino": 0.02,
            "Black or African American": 0.01,
        },
    ),
    OrganizationProfile(
        code="EXAMPLE_A",
        name="Example College A",
        students_per_cohort=60,
        full_time_share=0.34,
        older_student_share=0.46,
        outcome_lean=-0.03,
        race_ethnicity_weights={
            "American Indian or Alaska Native": 0.82,
            "White": 0.09,
            "Two or More Races": 0.06,
            "Hispanic or Latino": 0.02,
            "Black or African American": 0.01,
        },
    ),
)


def _choose(generator: random.Random, weights: dict[str, float]) -> str:
    return generator.choices(list(weights), weights=list(weights.values()))[0]


def _clamp_probability(probability: float) -> float:
    return min(max(probability, 0.02), 0.98)


def build_student_key(organization: str, source_id: str) -> str:
    """A stable pseudonymous key. Real keys come from a keyed hash of the student ID."""
    digest = hashlib.sha256(f"{organization}:{source_id}".encode()).hexdigest()
    return f"mock-{digest[:24]}"


def _build_record(
    generator: random.Random, profile: OrganizationProfile, cohort_year: int, student_index: int
) -> dict[str, Any]:
    cohort_term = _choose(generator, ENTRY_TERM_WEIGHTS)
    enrollment_type = _choose(generator, ENROLLMENT_TYPE_WEIGHTS)
    is_full_time = generator.random() < profile.full_time_share
    gender = _choose(generator, {"Female": 0.64, "Male": 0.36})
    age_group = _choose(
        generator,
        {
            "20 and younger": (1 - profile.older_student_share) * 0.66,
            "21 to 24": (1 - profile.older_student_share) * 0.34,
            "Older than 24": profile.older_student_share,
        },
    )
    is_first_generation = generator.random() < FIRST_GENERATION_SHARE
    course_modality = _choose(generator, COURSE_MODALITY_WEIGHTS)

    # One shared lean per student: the same things that help credits help everything else.
    years_since_2020 = cohort_year - 2020
    lean = (
        profile.outcome_lean
        + 0.012 * years_since_2020
        + (0.03 if gender == "Female" else 0)
        - (0.03 if is_first_generation else 0)
        - (0.07 if course_modality == "Online" else 0)
        - (0.04 if enrollment_type == "Re-Admit" else 0)
        + (0.03 if age_group == "Older than 24" else 0)
        + (0.05 if is_full_time else -0.03)
        + generator.gauss(0, 0.05)
    )

    # Year 1 is a set of 3-credit courses, each passed or not, so many students pass every credit.
    course_count = max(1, round(generator.gauss(9 if is_full_time else 5, 1.3)))
    pass_rate = _clamp_probability(BASE_CREDIT_COMPLETION + lean + generator.gauss(0, 0.1))
    courses_passed = sum(generator.random() < pass_rate for _ in range(course_count))
    credits_attempted = CREDITS_PER_COURSE * course_count
    credits_earned = float(CREDITS_PER_COURSE * courses_passed)

    # Retention is a subset of persistence: a student retained here also persisted.
    persisted = generator.random() < _clamp_probability(BASE_PERSISTENCE + lean)
    retained = persisted and generator.random() < RETAINED_SHARE_OF_PERSISTERS

    years_to_credential = None
    if persisted and generator.random() < _clamp_probability(BASE_CREDENTIAL + lean):
        delay = abs(generator.gauss(0, 0.3))
        years = (
            1.8
            + (0.3 if not is_full_time else 0)
            - (0.2 if enrollment_type == "Transfer-In" else 0)
            + {"Fall": 0.0, "Spring": 0.1, "Summer": 0.2}[cohort_term]
            + delay
            # Some part-time students step away for a year on the way to a credential.
            + (1.0 if delay > 0.35 and not is_full_time else 0)
        )
        # A credential can't be earned after the latest year of data.
        if years <= LATEST_DATA_YEAR - cohort_year:
            years_to_credential = round(years, 1)

    return {
        "organization": profile.code,
        "student_key": build_student_key(profile.code, f"{cohort_year}:{student_index}"),
        # The college's own made-up student number, e.g. 2023004: the real ID a demo file holds.
        "student_number": f"{cohort_year}{student_index + 1:03d}",
        "cohort_year": cohort_year,
        "cohort_term": cohort_term,
        "enrollment_type": enrollment_type,
        "enrollment_intensity": "Full-Time" if is_full_time else "Part-Time",
        "gender": gender,
        "race_ethnicity": _choose(generator, profile.race_ethnicity_weights),
        "age_group": age_group,
        "first_generation": is_first_generation,
        "course_modality": course_modality,
        "credits_attempted_year_1": float(credits_attempted),
        "credits_earned_year_1": credits_earned,
        "completed_gateway_math_year_1": generator.random()
        < _clamp_probability(BASE_GATEWAY_MATH + lean),
        "completed_gateway_english_year_1": generator.random()
        < _clamp_probability(BASE_GATEWAY_ENGLISH + lean),
        "retained_next_year": retained,
        "persisted_next_year": persisted,
        "years_to_credential": years_to_credential,
    }


def generate_mock_ar_cohort_records() -> list[dict[str, Any]]:
    """Every organization's mock students, for every cohort year. Same rows on every run."""
    generator = random.Random(RANDOM_SEED)
    return [
        _build_record(generator, profile, cohort_year, student_index)
        for profile in ORGANIZATION_PROFILES
        for cohort_year in COHORT_YEARS
        for student_index in range(profile.students_per_cohort)
    ]
