"""Example College B's event attendance: the story the sample's first-year activities tell, and the
belonging and mindset patterns drawn from those rows. The story is built in on purpose; these tests
check the generator plants it, not that it's true of any college."""

from collections import defaultdict

import pytest

from app.mock_data.college_samples import _students, sample_rows

DATASET = "example_b_event_attendance"
TYPES = ("CLUB", "ATHLETIC", "SOCIAL", "CAREER", "OTHER")


def _slope(points: list[tuple[float, float]]) -> float:
    """The least-squares slope of y on x."""
    mean_x = sum(x for x, _ in points) / len(points)
    mean_y = sum(y for _, y in points) / len(points)
    covariance = sum((x - mean_x) * (y - mean_y) for x, y in points)
    return covariance / sum((x - mean_x) ** 2 for x, _ in points)


def _retained(group: list[dict]) -> float:
    return sum(student["retained"] for student in group) / len(group)


@pytest.fixture(scope="module")
def samples() -> dict[str, list[dict[str, str]]]:
    return sample_rows()


@pytest.fixture(scope="module")
def students(samples) -> list[dict]:
    """Each Example College B student: cohort, intensity, retention, and their first-year
    activities' types, one per activity attended."""
    found = {
        student["guid"]: {
            "cohort": student["cohort_year"],
            "intensity": student["enrollment_intensity"],
            "retained": student["retained_next_year"],
            "types": [],
        }
        for student in _students()["EXAMPLE_B"]
    }
    for row in samples[DATASET]:
        student = found[row["Student_GUID"]]
        first_year = int(row["academic_year"][:4]) == student["cohort"]
        if row["event_category"] == "ACTIVITY" and first_year:
            student["types"].append(row["event_type"])
    return list(found.values())


def test_the_sample_repeats_no_student_event_and_date(samples) -> None:
    keys = [(r["Student_GUID"], r["event_name"], r["event_date"]) for r in samples[DATASET]]

    assert len(keys) == len(set(keys))


def test_planted_about_80_percent_attend_a_first_year_activity(students) -> None:
    share = sum(bool(s["types"]) for s in students) / len(students)

    assert share == pytest.approx(0.80, abs=0.03)


def test_planted_retention_rises_with_first_year_activities_then_levels_off(students) -> None:
    bands = [(0, 0), (1, 2), (3, 5), (6, 99)]
    rates = [
        _retained([s for s in students if low <= len(s["types"]) <= high]) for low, high in bands
    ]

    for rate, target in zip(rates, (0.35, 0.50, 0.62, 0.66), strict=True):
        assert rate == pytest.approx(target, abs=0.05)
    rises = [later - earlier for earlier, later in zip(rates, rates[1:], strict=False)]
    assert rises[0] > 0.08 and rises[1] > 0.08
    assert 0 <= rises[2] < 0.05  # levels off after 3 to 5


def test_planted_clubs_go_with_more_retention_and_athletics_with_less(students) -> None:
    def lift(kind: str) -> float:
        at = [s for s in students if kind in s["types"]]
        return _retained(at) - _retained([s for s in students if kind not in s["types"]])

    lifts = {kind: lift(kind) for kind in TYPES}

    assert lifts["CLUB"] == pytest.approx(0.10, abs=0.03)
    assert lifts["ATHLETIC"] == pytest.approx(-0.08, abs=0.03)
    for kind in ("SOCIAL", "CAREER", "OTHER"):
        assert lifts[kind] == pytest.approx(0, abs=0.03)
    assert [kind for kind, value in lifts.items() if value < 0 and abs(value) > 0.03] == [
        "ATHLETIC"
    ]


def test_planted_participation_rises_from_the_2020_cohort_to_2025(students) -> None:
    def share(year: int) -> float:
        cohort = [s for s in students if s["cohort"] == year]
        return sum(bool(s["types"]) for s in cohort) / len(cohort)

    shares = [share(year) for year in range(2020, 2026)]

    assert shares[0] == pytest.approx(0.75, abs=0.03)
    assert shares[-1] == pytest.approx(0.85, abs=0.03)
    assert shares == sorted(shares)


def test_planted_full_time_students_take_part_more_and_attend_more(students) -> None:
    def summary(intensity: str) -> tuple[float, float]:
        group = [s for s in students if s["intensity"] == intensity]
        some = [len(s["types"]) for s in group if s["types"]]
        return len(some) / len(group), sum(some) / len(some)

    full_share, full_count = summary("Full-Time")
    part_share, part_count = summary("Part-Time")

    assert full_share == pytest.approx(0.86, abs=0.04)
    assert part_share == pytest.approx(0.72, abs=0.04)
    assert full_count == pytest.approx(5, abs=0.5)
    assert part_count == pytest.approx(3, abs=0.5)


def test_planted_culture_score_still_rises_with_club_and_social_events(samples) -> None:
    club_social = defaultdict(int)
    for row in samples[DATASET]:
        if row["event_category"] == "ACTIVITY" and row["event_type"] in ("CLUB", "SOCIAL"):
            club_social[row["Student_GUID"]] += 1
    points = [
        (club_social[row["Student_GUID"]], float(row["culture_score"]))
        for row in samples["example_b_belonging_survey"]
    ]

    assert _slope(points) == pytest.approx(0.12, abs=0.04)


def test_planted_mindset_gain_still_rises_with_events_that_year(samples) -> None:
    events = defaultdict(int)
    for row in samples[DATASET]:
        events[(row["Student_GUID"], row["academic_year"])] += 1
    scores = defaultdict(dict)
    for row in samples["example_b_mindset_survey"]:
        key = (row["Student_GUID"], row["academic_year"])
        scores[key][row["administration"]] = float(row["mindset_score"])
    points = [
        (events[key], given["POST"] - given["PRE"])
        for key, given in scores.items()
        if "POST" in given
    ]

    assert _slope(points) == pytest.approx(0.04, abs=0.015)
