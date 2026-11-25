"""Uploading a college's own data: checks, loading and replacing rows, the log, failing well."""

import csv
import io
import json
from collections.abc import Callable
from datetime import datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core.access import Role
from app.core.config import settings
from app.mock_data import analyst_views
from app.mock_data.ar_cohort_file import generate_mock_ar_cohort_records
from app.mock_data.cohort_records import cohort_records_drift
from app.mock_data.pdp_files import DEMO_COLLEGE_KEYS, anonymize_id, to_student_guid
from app.mock_data.tutoring_sample import upload_samples
from app.services.data_status import data_last_updated
from app.services.uploads import filing, ingest
from app.services.uploads.checks import check_file
from app.services.uploads.datasets import find_dataset
from tests.database import fetch_mappings, logged, with_session

UPLOADS = "/api/v1/uploads"


@pytest.fixture
def client(analyst_client: TestClient) -> TestClient:
    """Uploading takes an Analyst's sign-in, so every request here comes from one."""
    return analyst_client


COLUMNS = ["Student_GUID", "academic_year", "academic_term", "program_name", "sessions_attended"]
needs_postgresql = pytest.mark.skipif(
    settings.database_engine != "postgresql", reason="Analyst views need PostgreSQL."
)


@pytest.fixture(autouse=True)
def colleges_folder(tmp_path, monkeypatch):
    """Uploads land in a temporary folder, never in the repository's data/colleges/."""
    folder = tmp_path / "data" / "colleges"
    monkeypatch.setattr(filing, "COLLEGES_FOLDER", folder)
    return folder


def _college_records(organization: str, count: int) -> list[dict]:
    records = [r for r in generate_mock_ar_cohort_records() if r["organization"] == organization]
    return records[:count]


def _csv(rows: list[list[str]], header: list[str] = COLUMNS) -> bytes:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(header)
    writer.writerows(rows)
    return buffer.getvalue().encode()


def _year_1_rows(records: list[dict]) -> list[list[str]]:
    """One tutoring row per student, in their cohort's first year."""
    rows = []
    for record in records:
        year = record["cohort_year"]
        cohort = f"{year}-{str(year + 1)[2:]}"
        rows.append([to_student_guid(record), cohort, "FALL", "Math Lab", "3"])
    return rows


def _upload(client: TestClient, college: str, content: bytes):
    return client.post(
        UPLOADS,
        data={"college": college, "dataset": "tutoring_participation"},
        files={"file": ("tutoring.csv", content, "text/csv")},
    )


def _tutoring_counts() -> dict[int, int]:
    rows = fetch_mappings(
        "SELECT institution_id, count(*) AS n FROM tutoring_participation GROUP BY institution_id"
    )
    return {row["institution_id"]: row["n"] for row in rows}


def test_options_list_the_colleges_and_what_each_dataset_needs(client: TestClient) -> None:
    options = client.get(f"{UPLOADS}/options").json()

    assert [college["code"] for college in options["colleges"]] == [
        "mock",
        "example_b",
        "example_a",
    ]
    tutoring = next(d for d in options["datasets"] if d["key"] == "tutoring_participation")
    assert [column["name"] for column in tutoring["columns"] if column["required"]] == COLUMNS
    assert tutoring["unique_key"] == COLUMNS[:4]


@pytest.mark.usefixtures("normalized_tables")
def test_a_passing_upload_loads_replacing_only_that_colleges_rows(
    client: TestClient, colleges_folder
) -> None:
    first = _upload(
        client, "example_b", _csv(_year_1_rows(_college_records("EXAMPLE_B", 20)))
    ).json()
    _upload(client, "example_a", _csv(_year_1_rows(_college_records("EXAMPLE_A", 10))))
    again = _upload(
        client, "example_b", _csv(_year_1_rows(_college_records("EXAMPLE_B", 5)))
    ).json()

    assert first["passed"] and first["loaded"] and first["loaded_rows"] == 20
    assert first["match"] == {"student_ids": 20, "matched": 20, "rate": 1.0}
    assert again["replaced_existing"]
    assert _tutoring_counts() == {
        2: 5,
        3: 10,
    }  # Example College B's 20 replaced by its 5; Example College A's 10 untouched
    accepted = colleges_folder / "example_b" / "internal" / "tutoring_participation"
    assert (accepted / "tutoring_participation.csv").exists()

    log = client.get(UPLOADS).json()
    assert log["ready"] and log["total"] == 3
    assert [entry["college"] for entry in log["items"]] == ["example_b", "example_a", "example_b"]
    assert all(entry["loaded"] for entry in log["items"])
    assert {entry["uploaded_by"] for entry in log["items"]} == {
        "Signed-in Analyst"
    }  # who signed in
    activity = [
        (row["action"], row["organization"])
        for row in logged()
        if row["action"].startswith("upload.")
    ]
    assert activity == [
        ("upload.loaded", "EXAMPLE_B"),
        ("upload.loaded", "EXAMPLE_A"),
        ("upload.loaded", "EXAMPLE_B"),
    ]

    newest = client.get(UPLOADS, params={"limit": 1}).json()
    assert [entry["id"] for entry in newest["items"]] == [log["items"][0]["id"]]
    assert newest["total"] == 3  # all of them, so the page can offer more
    assert client.get(UPLOADS, params={"limit": 0}).status_code == 422

    only_example_b = client.get(UPLOADS, params={"college": "example_b"}).json()
    assert [entry["college"] for entry in only_example_b["items"]] == ["example_b", "example_b"]
    assert only_example_b["total"] == 2  # this college's, so the page offers only its own
    only_example_a = client.get(UPLOADS, params={"college": "example_a", "limit": 1}).json()
    assert [entry["college"] for entry in only_example_a["items"]] == ["example_a"]
    assert only_example_a["total"] == 1
    assert client.get(UPLOADS, params={"college": "nope"}).status_code == 422


@pytest.mark.usefixtures("normalized_tables", "colleges_folder")
def test_an_uploads_students_show_as_tutored_on_the_dashboards(client: TestClient) -> None:
    _upload(client, "example_b", _csv(_year_1_rows(_college_records("EXAMPLE_B", 20))))

    rows = fetch_mappings(
        "SELECT organization, tutored_year_1, count(*) AS n FROM ar_cohort_records "
        "GROUP BY organization, tutored_year_1"
    )
    counts = {(row["organization"], row["tutored_year_1"]): row["n"] for row in rows}
    assert counts[("EXAMPLE_B", True)] == 20 and counts[("EXAMPLE_B", False)] > 0
    assert ("EXAMPLE_A", None) in counts  # EXAMPLE_A hasn't sent tutoring data, so it's neither
    # On PostgreSQL the records are a stored copy: the upload refreshed it with its rows.
    assert with_session(cohort_records_drift) == 0

    # A new file replaces the old: the stored copy follows it down, not just up.
    _upload(client, "example_b", _csv(_year_1_rows(_college_records("EXAMPLE_B", 5))))
    dashboard = client.get(
        "/api/v1/dashboards/student-journey-tutoring", params={"organization": "EXAMPLE_B"}
    ).json()
    tutored_share = next(s for s in dashboard["stats"] if s["label"] == "Tutored in year 1")
    assert tutored_share["value"] != "—"
    assert with_session(cohort_records_drift) == 0
    # A college without tutoring data says how to fill the charts in.
    example_a = client.get(
        "/api/v1/dashboards/student-journey-tutoring", params={"organization": "EXAMPLE_A"}
    ).json()
    assert "Data Uploads" in example_a["panels"][0]["caption"]


@pytest.mark.usefixtures("normalized_tables")
def test_another_colleges_file_is_rejected_logged_and_kept_with_why(
    client: TestClient, colleges_folder
) -> None:
    report = _upload(
        client, "example_a", _csv(_year_1_rows(_college_records("EXAMPLE_B", 20)))
    ).json()

    assert not report["passed"] and not report["loaded"]
    match_error = report["errors"][0]
    assert match_error["rule"] == "match"
    assert "another college" in match_error["message"] and match_error["why"] and match_error["fix"]
    assert _tutoring_counts() == {}
    reports = list((colleges_folder / "example_a" / "rejected").glob("*.report.json"))
    assert json.loads(reports[0].read_text())["errors"][0]["rule"] == "match"
    assert client.get(UPLOADS).json()["items"][0]["loaded"] is False


@pytest.mark.usefixtures("normalized_tables")
def test_real_student_ids_are_rejected_and_only_the_report_is_kept(
    client: TestClient, colleges_folder
) -> None:
    report = _upload(
        client, "example_b", _csv([["0012345", "2023-24", "FALL", "Math Lab", "3"]])
    ).json()

    assert not report["passed"] and not report["loaded"]
    error = next(issue for issue in report["errors"] if issue["rule"] == "student_id_format")
    assert "anonymize" in error["fix"] and "never leave the college" in error["why"]
    assert "0012345" not in json.dumps(report)
    rejected = list((colleges_folder / "example_b" / "rejected").iterdir())
    assert [path.suffix for path in rejected] == [".json"]  # the report, never the file
    assert report["stored_as"].endswith(".report.json")
    assert all("0012345" not in path.read_text() for path in rejected)


def test_every_bad_value_is_counted_by_row_with_why_and_fix_but_never_its_value() -> None:
    good = "A" * 32
    content = _csv(
        [
            [good, "2023-24", "FALL", "Math Lab", "3"],  # row 2: fine
            ["", "2023", "fall", "Chess Club", "0"],  # row 3: blank, pattern, two values, minimum
            ["not-hex", "2023-24", "FALL", "Math Lab", "three"],  # row 4: pattern, integer
            [good, "2023-24", "FALL", "Math Lab", "5"],  # row 5: repeats row 2's key
        ]
    )

    result = check_file(content, find_dataset("tutoring_participation"))

    errors = {(issue.rule, issue.column): issue for issue in result.errors}
    assert errors[("blank", "Student_GUID")].rows == [3]
    assert errors[("student_id_format", "Student_GUID")].rows == [4]
    assert errors[("pattern", "academic_year")].rows == [3]
    assert errors[("allowed_values", "academic_term")].rows == [3]
    assert errors[("allowed_values", "program_name")].rows == [3]
    assert errors[("minimum", "sessions_attended")].rows == [3]
    assert errors[("integer", "sessions_attended")].rows == [4]
    assert errors[("duplicate_key", None)].rows == [5]
    assert all(issue.why and issue.fix for issue in result.errors)
    assert "Fill in Student_GUID" in errors[("blank", "Student_GUID")].fix
    assert "not-hex" not in json.dumps([issue.model_dump() for issue in result.errors])


def test_the_files_shape_is_checked_first() -> None:
    dataset = find_dataset("tutoring_participation")

    missing = check_file(_csv([["A" * 32]], header=["Student_GUID", "notes"]), dataset)
    assert {i.column for i in missing.errors if i.rule == "missing_column"} == set(COLUMNS[1:])
    assert "Add a sessions_attended column" in next(
        i.fix for i in missing.errors if i.column == "sessions_attended"
    )
    assert [issue.column for issue in missing.warnings] == ["notes"]

    assert [i.rule for i in check_file(b"", dataset).errors] == ["empty"]
    assert [i.rule for i in check_file(_csv([]), dataset).errors] == ["no_rows"]
    assert [i.rule for i in check_file("é".encode("latin-1"), dataset).errors] == ["encoding"]


@pytest.mark.usefixtures("normalized_tables")
def test_a_missing_table_stops_the_load_and_says_who_can_fix_it(
    client: TestClient, colleges_folder, monkeypatch
) -> None:
    real_existing_tables = ingest.existing_tables

    async def without_tutoring(session):
        return await real_existing_tables(session) - {"tutoring_participation"}

    monkeypatch.setattr(ingest, "existing_tables", without_tutoring)
    report = _upload(
        client, "example_b", _csv(_year_1_rows(_college_records("EXAMPLE_B", 5)))
    ).json()

    assert not report["passed"] and not report["loaded"]
    missing = next(issue for issue in report["errors"] if issue["rule"] == "table_missing")
    assert "Ask an admin" in missing["fix"] and "mise run api:migrate" in missing["fix"]
    assert not (colleges_folder / "example_b" / "internal").exists()  # never filed as accepted


def test_the_log_says_why_when_its_table_doesnt_exist(client: TestClient, monkeypatch) -> None:
    async def no_tables(session):
        return set()

    monkeypatch.setattr(ingest, "existing_tables", no_tables)
    log = client.get(UPLOADS).json()

    assert log == {"items": [], "total": 0, "ready": False, "message": log["message"]}
    assert "data_uploads" in log["message"] and "mise run api:migrate" in log["message"]


@pytest.mark.usefixtures("normalized_tables", "colleges_folder")
def test_the_seed_uploads_a_sample_for_every_college_it_loaded() -> None:
    messages = with_session(upload_samples)

    # The tests load Example Colleges A and B only; each sample goes through the real upload path.
    assert len(messages) == 2 and all("loaded" in message for message in messages)
    assert set(_tutoring_counts()) == {2, 3}


def test_rejects_an_unknown_college_and_a_file_too_large(client: TestClient, monkeypatch) -> None:
    content = _csv([["A" * 32, "2023-24", "FALL", "Math Lab", "3"]])
    assert _upload(client, "harvard", content).status_code == 422

    monkeypatch.setattr(ingest, "MAX_BYTES", 10)
    assert _upload(client, "example_b", content).status_code == 413


def test_generated_ids_use_the_same_hash_a_college_runs() -> None:
    # The known answer normalized-data-model/tests/tools/test_anonymize_ids.py shares.
    assert anonymize_id("example-college-key", "0012345") == "C8FD71490B068CB1E4114FCDA11E441A"
    record = _college_records("EXAMPLE_A", 1)[0]
    assert to_student_guid(record) == anonymize_id(
        DEMO_COLLEGE_KEYS["EXAMPLE_A"], record["student_number"]
    )


@needs_postgresql
@pytest.mark.usefixtures("normalized_tables")
def test_the_analyst_view_joins_outcomes_without_ids(client: TestClient) -> None:
    rows = _year_1_rows(_college_records("EXAMPLE_B", 12))
    rows.append([rows[0][0], rows[0][1], "SPRING", "Writing Center", "2"])  # same student and year
    rows.append(["B" * 32, "2023-24", "FALL", "Math Lab", "1"])  # not an Example College B student
    assert _upload(client, "example_b", _csv(rows)).json()["loaded"]

    def run(sql: str) -> dict:
        return client.post("/api/v1/sql/query", json={"sql": sql}).json()

    result = run(
        "SELECT count(*), count(DISTINCT student_key), sum((NOT matched_to_pdp)::int), "
        "sum(in_year_1::int) FROM tutoring_participation"
    )
    assert result["rows"] == [[14, 13, 1, 13]]  # 14 rows, 13 students, 1 unmatched, 13 in year 1
    assert (
        "does not exist" in run("SELECT student_id FROM tutoring_participation")["error"]["message"]
    )
    assert (
        "permission denied"
        in run("SELECT * FROM public.tutoring_participation")["error"]["message"]
    )


@needs_postgresql
@pytest.mark.usefixtures("normalized_tables")
def test_a_view_whose_table_is_missing_is_skipped_and_the_rest_are_made(monkeypatch) -> None:
    async def tables_without_tutoring(session):
        return {"student", "cohort_membership"}

    monkeypatch.setattr(analyst_views, "existing_tables", tables_without_tutoring)

    async def run(session) -> set[str]:
        await analyst_views.drop_analyst_views(session)
        await analyst_views.create_analyst_views(session)
        views = set(
            await session.scalars(
                text(
                    "SELECT table_name FROM information_schema.views WHERE table_schema = 'analyst'"
                )
            )
        )
        await session.rollback()  # PostgreSQL undoes the drops and creates: the real views stay
        return views

    views = with_session(run)
    assert not views & set(analyst_views.COLLEGE_DATA_VIEWS)
    assert set(analyst_views.NORMALIZED_VIEWS) <= views


@pytest.mark.usefixtures("normalized_tables", "colleges_folder")
def test_data_last_updated_is_the_newer_of_the_pdp_load_and_the_latest_upload(
    client: TestClient,
) -> None:
    before = with_session(data_last_updated)
    _upload(client, "example_b", _csv(_year_1_rows(_college_records("EXAMPLE_B", 5))))
    after = with_session(data_last_updated)
    latest_upload = client.get(UPLOADS).json()["items"][0]

    # Counted: "last updated" is the upload's own time. Not "later than before": SQLite keeps whole
    # seconds, so an upload in the same second as the PDP load ties with it.
    assert before is not None and after is not None and after >= before
    assert after == datetime.fromisoformat(latest_upload["uploaded_at"])


def test_only_someone_signed_in_whose_roles_allow_it_can_upload(
    anonymous_client: TestClient, client_as: Callable[[Role], TestClient]
) -> None:
    """Anonymous gets 401 and a role without uploading 403, on every endpoint; Analysts and
    SuperAdmins get through. The clients send the write header, as the app does."""
    content = _csv(_year_1_rows(_college_records("EXAMPLE_B", 5)))

    def statuses(test_client: TestClient) -> list[int]:
        return [
            test_client.get(f"{UPLOADS}/options").status_code,
            test_client.get(UPLOADS).status_code,
            _upload(test_client, "example_b", content).status_code,
        ]

    assert statuses(anonymous_client) == [401, 401, 401]
    for role, expected in [
        (Role.LEADERSHIP, [403, 403, 403]),
        (Role.STUDENT_SUPPORT, [403, 403, 403]),
        (Role.ANALYST, [200, 200, 200]),
        (Role.SUPER_ADMIN, [200, 200, 200]),
    ]:
        assert statuses(client_as(role)) == expected, role
    assert _tutoring_counts() == {2: 5}  # only the allowed uploads loaded
