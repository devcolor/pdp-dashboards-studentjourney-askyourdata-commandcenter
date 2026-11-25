"""Student Journey's "Activities": Example College B's first-year activities joined to PDP
retention."""

import csv
import io
from collections import Counter
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.mock_data.cohort_records import INSTITUTION_IDS
from app.mock_data.college_samples import write_samples
from app.services.activity_settings import activity_settings
from app.services.uploads import filing
from tests.database import execute, fetch_mappings

DASHBOARD = "/api/v1/dashboards/student-journey-activities"
UPLOADS = "/api/v1/uploads"


@pytest.fixture
def client(analyst_client: TestClient) -> TestClient:
    """Uploading takes an Analyst's sign-in, so every request here comes from one."""
    return analyst_client


DATASET = "example_b_event_attendance"
HEADER = [
    "Student_GUID",
    "event_name",
    "event_date",
    "academic_year",
    "academic_term",
    "event_category",
    "event_type",
]
METERS = "First-year activity participation and retention"
BANDS = "by the number of activities"
TYPES = "Which types of activities"
TYPE_RETENTION = "attended each type of activity"
TREND = "changed across cohorts"


@pytest.fixture
def colleges_folder(tmp_path, monkeypatch):
    """Uploads land in a temporary folder, never in the repository's data/colleges/."""
    monkeypatch.setattr(filing, "COLLEGES_FOLDER", tmp_path / "data" / "colleges")


@pytest.fixture(scope="module")
def sample(tmp_path_factory) -> Path:
    return write_samples(tmp_path_factory.mktemp("samples") / "colleges")[DATASET]


@pytest.fixture(scope="module")
def students(normalized_tables) -> list[dict]:
    """Example College B's students in PDP: each one's cohort year and retention, a row per
    cohort."""
    return fetch_mappings(
        "SELECT m.student_id, CAST(substr(m.cohort, 1, 4) AS INTEGER) AS cohort_year, "
        "m.retention FROM cohort_membership m JOIN student s ON s.student_id = m.student_id "
        f"WHERE s.institution_id = {INSTITUTION_IDS['EXAMPLE_B']} ORDER BY m.student_id"
    )


def _upload(client: TestClient, content: bytes) -> None:
    report = client.post(
        UPLOADS,
        data={"college": "example_b", "dataset": DATASET},
        files={"file": ("activities.csv", content, "text/csv")},
    ).json()
    assert report["passed"] and report["loaded"], report["errors"]


def _dashboard(client: TestClient, **filters: str) -> dict:
    response = client.get(DASHBOARD, params={"organization": "EXAMPLE_B", **filters})
    assert response.status_code == 200, response.json()
    return response.json()


def _panel(dashboard: dict, words: str) -> dict:
    return next(panel for panel in dashboard["panels"] if words in panel["title"])


def _rows(panel: dict) -> dict[str, dict]:
    """A chart's columns or points by their label."""
    return {row[panel["x_key"]]: row for row in panel["rows"]}


def _meter(dashboard: dict, label: str) -> dict:
    return next(item for item in _panel(dashboard, METERS)["items"] if item["label"] == label)


def _event(
    student_id: str,
    year: int,
    category: str = "ACTIVITY",
    kind: str = "CLUB",
    name: str = "Test event",
    day: int = 15,
) -> list[str]:
    """One event in the fall of the academic year starting in `year`."""
    return [
        student_id,
        name,
        f"{year}-10-{day:02d}",
        f"{year}-{(year + 1) % 100:02d}",
        "FALL",
        category,
        kind,
    ]


def _csv(rows: list[list[str]]) -> bytes:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(HEADER)
    writer.writerows(rows)
    return buffer.getvalue().encode()


def _sample_rows(sample: Path) -> list[list[str]]:
    return list(csv.reader(io.StringIO(sample.read_text())))[1:]


def _quiet_student(sample: Path, students: list[dict]) -> dict:
    """A student in one cohort before the latest, with no first-year activity in the sample."""
    rows = _sample_rows(sample)
    first_year = {(row[0], int(row[3][:4])) for row in rows if row[5] == "ACTIVITY"}
    cohorts = Counter(student["student_id"] for student in students)
    return next(
        s
        for s in students
        if cohorts[s["student_id"]] == 1
        and s["cohort_year"] < 2025
        and (s["student_id"], s["cohort_year"]) not in first_year
    )


def _numbers(dashboard: dict) -> tuple:
    return dashboard["student_count"], dashboard["panels"], dashboard["notes"]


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
        "Upload example_b_event_attendance in Analyst Workspace › Data Uploads"
        in panel["empty_message"]
        for panel in dashboard["panels"]
    )
    assert dashboard["notes"] == []


@pytest.mark.usefixtures("normalized_tables", "colleges_folder")
def test_example_college_a_is_told_this_view_is_example_college_b(
    client: TestClient, sample: Path
) -> None:
    _upload(client, sample.read_bytes())

    dashboard = _dashboard(client, organization="EXAMPLE_A")

    assert dashboard["student_count"] > 0
    assert all(not panel.get("rows", panel.get("items")) for panel in dashboard["panels"])
    assert all(
        "Choose Example College B" in panel["empty_message"] for panel in dashboard["panels"]
    )
    assert dashboard["notes"] == []


# --- The page's shape


@pytest.mark.usefixtures("normalized_tables", "colleges_folder")
def test_no_tiles_then_four_meters_three_column_charts_and_lines_without_captions_or_targets(
    client: TestClient, sample: Path
) -> None:
    _upload(client, sample.read_bytes())

    dashboard = _dashboard(client)

    assert dashboard["stats"] == []
    panels = dashboard["panels"]
    assert [panel["kind"] for panel in panels] == [
        "progress",
        "columns",
        "columns",
        "columns",
        "trend",
    ]
    assert [panel["wide"] for panel in panels] == [True, True, False, False, True]
    assert [panel["title"] for panel in panels[1:]] == [
        "How did retention compare by the number of activities students attended in their first"
        " year?",
        "Which types of activities did first-year students attend?",
        "How did retention compare for students who attended each type of activity?",
        "How has first-year activity participation changed across cohorts?",
    ]
    meters = panels[0]
    assert meters["show_target_line"] is False
    assert [item["label"] for item in meters["items"]] == [
        "Attended at least one activity",
        "Attended 3 or more activities",
        "Retention, students who attended",
        "Retention, students who did not attend",
    ]
    assert all(item["target"] is None for item in meters["items"])
    assert all(panel["caption"] is None for panel in panels)
    settings = activity_settings()
    assert list(_rows(_panel(dashboard, BANDS))) == settings.band_labels
    types = list(settings.type_labels.values())
    assert list(_rows(_panel(dashboard, TYPES))) == types
    assert list(_rows(_panel(dashboard, TYPE_RETENTION))) == types
    assert all(panel["detail_key"] == "detail" for panel in panels[1:4])


@pytest.mark.usefixtures("normalized_tables", "colleges_folder")
def test_the_lines_show_every_cohort_whichever_cohort_year_is_chosen(
    client: TestClient, sample: Path, students: list[dict]
) -> None:
    _upload(client, sample.read_bytes())

    lines = _rows(_panel(_dashboard(client, cohort_year="2023"), TREND))

    assert list(lines) == [str(year) for year in sorted({s["cohort_year"] for s in students})]


# --- Who and what is counted


@pytest.mark.usefixtures("normalized_tables", "colleges_folder")
def test_a_career_prep_row_changes_nothing(
    client: TestClient, sample: Path, students: list[dict]
) -> None:
    rows = _sample_rows(sample)
    quiet = _quiet_student(sample, students)
    _upload(client, sample.read_bytes())
    before = _numbers(_dashboard(client))

    career_prep = _event(quiet["student_id"], quiet["cohort_year"], "CAREER_PREP", "RESUME")
    _upload(client, _csv([*rows, career_prep]))
    with_career_prep = _numbers(_dashboard(client))
    _upload(client, _csv([*rows, _event(quiet["student_id"], quiet["cohort_year"])]))
    with_an_activity = _numbers(_dashboard(client))

    assert with_career_prep == before
    assert with_an_activity != before  # the same row as an activity does count


@pytest.mark.usefixtures("normalized_tables", "colleges_folder")
def test_an_activity_after_the_first_year_changes_nothing(
    client: TestClient, sample: Path, students: list[dict]
) -> None:
    rows = _sample_rows(sample)
    quiet = _quiet_student(sample, students)
    _upload(client, sample.read_bytes())
    before = _numbers(_dashboard(client))

    _upload(client, _csv([*rows, _event(quiet["student_id"], quiet["cohort_year"] + 1)]))

    assert _numbers(_dashboard(client)) == before


@pytest.mark.usefixtures("normalized_tables", "colleges_folder")
@pytest.mark.parametrize("cohort_year", [None, "2023"])
def test_the_bands_add_up_to_the_cohort_students_with_none_included(
    client: TestClient, sample: Path, cohort_year: str | None
) -> None:
    _upload(client, sample.read_bytes())

    dashboard = _dashboard(client, **({"cohort_year": cohort_year} if cohort_year else {}))

    bands = _rows(_panel(dashboard, BANDS))
    assert sum(row["students"] for row in bands.values()) == dashboard["student_count"]
    assert bands["None"]["students"] > 0
    assert bands["None"]["detail"] == f"{int(bands['None']['students'])} students"


@pytest.mark.usefixtures("normalized_tables", "colleges_folder")
def test_type_shares_are_of_students_and_can_add_up_past_100(
    client: TestClient, sample: Path, students: list[dict]
) -> None:
    student = students[0]
    year = student["cohort_year"]
    _upload(
        client,
        _csv(
            [
                _event(student["student_id"], year, kind="CLUB", name="Club one"),
                _event(student["student_id"], year, kind="CLUB", name="Club two"),
                _event(student["student_id"], year, kind="SOCIAL", name="Social one"),
            ]
        ),
    )

    dashboard = _dashboard(client, cohort_year=str(year))

    types = _rows(_panel(dashboard, TYPES))
    assert types["Clubs"]["detail"] == "1 student"  # two club events, one student
    assert types["Social"]["detail"] == "1 student"
    assert types["Clubs"]["attended"] == round(100 / dashboard["student_count"])
    assert _rows(_panel(dashboard, BANDS))["3–5"]["students"] == 1  # three events in all

    _upload(client, sample.read_bytes())
    whole = _dashboard(client)
    shares = sum(row["attended"] for row in _panel(whole, TYPES)["rows"])
    assert shares > 100
    assert shares > _meter(whole, "Attended at least one activity")["value"]


@pytest.mark.usefixtures("normalized_tables", "colleges_folder")
def test_the_enrollment_intensity_filter_narrows_who_is_counted(
    client: TestClient, sample: Path
) -> None:
    _upload(client, sample.read_bytes())

    everyone = _dashboard(client)["student_count"]
    full_time = _dashboard(client, enrollment_intensity="Full-Time")
    part_time = _dashboard(client, enrollment_intensity="Part-Time")

    assert 0 < full_time["student_count"] < everyone
    assert full_time["student_count"] + part_time["student_count"] == everyone
    bands = _rows(_panel(full_time, BANDS))
    assert sum(row["students"] for row in bands.values()) == full_time["student_count"]


@pytest.mark.usefixtures("normalized_tables", "colleges_folder")
def test_a_group_of_three_shows_with_its_count(client: TestClient, students: list[dict]) -> None:
    year = 2021
    retained = [s for s in students if s["cohort_year"] == year and s["retention"]][:3]
    _upload(client, _csv([_event(s["student_id"], year) for s in retained]))

    dashboard = _dashboard(client, cohort_year=str(year))

    band = _rows(_panel(dashboard, BANDS))["1–2"]
    assert band["detail"] == "3 students"
    assert band["retained"] == 100
    clubs = _rows(_panel(dashboard, TYPE_RETENTION))["Clubs"]
    assert clubs["at"] == 100
    assert clubs["detail"].startswith("3 students attended")


@pytest.mark.usefixtures("normalized_tables", "colleges_folder")
def test_activity_rows_for_students_not_in_pdp_are_named_above_the_charts(
    client: TestClient, sample: Path
) -> None:
    rows = _sample_rows(sample)
    _upload(client, _csv([*rows, _event("F" * 32, 2023)]))

    notes = _dashboard(client)["notes"]

    assert any(
        note.startswith("1 activity row is for students not in Example College B's PDP records")
        for note in notes
    ), notes


@pytest.mark.usefixtures("normalized_tables", "colleges_folder")
def test_a_column_that_does_not_draw_is_explained_above_the_charts(
    client: TestClient, students: list[dict]
) -> None:
    student = next(s for s in students if s["cohort_year"] == 2021)
    _upload(client, _csv([_event(student["student_id"], 2021, kind="CLUB")]))

    notes = _dashboard(client, cohort_year="2021")["notes"]

    assert any(
        "the number of activities" in note
        and "3–5; 6+" in note
        and "no student in these filters is in that group" in note
        for note in notes
    ), notes
    assert any(
        TYPES in note and "Athletics" in note and "no student in these filters attended one" in note
        for note in notes
    ), notes


@pytest.mark.usefixtures("normalized_tables", "colleges_folder")
def test_no_student_id_event_name_or_date_leaves_the_server(
    client: TestClient, sample: Path
) -> None:
    _upload(client, sample.read_bytes())
    rows = list(csv.DictReader(io.StringIO(sample.read_text())))

    bodies = [
        client.get(DASHBOARD, params={"organization": "EXAMPLE_B", **filters}).text
        for filters in ({}, {"cohort_year": "2023"}, {"enrollment_intensity": "Part-Time"})
    ]

    for body in bodies:
        assert "event_name" not in body and "event_date" not in body
        for row in rows:
            assert row["Student_GUID"] not in body
            assert row["event_name"] not in body
            assert row["event_date"] not in body


@pytest.mark.usefixtures("normalized_tables", "colleges_folder")
def test_retention_not_known_yet_is_left_blank_not_counted_as_not_retained(
    client: TestClient, sample: Path
) -> None:
    _upload(client, sample.read_bytes())
    # The PDP rows are shared by every test: note the cohort's retention, and put it back after.
    before = fetch_mappings(
        "SELECT student_id, retention FROM cohort_membership WHERE cohort = '2025-26'"
    )
    try:
        execute("UPDATE cohort_membership SET retention = NULL WHERE cohort = '2025-26'")
        latest = _dashboard(client, cohort_year="2025")
    finally:
        for value in (True, False):
            ids = ", ".join(f"'{row['student_id']}'" for row in before if row["retention"] is value)
            if ids:
                execute(
                    f"UPDATE cohort_membership SET retention = {str(value).upper()} "
                    f"WHERE cohort = '2025-26' AND student_id IN ({ids})"
                )

    assert latest["student_count"] > 0
    assert all(row["retained"] is None for row in _panel(latest, BANDS)["rows"])
    assert all(
        row["at"] is None and row["not_at"] is None
        for row in _panel(latest, TYPE_RETENTION)["rows"]
    )
    assert _meter(latest, "Retention, students who attended")["display"] == "—"
    assert _meter(latest, "Attended at least one activity")["display"] != "—"
    assert any("not known yet" in note for note in latest["notes"]), latest["notes"]


# --- The sample's story, through the view


@pytest.mark.usefixtures("normalized_tables", "colleges_folder")
def test_planted_about_80_percent_take_part_in_a_first_year_activity(
    client: TestClient, sample: Path
) -> None:
    """Built in on purpose in the sample, to check the join: not a finding."""
    _upload(client, sample.read_bytes())

    dashboard = _dashboard(client)

    assert _meter(dashboard, "Attended at least one activity")["value"] == pytest.approx(80, abs=3)
    retained_any = _meter(dashboard, "Retention, students who attended")["value"]
    assert retained_any > _meter(dashboard, "Retention, students who did not attend")["value"] + 10


@pytest.mark.usefixtures("normalized_tables", "colleges_folder")
def test_planted_retention_rises_with_first_year_activities_then_levels_off(
    client: TestClient, sample: Path
) -> None:
    """Built in on purpose in the sample, to check the join: not a finding."""
    _upload(client, sample.read_bytes())

    rates = [row["retained"] for row in _panel(_dashboard(client), BANDS)["rows"]]

    rises = [later - earlier for earlier, later in zip(rates, rates[1:], strict=False)]
    assert rises[0] > 8 and rises[1] > 8
    assert -2 <= rises[2] < 5  # levels off after 3 to 5


@pytest.mark.usefixtures("normalized_tables", "colleges_folder")
def test_planted_clubs_go_with_more_retention_and_athletics_alone_with_less(
    client: TestClient, sample: Path
) -> None:
    """Built in on purpose in the sample, to check the join: not a finding."""
    _upload(client, sample.read_bytes())

    types = _rows(_panel(_dashboard(client), TYPE_RETENTION))

    gaps = {label: row["at"] - row["not_at"] for label, row in types.items()}
    assert gaps["Clubs"] >= 5
    assert gaps["Athletics"] <= -5
    # No other kind is far from students at none of it, above or below.
    assert all(abs(gaps[label]) < 5 for label in ("Social", "Career", "Other"))
