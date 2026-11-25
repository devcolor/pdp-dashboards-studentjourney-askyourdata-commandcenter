"""Student Journey's "Orientation experience": the orientation survey joined to PDP by student."""

import csv
import io
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.mock_data.college_samples import _students, write_samples
from app.services.uploads import filing
from tests.database import execute, fetch_mappings

DASHBOARD = "/api/v1/dashboards/student-journey-orientation"
UPLOADS = "/api/v1/uploads"


@pytest.fixture
def client(analyst_client: TestClient) -> TestClient:
    """Uploading takes an Analyst's sign-in, so every request here comes from one."""
    return analyst_client


DATASET = "example_a_orientation_survey"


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
        files={"file": ("orientation.csv", content, "text/csv")},
    ).json()
    assert report["passed"] and report["loaded"], report["errors"]


def _dashboard(client: TestClient, **filters: str) -> dict:
    response = client.get(DASHBOARD, params={"organization": "EXAMPLE_A", **filters})
    assert response.status_code == 200, response.json()
    return response.json()


def _panel(dashboard: dict, words: str) -> dict:
    return next(panel for panel in dashboard["panels"] if words in panel["title"])


def _rows(panel: dict) -> dict[str, dict]:
    """A chart's rows by what's along its axis: a cohort, a band or a resource."""
    return {row[panel["x_key"]]: row for row in panel["rows"]}


def _stat(dashboard: dict, label: str) -> dict:
    return next(stat for stat in dashboard["stats"] if stat["label"] == label)


def _fall_entrants(cohort_year: int | None = None) -> list[dict]:
    return [
        s
        for s in _students()["EXAMPLE_A"]
        if s["cohort_term"] == "Fall" and cohort_year in (None, s["cohort_year"])
    ]


ADVISOR_RETENTION = "met their advisor come back"
RATINGS = "How do students rate orientation"
RATING_RETENTION = "rate orientation higher"
RESOURCES = "resources"
ANSWERING = "answer the survey"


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

    assert all(not panel.get("rows", panel.get("items")) for panel in dashboard["panels"])
    assert all(
        "Upload example_a_orientation_survey" in panel["empty_message"]
        for panel in dashboard["panels"]
    )
    assert [stat["value"] for stat in dashboard["stats"][1:]] == ["—", "—", "—"]


@pytest.mark.usefixtures("normalized_tables", "colleges_folder")
def test_another_college_is_told_this_view_is_example_college_as(
    client: TestClient, sample: Path
) -> None:
    _upload(client, sample.read_bytes())

    dashboard = _dashboard(client, organization="EXAMPLE_B")

    assert all(not panel.get("rows", panel.get("items")) for panel in dashboard["panels"])
    assert "Choose Example College A" in dashboard["panels"][0]["empty_message"]
    assert [stat["value"] for stat in dashboard["stats"]] == ["—", "—", "—", "—"]


@pytest.mark.usefixtures("normalized_tables", "colleges_folder")
def test_four_tiles_then_five_charts_with_no_gender_split(client: TestClient, sample: Path) -> None:
    _upload(client, sample.read_bytes())

    dashboard = _dashboard(client)

    assert len(dashboard["stats"]) == 4
    assert [panel["kind"] for panel in dashboard["panels"]] == [
        "trend",
        "columns",
        "columns",
        "bars",
        "trend",
    ]
    assert ADVISOR_RETENTION in dashboard["panels"][0]["title"]
    assert "Female" not in str(dashboard["panels"])


@pytest.mark.usefixtures("normalized_tables", "colleges_folder")
def test_every_fall_entrant_is_counted_once_and_spring_and_summer_not_at_all(
    client: TestClient, sample: Path
) -> None:
    _upload(client, sample.read_bytes())
    answered = len(sample.read_text().splitlines()) - 1

    dashboard = _dashboard(client)

    assert dashboard["student_count"] == len(_fall_entrants())
    tile = _stat(dashboard, "Answered the survey")
    assert tile["detail"] == f"{answered} of {len(_fall_entrants())} fall entrants"


@pytest.mark.usefixtures("normalized_tables", "colleges_folder")
def test_a_mistyped_survey_term_still_counts_in_the_students_cohort(
    client: TestClient, sample: Path
) -> None:
    rows = list(csv.DictReader(io.StringIO(sample.read_text())))
    rows[0]["academic_term"] = "SPRING"
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
    _upload(client, buffer.getvalue().encode())

    tile = _stat(_dashboard(client), "Answered the survey")

    assert tile["detail"].startswith(f"{len(rows)} of {len(_fall_entrants())}")


@pytest.mark.usefixtures("normalized_tables", "colleges_folder")
def test_planted_saying_yes_to_the_advisor_question_lines_up_with_coming_back(
    client: TestClient, sample: Path
) -> None:
    """Built in on purpose in the sample, to check the join: not a finding."""
    _upload(client, sample.read_bytes())

    panel = _panel(_dashboard(client), ADVISOR_RETENTION)

    assert [series["key"] for series in panel["series"]] == ["say_yes", "say_no"]
    gaps = [
        row["say_yes"] - row["say_no"]
        for row in panel["rows"]
        if row["say_yes"] is not None and row["say_no"] is not None
    ]
    assert sum(gaps) / len(gaps) > 15


@pytest.mark.usefixtures("normalized_tables", "colleges_folder")
def test_the_lines_show_every_cohort_whichever_cohort_year_is_chosen(
    client: TestClient, sample: Path
) -> None:
    _upload(client, sample.read_bytes())
    cohorts = sorted({str(s["cohort_year"]) for s in _fall_entrants()})

    dashboard = _dashboard(client, cohort_year="2024")

    assert dashboard["student_count"] == len(_fall_entrants(2024))
    for words in (ADVISOR_RETENTION, ANSWERING):
        assert list(_rows(_panel(dashboard, words))) == cohorts, words


@pytest.mark.usefixtures("normalized_tables", "colleges_folder")
def test_resources_are_shares_of_answering_students_and_can_add_up_past_100(
    client: TestClient, sample: Path
) -> None:
    _upload(client, sample.read_bytes())

    panel = _panel(_dashboard(client), RESOURCES)
    items = panel["items"]

    assert panel["title"] == "Which resources do students say they would use?"
    assert len(items) == 11
    assert "Barriers" not in {item["label"] for item in items}  # not one of the survey's options
    assert sum(item["value"] for item in items) > 100
    assert [item["value"] for item in items] == sorted((i["value"] for i in items), reverse=True)
    assert "Elder / family support" in {item["label"] for item in items}  # from the settings file
    assert _panel(_dashboard(client), RESOURCES)["max_value"] == items[0]["value"]  # stretched


@pytest.mark.usefixtures("normalized_tables", "colleges_folder")
def test_both_ratings_show_side_by_side_in_the_settings_files_bands(
    client: TestClient, sample: Path
) -> None:
    _upload(client, sample.read_bytes())

    dashboard = _dashboard(client)

    ratings = _panel(dashboard, RATINGS)
    assert list(_rows(ratings)) == ["1 to 4", "5 to 7", "8 to 10"]
    for key in ("orientation_experience", "information_valuable"):
        assert sum(row[key] for row in ratings["rows"]) == pytest.approx(100, abs=2)
    retention = _panel(dashboard, RATING_RETENTION)
    assert list(_rows(retention)) == ["1 to 4", "5 to 7", "8 to 10", "No survey"]
    assert [s["key"] for s in retention["series"]] == [
        "orientation_experience",
        "information_valuable",
    ]


@pytest.mark.usefixtures("normalized_tables", "colleges_folder")
def test_the_charts_have_no_captions(client: TestClient, sample: Path) -> None:
    _upload(client, sample.read_bytes())

    assert all(panel["caption"] is None for panel in _dashboard(client)["panels"])


@pytest.mark.usefixtures("normalized_tables", "colleges_folder")
def test_a_column_missing_for_want_of_students_is_explained_above_the_charts(
    client: TestClient, sample: Path
) -> None:
    _upload(client, sample.read_bytes())

    dashboard = _dashboard(client, cohort_year="2021")

    retention = _rows(_panel(dashboard, RATING_RETENTION))
    missing = [
        (band, key)
        for band, row in retention.items()
        for key in ("orientation_experience", "information_valuable")
        if not row[key]  # none, or 0%: either way no column shows
    ]
    assert missing  # in the sample's 2021 cohort, nobody in one band came back
    for band, key in missing:
        label = key.replace("_", " ").capitalize()
        assert any(
            RATING_RETENTION in note and f"{label}, {band}" in note for note in dashboard["notes"]
        ), dashboard["notes"]


@pytest.mark.usefixtures("normalized_tables", "colleges_folder")
def test_no_note_when_no_column_is_missing(client: TestClient, sample: Path) -> None:
    _upload(client, sample.read_bytes())

    dashboard = _dashboard(client)

    assert not any(RATING_RETENTION in note for note in dashboard["notes"])


@pytest.mark.usefixtures("normalized_tables", "colleges_folder")
def test_no_student_id_free_text_or_date_leaves_the_server(
    client: TestClient, sample: Path
) -> None:
    _upload(client, sample.read_bytes())
    rows = list(csv.DictReader(io.StringIO(sample.read_text())))

    body = client.get(DASHBOARD, params={"organization": "EXAMPLE_A"}).text

    for row in rows:
        assert row["Student_GUID"] not in body
        assert not row["other_thing_to_see"] or row["other_thing_to_see"] not in body
        assert row["submitted_date"] not in body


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

        latest = _rows(_panel(_dashboard(client), ADVISOR_RETENTION))["2025"]
        latest_cohort = _dashboard(client, cohort_year="2025")
        by_rating, by_rating_notes = _panel(latest_cohort, RATING_RETENTION), latest_cohort["notes"]
    finally:
        for value in (True, False):
            ids = ", ".join(f"'{row['student_id']}'" for row in before if row["retention"] is value)
            if ids:
                execute(
                    f"UPDATE cohort_membership SET retention = {str(value).upper()} "
                    f"WHERE cohort = '2025-26' AND student_id IN ({ids})"
                )

    assert [latest[key] for key in ("say_yes", "say_no")] == [None, None]
    assert all(
        row[key] is None
        for row in by_rating["rows"]
        for key in ("orientation_experience", "information_valuable")
    )
    assert any("not known yet" in note for note in by_rating_notes)
