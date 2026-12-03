"""A synthetic tutoring participation file for each college's students, uploaded by the seed.

`mise run api:seed` makes one per college from the students it just loaded and sends each through
the same upload path a college's own file takes (app/services/uploads/), as if each had uploaded
its own. In production each college runs its own instance and only ever has its own file.
"""

import csv
import io
import random
from collections import defaultdict
from dataclasses import dataclass

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.mock_data.cohort_records import ORGANIZATION_CODES
from app.services.activity import Actor
from app.services.uploads.datasets import find_college, find_dataset
from app.services.uploads.ingest import ingest

RANDOM_SEED = 2026
DATASET = "tutoring_participation"
# Who uploads these files, so they're told apart from people's uploads in both logs.
SEED_UPLOADER = Actor(id=None, label="seed")


@dataclass(frozen=True)
class TutoringProfile:
    """How tutoring looks at one simulated college, so each college's numbers differ a little.

    share: students tutored in year 1 in the college's first cohort; growth: added per later cohort.
    lift: how much likelier a student who completed a gateway course is to have been tutored, per
    course completed, in the first cohort; lift_growth: added each later cohort, as the program
    matures. This builds a link between tutoring and gateway completion into the sample on purpose,
    growing over time, so the Student Journey's tutoring charts have a pattern to show.
    """

    share: float
    growth: float
    lift: float
    lift_growth: float


PROFILES = {
    "MOCK": TutoringProfile(share=0.22, growth=0.02, lift=0.35, lift_growth=0.20),
    "EXAMPLE_B": TutoringProfile(share=0.18, growth=0.03, lift=0.40, lift_growth=0.25),
    "EXAMPLE_A": TutoringProfile(share=0.24, growth=0.02, lift=0.25, lift_growth=0.30),
}
MAX_SHARE = 0.9
# Share of tutored students who come back in year 2: rows the year-1 question must leave out.
YEAR_2_SHARE = 0.20
# Share of extra rows whose ID matches nobody, so the match rate is below 100%.
UNMATCHED_SHARE = 0.01
# C completed. D (did not), NA (did not attempt) and blanks count as not completed.
COMPLETED = "C"
PROGRAMS = ["Math Lab", "Writing Center", "Peer Tutoring"]
TERMS = ["FALL", "SPRING", "SUMMER"]
COLUMNS = ["Student_GUID", "academic_year", "academic_term", "program_name", "sessions_attended"]


def next_academic_year(year: str) -> str:
    """The academic year after one written like 2023-24."""
    start = int(year[:4]) + 1
    return f"{start}-{str(start + 1)[2:]}"


def _row(generator: random.Random, student_id: str, year: str) -> dict[str, str]:
    return {
        "Student_GUID": student_id,
        "academic_year": year,
        "academic_term": generator.choice(TERMS),
        "program_name": generator.choice(PROGRAMS),
        "sessions_attended": str(generator.randint(1, 12)),
    }


def tutored_chances(
    profile: TutoringProfile, cohort_index: int, completed_counts: list[int]
) -> list[float]:
    """Each student's chance of being tutored in one cohort, from their gateway courses completed.

    The chances average to the cohort's share, so the share and the link can be tuned apart.
    """
    share = profile.share + profile.growth * cohort_index
    lift = profile.lift + profile.lift_growth * cohort_index
    weights = [1 + lift * completed for completed in completed_counts]
    average = sum(weights) / len(weights)
    return [min(MAX_SHARE, share * weight / average) for weight in weights]


async def build_samples(session: AsyncSession) -> dict[str, bytes]:
    """Each college's tutoring file as CSV, by organization code, from the students loaded."""
    generator = random.Random(RANDOM_SEED)
    # Ordered, so the same seed picks the same students on every run.
    result = await session.execute(
        text(
            "SELECT cm.student_id, cm.cohort, s.institution_id, "
            "CAST(cm.completed_gateway_math_year1 = :completed AS INTEGER) "
            "+ CAST(cm.completed_gateway_english_year1 = :completed AS INTEGER) "
            "FROM cohort_membership cm JOIN student s ON s.student_id = cm.student_id "
            "ORDER BY cm.student_id, cm.cohort"
        ),
        {"completed": COMPLETED},
    )
    cohort_rows = [
        (student_id, cohort, ORGANIZATION_CODES[institution_id], completed or 0)
        for student_id, cohort, institution_id, completed in result
    ]

    # Each college's students by cohort, with how many gateway courses each completed.
    cohorts: dict[str, dict[str, list[tuple[str, int]]]] = defaultdict(lambda: defaultdict(list))
    for student_id, cohort, college, completed in cohort_rows:
        cohorts[college][cohort].append((student_id, completed))

    rows: dict[str, list[dict[str, str]]] = defaultdict(list)
    for college in sorted(cohorts):
        for cohort_index, cohort in enumerate(sorted(cohorts[college])):
            students = cohorts[college][cohort]
            chances = tutored_chances(
                PROFILES[college], cohort_index, [completed for _, completed in students]
            )
            for (student_id, _), chance in zip(students, chances, strict=True):
                if generator.random() >= chance:
                    continue
                rows[college].append(_row(generator, student_id, cohort))
                if generator.random() < YEAR_2_SHARE:
                    rows[college].append(_row(generator, student_id, next_academic_year(cohort)))

    total = sum(len(college_rows) for college_rows in rows.values())
    for _ in range(round(total * UNMATCHED_SHARE)):
        _, cohort, college, _ = generator.choice(cohort_rows)
        rows[college].append(_row(generator, f"{generator.getrandbits(128):032X}", cohort))
    return {college: _as_csv(college_rows) for college, college_rows in rows.items()}


def _as_csv(rows: list[dict[str, str]]) -> bytes:
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=COLUMNS)
    writer.writeheader()
    writer.writerows(rows)
    return buffer.getvalue().encode("utf-8")


async def upload_samples(session: AsyncSession) -> list[str]:
    """Make each college's sample and upload it, as the college would. Says what happened."""
    dataset = find_dataset(DATASET)
    if dataset is None:
        return [f"No {DATASET} source.yaml in normalized-data-model/sources/: nothing uploaded."]
    messages = []
    for code, content in sorted((await build_samples(session)).items()):
        college = find_college(code.lower())
        if college is None:
            continue
        report = await ingest(
            session, college, dataset, f"sample {DATASET}.csv", content, SEED_UPLOADER
        )
        outcome = (
            f"loaded {report.loaded_rows:,} rows"
            if report.loaded
            else f"didn't load: {report.errors[0].message}. {report.errors[0].fix}"
        )
        messages.append(f"{college.name} {DATASET} sample: {outcome}.")
    return messages
