"""Askme What-If: the math against published examples, the catalog's levers, and the endpoint."""

import pytest
from fastapi.testclient import TestClient

from app.core.access import AiFeature, Role
from app.core.config import settings
from app.services import chart_catalog as catalog
from app.services.what_if_math import Comparison, Group, wilson
from tests.database import fetch_mappings
from tests.people import sign_in_as

needs_postgresql = pytest.mark.skipif(
    settings.database_engine != "postgresql", reason="Askme What-If runs its SQL on PostgreSQL."
)

# 80 students completed gateway math and 58 came back; 120 didn't and 58 came back.
EXAMPLE = Comparison(did=Group(80, 58), didnt=Group(120, 58))


def test_wilson_matches_newcombes_published_example() -> None:
    """Newcombe (1998), Statistics in Medicine 17: 81 of 263 → 0.2553 to 0.3662."""
    low, high = wilson(Group(263, 81))
    assert (round(low, 4), round(high, 4)) == (0.2553, 0.3662)


def test_the_gap_range_matches_newcombes_published_example() -> None:
    """Newcombe (1998), Statistics in Medicine 17, method 10: 56/70 vs 48/80 → 0.0524 to 0.3339."""
    gap = Comparison(did=Group(70, 56), didnt=Group(80, 48)).gap
    assert (round(gap.value, 4), round(gap.low, 4), round(gap.high, 4)) == (0.2, 0.0524, 0.3339)


def test_a_gap_is_clear_only_when_its_range_stays_on_one_side_of_0() -> None:
    assert Comparison(did=Group(70, 56), didnt=Group(80, 48)).gap.clear  # 0.05 to 0.33
    assert not Comparison(did=Group(20, 8), didnt=Group(40, 19)).gap.clear  # -0.31 to 0.18
    assert Comparison(did=Group(80, 20), didnt=Group(80, 60)).gap.clear  # clearly below 0


def test_moving_students_adds_their_share_of_the_gap() -> None:
    assert EXAMPLE.rate == pytest.approx(0.58)
    assert EXAMPLE.shift(0).value == pytest.approx(0.58)
    # 20 of 200 students move, so a tenth of the 24-point gap: 58% → about 60.4%.
    estimate = EXAMPLE.shift(20)
    assert estimate.value == pytest.approx(0.58 + 0.1 * (58 / 80 - 58 / 120))
    assert estimate.low < estimate.value < estimate.high
    # Everyone moved: the "did" group's rate.
    assert EXAMPLE.shift(120).value == pytest.approx(58 / 80)


def test_only_students_in_the_other_group_can_move() -> None:
    with pytest.raises(ValueError, match="Between 0 and 120"):
        EXAMPLE.shift(121)
    with pytest.raises(ValueError):
        EXAMPLE.shift(-1)


def test_students_needed_reaches_the_target_and_no_further() -> None:
    needed = EXAMPLE.students_needed(0.65)
    assert needed is not None
    assert EXAMPLE.shift(needed).value >= 0.65 > EXAMPLE.shift(needed - 1).value
    assert EXAMPLE.students_needed(0.5) == 0, "already there"
    assert EXAMPLE.students_needed(0.8) is None, "past the 'did' group's own rate"


def test_a_lever_with_no_gap_or_a_negative_one_cant_raise_the_rate() -> None:
    assert Comparison(Group(50, 25), Group(50, 25)).students_needed(0.6) is None
    assert Comparison(Group(50, 10), Group(50, 40)).students_needed(0.6) is None


def test_rates_of_0_and_1_keep_their_ranges_inside_0_to_1() -> None:
    estimate = Comparison(Group(30, 30), Group(30, 0)).shift(30)
    assert 0 <= estimate.low <= estimate.value <= estimate.high <= 1


def test_levers_are_only_what_a_college_can_change() -> None:
    levers = {g.id for g in catalog.GROUPINGS.values() if g.lever}
    assert levers == {
        "enrollment_intensity",
        "tutored",
        "gateway_math_year_1",
        "gateway_english_year_1",
        "credits_12_year_1",
    }
    assert not levers & {"gender", "race_ethnicity", "age_group", "first_generation"}


def _measure(client: TestClient, **fields) -> tuple[int, dict]:
    body = {"college": "EXAMPLE_B", "outcome": "retention", "lever": "gateway_math_year_1"} | fields
    response = client.post("/api/v1/askme-with-ai/what-if/measure", json=body)
    return response.status_code, response.json()


def test_askme_with_ai_opens_it_for_those_who_see_student_overview(
    anonymous_client: TestClient,
) -> None:
    client = anonymous_client
    assert client.get("/api/v1/askme-with-ai/what-if/options").status_code == 401
    # Leadership sees Student Overview, but its role doesn't come with Askme with AI.
    sign_in_as(client, Role.LEADERSHIP, email="leader@college.edu")
    assert client.get("/api/v1/askme-with-ai/what-if/options").status_code == 403
    sign_in_as(client, Role.LEADERSHIP, email="given@college.edu", given=(AiFeature.ASKME_WITH_AI,))
    assert client.get("/api/v1/askme-with-ai/what-if/options").status_code == 200


def test_the_options_come_from_the_catalog(analyst_client: TestClient) -> None:
    options = analyst_client.get("/api/v1/askme-with-ai/what-if/options").json()
    assert {o["id"] for o in options["outcomes"]} == {"retention", "persistence"}
    assert {lever["id"]: lever["group"] for lever in options["levers"]}["tutored"] == "Tutored"
    plans = {lever["id"]: lever["plans"] for lever in options["levers"]}
    assert plans["tutored"] == "tutoring sessions" and plans["gateway_math_year_1"] is None
    assert options["min_group_size"] == catalog.MIN_GROUP_SIZE


@pytest.mark.parametrize(
    ("fields", "message"),
    [
        ({"outcome": "students"}, "isn't an outcome"),
        ({"lever": "gender"}, "isn't a lever"),
        ({"lever": "nope"}, "isn't a lever"),
    ],
)
def test_only_catalog_outcomes_and_levers_are_measured(
    analyst_client: TestClient, fields: dict, message: str
) -> None:
    if settings.database_engine != "postgresql":
        pytest.skip("The endpoint answers 501 off PostgreSQL.")
    status, body = _measure(analyst_client, **fields)
    assert status == 400
    assert message in str(body)


@needs_postgresql
@pytest.mark.usefixtures("normalized_tables")
@pytest.mark.parametrize(
    "lever", ["gateway_math_year_1", "gateway_english_year_1", "credits_12_year_1"]
)
def test_a_pdp_lever_measures_the_latest_cohort_and_logs_it(
    analyst_client: TestClient, lever: str
) -> None:
    status, answer = _measure(analyst_client, lever=lever, students=5, target=0.99)

    assert status == 200, answer
    assert answer["cohort_year"] == max(answer["cohort_years"])
    for group in (answer["did"], answer["didnt"]):
        assert group["students"] >= catalog.MIN_GROUP_SIZE
    everyone = answer["did"]["students"] + answer["didnt"]["students"]
    reached = answer["did"]["reached"] + answer["didnt"]["reached"]
    assert answer["rate"] == pytest.approx(reached / everyone)
    assert answer["estimate"]["value"] == pytest.approx(
        answer["rate"] + 5 * answer["per_student"]["value"]
    )
    assert "SELECT" in answer["sql"] and answer["measured_ms"] >= 0
    assert answer["plan"] is None  # Askme Planner counts only levers whose work the data says

    logged = fetch_mappings(
        "SELECT organization, details FROM activity_log WHERE action = 'what_if.measured' "
        "ORDER BY occurred_at DESC LIMIT 1"
    )[0]
    assert logged["organization"] == "EXAMPLE_B"
    assert logged["details"]["lever"] == lever
    assert logged["details"]["did"]["students"] == answer["did"]["students"]


@needs_postgresql
@pytest.mark.usefixtures("normalized_tables", "tutoring_uploaded")
def test_askme_planner_measures_the_work_each_tutored_student_took(
    analyst_client: TestClient,
) -> None:
    status, answer = _measure(analyst_client, lever="tutored", cohorts=3)

    assert status == 200, answer
    plan = answer["plan"]
    assert (plan["unit"], plan["each"]) == ("tutoring sessions", "sessions each")
    assert plan["students"] >= catalog.MIN_GROUP_SIZE
    assert plan["per_student"] > 0 and "tutoring_participation" in plan["sql"]


@needs_postgresql
@pytest.mark.usefixtures("normalized_tables")
def test_an_earlier_cohort_can_be_measured_and_an_unmeasured_one_is_refused(
    analyst_client: TestClient,
) -> None:
    _, latest = _measure(analyst_client)
    if len(latest["cohort_years"]) > 1:
        earlier = latest["cohort_years"][0]
        status, answer = _measure(analyst_client, cohort_year=earlier)
        assert status == 200 and answer["cohort_year"] == earlier
    status, body = _measure(analyst_client, cohort_year=1900)
    assert status == 400 and "1900" in str(body)


@needs_postgresql
@pytest.mark.usefixtures("normalized_tables")
def test_combining_cohorts_adds_up_each_cohorts_students(analyst_client: TestClient) -> None:
    _, latest = _measure(analyst_client)
    last_two = latest["cohort_years"][-2:]
    singles = [_measure(analyst_client, cohort_year=year)[1] for year in last_two]

    status, combined = _measure(analyst_client, cohorts=2)

    assert status == 200, combined
    assert (combined["first_cohort_year"], combined["cohort_year"]) == tuple(last_two)
    for group in ("did", "didnt"):
        assert combined[group]["students"] == sum(one[group]["students"] for one in singles)
        assert combined[group]["reached"] == sum(one[group]["reached"] for one in singles)
    # More students, so a narrower range.
    width = lambda answer: answer["gap"]["high"] - answer["gap"]["low"]  # noqa: E731
    assert width(combined) < width(singles[-1])


@needs_postgresql
@pytest.mark.usefixtures("normalized_tables")
def test_more_students_than_the_other_group_has_is_refused(analyst_client: TestClient) -> None:
    _, answer = _measure(analyst_client)
    status, body = _measure(analyst_client, students=answer["didnt"]["students"] + 1)
    assert status == 400 and "students can move" in str(body)


def test_each_lever_is_compared_with_a_group_its_grouping_writes() -> None:
    for grouping in catalog.GROUPINGS.values():
        if grouping.lever and grouping.value.startswith("CASE"):
            assert f"'{grouping.lever.group}'" in grouping.value, grouping.id
            assert f"'{grouping.lever.versus}'" in grouping.value, grouping.id


def _insight_draft(client: TestClient, **fields) -> tuple[int, dict]:
    body = {"outcome": "retention", "lever": "gateway_math_year_1"} | fields
    response = client.post("/api/v1/askme-with-ai/what-if/insight-draft", json=body)
    return response.status_code, response.json()


def test_a_draft_is_only_for_catalog_outcomes_and_levers(analyst_client: TestClient) -> None:
    status, body = _insight_draft(analyst_client, lever="gender")
    assert status == 400 and "isn't a lever" in str(body)


@needs_postgresql
@pytest.mark.usefixtures("normalized_tables")
@pytest.mark.parametrize(
    "lever",
    ["enrollment_intensity", "gateway_math_year_1", "gateway_english_year_1", "credits_12_year_1"],
)
def test_a_what_if_drafts_a_student_insight_of_its_gap_with_every_bullet_filled(
    analyst_client: TestClient, lever: str
) -> None:
    status, body = _insight_draft(analyst_client, lever=lever)

    assert status == 200, body
    draft = body["insight_draft"]
    assert draft["category"] == "Retention & Persistence"
    assert draft["source"] == "analyst"
    chart = draft["definition"]["chart"]
    assert (chart["measures"], chart["across"], chart["split_by"]) == (
        ["retention"],
        "cohort_year",
        lever,
    )
    # Askme Analyst's rule, so Askme finds it by its words: the outcome's, then the lever's.
    keywords = draft["definition"]["keywords"]
    assert 3 <= len(keywords) <= 8 and len(set(keywords)) == len(keywords)
    assert keywords[0] == "retention"
    preview = analyst_client.post(
        "/api/v1/insights/preview", json={"definition": draft["definition"], "college": "EXAMPLE_B"}
    )
    assert preview.status_code == 200, preview.text
    written = preview.json()["written_bullets"]
    assert len(written) == 3
    assert all(bullet["text"] and not bullet["problem"] for bullet in written), written
