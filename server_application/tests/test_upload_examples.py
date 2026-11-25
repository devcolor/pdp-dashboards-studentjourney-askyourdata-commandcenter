"""The example uploads in data/upload_examples/ do what their names say, for Example College A."""

import csv
import io
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.mock_data.pdp_files import DEMO_COLLEGE_KEYS, anonymize_id
from app.services.uploads import filing

EXAMPLES = Path(__file__).resolve().parents[2] / "data" / "upload_examples"


@pytest.fixture
def client(analyst_client: TestClient) -> TestClient:
    return analyst_client


@pytest.fixture(autouse=True)
def colleges_folder(tmp_path, monkeypatch):
    """Uploads land in a temporary folder, never in the repository's data/colleges/."""
    monkeypatch.setattr(filing, "COLLEGES_FOLDER", tmp_path / "data" / "colleges")


def _example(number: int) -> Path:
    [path] = EXAMPLES.glob(f"{number}_example_a_*.csv")
    return path


def _upload(client: TestClient, content: bytes) -> dict:
    return client.post(
        "/api/v1/uploads",
        data={"college": "example_a", "dataset": "tutoring_participation"},
        files={"file": ("tutoring.csv", content, "text/csv")},
    ).json()


def _anonymized_in_browser(content: bytes) -> bytes:
    """What the upload form sends: each Student_GUID anonymized with the college's demo key."""
    rows = list(csv.DictReader(io.StringIO(content.decode())))
    key = DEMO_COLLEGE_KEYS["EXAMPLE_A"]
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=list(rows[0]))
    writer.writeheader()
    for row in rows:
        writer.writerow({**row, "Student_GUID": anonymize_id(key, row["Student_GUID"])})
    return out.getvalue().encode()


def test_there_are_six_examples_named_pass_or_fail() -> None:
    names = sorted(path.name for path in EXAMPLES.glob("*.csv"))
    assert len(names) == 6
    assert all("_passes" in name or "_fails" in name for name in names)
    assert not any("real" in name for name in names)


@pytest.mark.usefixtures("normalized_tables")
def test_the_passing_example_loads_with_every_id_matched(client: TestClient) -> None:
    report = _upload(client, _example(1).read_bytes())

    assert report["passed"] and report["loaded"]
    assert report["match"]["rate"] == 1.0
    assert report["warnings"] == []


@pytest.mark.usefixtures("normalized_tables")
def test_the_example_with_warnings_loads_and_warns_about_unmatched_ids(client: TestClient) -> None:
    report = _upload(client, _example(2).read_bytes())

    assert report["passed"] and report["loaded"]
    assert "match" in {issue["rule"] for issue in report["warnings"]}
    assert 0.5 <= report["match"]["rate"] < 0.95


@pytest.mark.parametrize("number", [3, 4, 5])
@pytest.mark.usefixtures("normalized_tables")
def test_each_failing_example_fails_only_for_its_own_reason(
    client: TestClient, number: int
) -> None:
    report = _upload(client, _example(number).read_bytes())

    assert not report["passed"] and not report["loaded"]
    assert report["errors"]
    assert all(issue["rule"] != "match" for issue in report["errors"])


@pytest.mark.usefixtures("normalized_tables")
def test_student_numbers_are_refused_as_is_and_pass_once_anonymized_in_the_browser(
    client: TestClient,
) -> None:
    content = _example(6).read_bytes()

    as_is = _upload(client, content)
    in_browser = _upload(client, _anonymized_in_browser(content))

    assert not as_is["passed"]
    assert "student_id_format" in {issue["rule"] for issue in as_is["errors"]}
    assert in_browser["passed"] and in_browser["match"]["rate"] == 1.0
