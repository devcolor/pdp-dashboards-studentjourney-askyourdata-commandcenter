import polars as pl
import pytest
from fastapi.testclient import TestClient
from polars.testing import assert_frame_equal
from sqlalchemy.ext.asyncio import AsyncSession

from app.mock_data.ar_cohort_file import generate_mock_ar_cohort_records
from app.schemas.dashboard import DASHBOARD_PAGES, DashboardFilters, DashboardName, ProgressPanel
from app.services.cohort_frames import DashboardFrames, load_cohort_frame, load_dashboard_frames
from app.services.dashboards import CREDIT_BANDS_TITLE, MOMENTUM_REACHED_TITLE, NAMED_RACE_GROUPS
from tests.database import with_session

DASHBOARD_NAMES = tuple(name.value for name in DashboardName)
# Those that pool every college when none is chosen. The orientation, class attendance and
# activities views refuse to instead, and test_orientation_view, test_attendance_view and
# test_activities_view cover it.
POOLING_DASHBOARD_NAMES = tuple(
    name
    for name in DASHBOARD_NAMES
    if name
    not in (
        DashboardName.STUDENT_JOURNEY_ORIENTATION,
        DashboardName.STUDENT_JOURNEY_ATTENDANCE,
        DashboardName.STUDENT_JOURNEY_ACTIVITIES,
    )
)


def _get_dashboard(client: TestClient, name: str, **filters: str) -> dict:
    response = client.get(f"/api/v1/dashboards/{name}", params=filters)
    assert response.status_code == 200
    return response.json()


@pytest.mark.usefixtures("normalized_tables")
@pytest.mark.parametrize("name", POOLING_DASHBOARD_NAMES)
def test_every_dashboard_has_stats_and_panels(
    client: TestClient, name: str, request: pytest.FixtureRequest
) -> None:
    if name == DashboardName.STUDENT_JOURNEY_TUTORING:
        request.getfixturevalue("tutoring_uploaded")
    dashboard = _get_dashboard(client, name)

    assert dashboard["student_count"] == len(generate_mock_ar_cohort_records())
    assert len(dashboard["stats"]) == 4
    assert all(stat["value"] != "—" for stat in dashboard["stats"])
    assert dashboard["panels"]


@pytest.mark.usefixtures("normalized_tables")
def test_filters_narrow_the_students_counted(client: TestClient) -> None:
    everyone = _get_dashboard(client, "student-support")["student_count"]
    example_b = _get_dashboard(client, "student-support", organization="EXAMPLE_B")["student_count"]
    example_a = _get_dashboard(client, "student-support", organization="EXAMPLE_A")["student_count"]
    example_b_women = _get_dashboard(
        client, "student-profile", organization="EXAMPLE_B", gender="Female"
    )

    assert example_b + example_a == everyone
    assert 0 < example_b_women["student_count"] < example_b
    gender = next(
        panel for panel in example_b_women["panels"] if panel["title"] == "Students by gender"
    )
    assert [item["label"] for item in gender["items"]] == ["Female"]


@pytest.mark.usefixtures("normalized_tables")
def test_student_profile_shows_credits_per_student(client: TestClient) -> None:
    records = [
        record
        for record in generate_mock_ar_cohort_records()
        if record["organization"] == "EXAMPLE_B"
    ]
    dashboard = _get_dashboard(client, "student-profile", organization="EXAMPLE_B")

    def average(column: str) -> float:
        values = [record[column] for record in records if record[column] is not None]
        return sum(values) / len(values)

    stat = next(stat for stat in dashboard["stats"] if "credits" in stat["label"])
    completed, attempted = average("credits_earned_year_1"), average("credits_attempted_year_1")
    assert stat["value"] == f"{completed:.1f} / {attempted:.1f}"
    assert stat["detail"].startswith(f"{completed / attempted * 100:.0f}% completed")
    bands = next(p for p in dashboard["panels"] if p["title"] == "Students by credits attempted")
    assert sum(item["student_count"] for item in bands["items"]) == len(records)


@pytest.mark.usefixtures("normalized_tables")
def test_filter_options_only_offer_what_a_college_has(client: TestClient) -> None:
    response = client.get("/api/v1/dashboards/filter-options", params={"organization": "EXAMPLE_B"})
    assert response.status_code == 200
    options = response.json()

    assert "organization" not in options
    assert set(options["gender"]) == {"Female", "Male"}
    assert set(options["cohort_term"]) == {"Fall", "Spring", "Summer"}
    assert set(options["first_generation"]) == {"true", "false"}
    assert "Asian" not in options["race_ethnicity"]
    assert "2022" in options["cohort_year"]


@pytest.mark.usefixtures("normalized_tables")
def test_trends_keep_every_cohort_year_when_one_is_chosen(client: TestClient) -> None:
    dashboard = _get_dashboard(client, "leadership", cohort_year="2022")
    trend = next(panel for panel in dashboard["panels"] if panel["kind"] == "trend")

    assert [row["cohort"] for row in trend["rows"]] == [str(year) for year in range(2020, 2026)]
    assert dashboard["student_count"] < _get_dashboard(client, "leadership")["student_count"]


@pytest.mark.usefixtures("normalized_tables")
@pytest.mark.parametrize("name", DASHBOARD_NAMES)
def test_every_pie_is_a_readable_whole(client: TestClient, name: str) -> None:
    for panel in _get_dashboard(client, name, organization="EXAMPLE_B")["panels"]:
        if panel["kind"] == "pie":
            assert sum(item["value"] for item in panel["items"]) == pytest.approx(100, abs=0.5)
            assert len(panel["items"]) <= 6


@pytest.mark.usefixtures("normalized_tables")
def test_a_pie_slice_keeps_its_colour_when_a_filter_empties_another(client: TestClient) -> None:
    def gender_pie(**filters: str) -> dict:
        panels = _get_dashboard(client, "student-profile", **filters)["panels"]
        pie = next(panel for panel in panels if panel["title"] == "Students by gender")
        return {item["label"]: item["slot"] for item in pie["items"]}

    assert gender_pie() == {"Female": 0, "Male": 1}
    assert gender_pie(gender="Male") == {"Male": 1}


@pytest.mark.usefixtures("normalized_tables")
def test_next_fall_pie_accounts_for_every_student_and_matches_the_stats(client: TestClient) -> None:
    dashboard = _get_dashboard(client, "leadership", organization="EXAMPLE_B")
    pie = next(panel for panel in dashboard["panels"] if panel["kind"] == "pie")
    retention = next(stat for stat in dashboard["stats"] if "staying here" in stat["detail"])

    assert pie["items"][0]["display"] == retention["value"]
    assert sum(item["student_count"] for item in pie["items"]) == dashboard["student_count"]


@pytest.mark.usefixtures("normalized_tables")
def test_student_groups_show_every_cut_against_all_students(client: TestClient) -> None:
    dashboard = _get_dashboard(client, "student-support", organization="EXAMPLE_B")
    panel = next(panel for panel in dashboard["panels"] if panel["kind"] == "grouped_bars")

    assert [group["label"] for group in panel["groups"]] == [
        "Enrollment type",
        "Gender",
        "First-gen status",
        "Course modality",
    ]
    assert panel["reference_display"] == dashboard["stats"][0]["value"]


@pytest.mark.usefixtures("normalized_tables")
def test_time_to_completion_counts_only_completers(client: TestClient) -> None:
    dashboard = _get_dashboard(client, "leadership-time-to-completion", organization="EXAMPLE_B")
    bands = next(panel for panel in dashboard["panels"] if panel["kind"] == "bars")

    assert sum(item["value"] for item in bands["items"]) == pytest.approx(100, abs=0.5)


@pytest.mark.usefixtures("normalized_tables")
def test_no_matching_students_shows_dashes_not_errors(client: TestClient) -> None:
    dashboard = _get_dashboard(client, "student-support", organization="NONE")

    assert dashboard["student_count"] == 0
    assert {stat["value"] for stat in dashboard["stats"]} == {"—"}


def test_unknown_dashboard_is_not_found(client: TestClient) -> None:
    assert client.get("/api/v1/dashboards/payroll").status_code == 404


def test_every_dashboard_is_on_one_page() -> None:
    names = [name for tabs in DASHBOARD_PAGES.values() for _, name in tabs]

    assert sorted(names) == sorted(DashboardName)


def test_mock_records_are_repeatable_and_hold_no_financial_aid_fields() -> None:
    records = generate_mock_ar_cohort_records()

    assert records == generate_mock_ar_cohort_records()
    assert {record["organization"] for record in records} == {"EXAMPLE_B", "EXAMPLE_A"}
    assert not [field for field in records[0] if "pell" in field or "aid" in field]


def test_generated_colleges_stay_small_and_retention_never_beats_persistence() -> None:
    from collections import Counter

    from app.mock_data.ar_cohort_file import MAX_STUDENTS_PER_ORGANIZATION

    records = generate_mock_ar_cohort_records()

    assert max(Counter(record["organization"] for record in records).values()) <= (
        MAX_STUDENTS_PER_ORGANIZATION
    )
    assert all(record["persisted_next_year"] for record in records if record["retained_next_year"])


@pytest.mark.usefixtures("normalized_tables")
def test_momentum_metrics_reached_and_completion_bands_each_add_up_to_100(
    client: TestClient,
) -> None:
    panels = _get_dashboard(client, "momentum-metrics")["panels"]
    shares_of_everyone = [
        panel for panel in panels if panel["title"] in (MOMENTUM_REACHED_TITLE, CREDIT_BANDS_TITLE)
    ]

    assert len(shares_of_everyone) == 2
    for panel in shares_of_everyone:
        assert sum(item["value"] for item in panel["items"]) == pytest.approx(100, abs=0.5)


@pytest.mark.usefixtures("normalized_tables")
def test_race_groups_match_how_the_ar_files_spell_them(client: TestClient) -> None:
    """A named group spelled differently from the files would fold its students into "Other"."""
    panels = _get_dashboard(client, "student-profile")["panels"]
    race = next(panel for panel in panels if panel["title"] == "Students by race and ethnicity")

    assert [item["label"] for item in race["items"]] == NAMED_RACE_GROUPS


@pytest.mark.usefixtures("normalized_tables")
def test_example_b_targets_appear_only_for_example_b(client: TestClient) -> None:
    def credit_trend_target(**filters: str) -> float | None:
        return _get_dashboard(client, "student-support", **filters)["panels"][0]["target"]

    assert credit_trend_target(organization="EXAMPLE_B") == 65
    assert credit_trend_target(organization="EXAMPLE_A") is None
    assert credit_trend_target() is None


@pytest.mark.usefixtures("normalized_tables")
def test_leadership_benchmarks_compare_one_organization_with_all(client: TestClient) -> None:
    progress = _get_dashboard(client, "leadership", organization="EXAMPLE_A")["panels"][0]

    assert progress["kind"] == "progress"
    assert all(item["benchmark"] is not None for item in progress["items"])
    assert _get_dashboard(client, "leadership")["panels"][0]["items"][0]["benchmark"] is None


@pytest.mark.usefixtures("normalized_tables")
def test_small_groups_are_flagged(client: TestClient) -> None:
    small = _get_dashboard(
        client,
        "student-support-credit-completion",
        organization="EXAMPLE_A",
        cohort_year="2022",
        gender="Male",
    )

    assert small["notes"]
    groups = small["panels"][-1]["groups"]
    assert any(item["small_group"] for group in groups for item in group["items"])


async def _three_reads(session: AsyncSession, filters: DashboardFilters) -> DashboardFrames:
    """The frames as `build_dashboard` read them before: one database read each."""
    return DashboardFrames(
        frame=await load_cohort_frame(session, filters),
        trend_frame=await load_cohort_frame(session, filters, ignore=frozenset({"cohort_year"})),
        benchmark_frame=(
            await load_cohort_frame(session, filters, ignore=frozenset({"organization"}))
            if filters.organization
            else None
        ),
    )


def _in_order(frame: pl.DataFrame | None) -> pl.DataFrame | None:
    """A database read has no set row order, so compare the rows sorted."""
    return None if frame is None else frame.sort(pl.all(), nulls_last=True)


@pytest.mark.usefixtures("normalized_tables")
@pytest.mark.parametrize(
    "filters",
    [
        DashboardFilters(),
        DashboardFilters(organization="EXAMPLE_B"),
        DashboardFilters(cohort_year=2022),
        DashboardFilters(organization="EXAMPLE_A", cohort_year=2022),
        DashboardFilters(organization="EXAMPLE_B", cohort_year=2022, gender="Female"),
    ],
    ids=["none", "college", "cohort-year", "both", "both-and-gender"],
)
def test_one_read_gives_every_dashboard_the_same_records(filters: DashboardFilters) -> None:
    async def both_ways(session: AsyncSession) -> tuple[DashboardFrames, DashboardFrames]:
        return await load_dashboard_frames(session, filters), await _three_reads(session, filters)

    one_read, three_reads = with_session(both_ways)

    assert one_read.frame.height > 0
    for split, expected in zip(one_read, three_reads, strict=True):
        if expected is None:
            assert split is None
        else:
            assert_frame_equal(_in_order(split), _in_order(expected))


@pytest.mark.usefixtures("normalized_tables", "tutoring_uploaded")
def test_tutoring_shows_every_group_however_small(client: TestClient) -> None:
    """Student Journey hides no small group: each age group's tutored and not-tutored shares show
    whenever the group has any such students, fewer than 10 included."""
    filters = DashboardFilters(organization="EXAMPLE_A", cohort_year=2024)
    frame = with_session(lambda session: load_cohort_frame(session, filters))
    dashboard = _get_dashboard(
        client, "student-journey-tutoring", organization="EXAMPLE_A", cohort_year="2024"
    )
    by_age = next(panel for panel in dashboard["panels"] if "age group" in panel["title"])

    sizes = []
    for row in by_age["rows"]:
        group = frame.filter(pl.col("age_group") == row["age_group"])
        for key, condition in (("tutored", True), ("not_tutored", False)):
            size = group.filter(pl.col("tutored_year_1") == condition).height
            sizes.append(size)
            if size:
                assert row[key] is not None, (row["age_group"], key, size)
    assert any(0 < size < 10 for size in sizes)  # the case that used to be blanked


@pytest.mark.usefixtures("normalized_tables", "tutoring_uploaded")
def test_tutoring_titles_describe_without_claiming_cause(client: TestClient) -> None:
    """Tutored students may differ in ways the data can't see, so no title says tutoring lifts,
    helps or improves anything: each asks how the groups compare, or what share. The bar charts come
    first."""
    dashboard = _get_dashboard(client, "student-journey-tutoring", organization="EXAMPLE_A")
    panels = dashboard["panels"]

    assert [panel["kind"] for panel in panels] == ["columns", "columns", "trend", "trend"]
    for title in (panel["title"] for panel in panels):
        assert not any(
            word in title.lower()
            for word in ("lift", "help", "improve", "effect", "impact", "because")
        ), title
        assert title.startswith(("How did", "How has", "What share")), title


def test_a_meter_panel_shows_its_target_line_unless_told_not_to() -> None:
    shown = ProgressPanel(title="Meters", items=[])
    hidden = ProgressPanel(title="Meters", items=[], show_target_line=False)

    assert shown.show_target_line is True
    assert shown.model_dump()["show_target_line"] is True
    assert hidden.model_dump()["show_target_line"] is False


# Trend points: each carries the students behind it, so a shared page can leave out
# the small ones.


@pytest.mark.usefixtures("normalized_tables", "tutoring_uploaded")
@pytest.mark.parametrize("name", POOLING_DASHBOARD_NAMES)
def test_every_trend_point_carries_the_students_behind_it(client: TestClient, name: str) -> None:
    filters = {"organization": "EXAMPLE_B"}
    dashboard = _get_dashboard(client, name, **filters)
    trends = [panel for panel in dashboard["panels"] if panel["kind"] == "trend"]
    if not trends:
        pytest.skip(f"{name} has no trend")
    for trend in trends:
        keys = [series["key"] for series in trend["series"]]
        assert len(trend["student_counts"]) == len(trend["rows"]), trend["title"]
        for row, counts in zip(trend["rows"], trend["student_counts"], strict=True):
            cohort = _get_dashboard(client, name, **filters, cohort_year=row["cohort"])
            assert sorted(counts) == sorted(keys), trend["title"]
            # Never more students than the cohort has, and none behind a point with no value.
            for key in keys:
                assert 0 <= counts[key] <= cohort["student_count"], (trend["title"], row)
                if counts[key] == 0:
                    assert row[key] is None, (trend["title"], row)


@pytest.mark.usefixtures("normalized_tables")
def test_a_share_of_every_student_rests_on_the_whole_cohort(client: TestClient) -> None:
    """Credit accumulation counts every student, so each point rests on its whole cohort, and the
    points together on everyone in the view."""
    filters = {"organization": "EXAMPLE_A"}
    everyone = _get_dashboard(client, "momentum-metrics", **filters)
    trend = next(panel for panel in everyone["panels"] if panel["kind"] == "trend")

    by_cohort = {
        row["cohort"]: counts["credit_accumulation"]
        for row, counts in zip(trend["rows"], trend["student_counts"], strict=True)
    }

    for cohort, count in by_cohort.items():
        assert (
            count
            == _get_dashboard(client, "momentum-metrics", **filters, cohort_year=cohort)[
                "student_count"
            ]
        )
    assert sum(by_cohort.values()) == everyone["student_count"]


@pytest.mark.usefixtures("normalized_tables")
def test_persistence_points_rest_on_the_students_the_gauges_count(client: TestClient) -> None:
    """Each cohort's persistence and retention points count the same students as Leadership's
    gauges do for that cohort: those whose next fall is known."""
    filters = {"organization": "EXAMPLE_B"}
    page = _get_dashboard(client, "leadership-persistence-retention", **filters)
    trend = next(panel for panel in page["panels"] if panel["kind"] == "trend")

    for row, counts in zip(trend["rows"], trend["student_counts"], strict=True):
        overview = _get_dashboard(client, "leadership", **filters, cohort_year=row["cohort"])
        gauges = {item["label"]: item["student_count"] for item in overview["panels"][0]["items"]}
        assert counts["persistence"] == gauges["Persistence"], row["cohort"]
        assert counts["retention"] == gauges["Retention"], row["cohort"]
