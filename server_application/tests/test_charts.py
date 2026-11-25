"""Charts the server writes from catalog ids: the ids stay, and small groups stay hidden."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.schemas.chart import ChartSpec
from app.services import chart_catalog as catalog
from app.services.charts import ChartSpecError, available_kinds, build_query, check_spec

needs_postgresql = pytest.mark.skipif(
    settings.database_engine != "postgresql", reason="Charts run their SQL on PostgreSQL."
)
IDS_FILE = Path(catalog.__file__).with_name("chart_catalog_ids.txt")


def _query(client: TestClient, college: str = "EXAMPLE_B", **spec) -> dict:
    response = client.post("/api/v1/charts/query", json={"spec": spec, "college": college})
    assert response.status_code == 200, response.text
    return response.json()


def test_no_catalog_id_is_ever_removed() -> None:
    """Insights store these ids. Retire one (retired=True); never delete it."""
    listed = [line.split() for line in IDS_FILE.read_text().splitlines() if line and line[0] != "#"]
    catalogs = {"measure": catalog.MEASURES, "grouping": catalog.GROUPINGS}
    missing = [f"{kind} {name}" for kind, name in listed if name not in catalogs[kind]]
    assert not missing, f"{missing} left the catalog: put them back with retired=True."
    unlisted = {f"measure {m}" for m in catalog.MEASURES} | {
        f"grouping {g}" for g in catalog.GROUPINGS
    }
    assert unlisted <= {" ".join(pair) for pair in listed}, "Add new ids to chart_catalog_ids.txt."


def test_a_retired_measure_still_builds_for_insights_but_not_for_new_charts(monkeypatch) -> None:
    monkeypatch.setitem(
        catalog.MEASURES,
        "retention",
        catalog.Measure(**{**vars(catalog.MEASURES["retention"]), "retired": True}),
    )
    spec = ChartSpec(measures=["retention"], across="cohort_year")

    with pytest.raises(ChartSpecError, match="retired"):
        check_spec(spec)
    check_spec(spec, allow_retired=True)


@pytest.mark.parametrize(
    ("spec", "message"),
    [
        ({"measures": ["nope"], "across": "cohort_year"}, "no measure"),
        ({"measures": ["retention"], "across": "nope"}, "no grouping"),
        ({"measures": ["retention"], "across": "gender", "split_by": "gender"}, "same grouping"),
        ({"measures": ["retention", "students"], "across": "gender"}, "on their own"),
        (
            {
                "measures": ["retention", "persistence"],
                "across": "cohort_year",
                "split_by": "gender",
            },
            "one measure",
        ),
    ],
)
def test_a_spec_the_catalog_cant_build_is_refused(spec: dict, message: str) -> None:
    with pytest.raises(ChartSpecError, match=message):
        check_spec(ChartSpec(**spec))


def test_every_value_is_guarded_and_only_catalog_text_reaches_the_sql() -> None:
    sql = build_query(
        ChartSpec(measures=["retention", "persistence"], across="cohort_year"), "EXAMPLE_A"
    )

    assert sql.count(f">= {catalog.MIN_GROUP_SIZE} THEN") == 2
    assert "organization = 'EXAMPLE_A'" in sql
    with pytest.raises(ChartSpecError, match="no college"):
        build_query(ChartSpec(measures=["retention"], across="cohort_year"), "EXAMPLE_B' OR '1'='1")


def test_the_recommended_chart_follows_what_it_should_show() -> None:
    trend = ChartSpec(intent="trend", measures=["retention", "persistence"], across="cohort_year")
    parts = ChartSpec(intent="parts", measures=["share"], across="gender")

    assert available_kinds(trend)[0] == "line"
    assert available_kinds(parts) == ["pie", "bars"]


def test_the_menus_leave_out_retired_ids(client: TestClient) -> None:
    options = client.get("/api/v1/charts/options").json()

    assert {m["id"] for m in options["measures"]} == {
        m.id for m in catalog.MEASURES.values() if not m.retired
    }
    assert options["min_group_size"] == catalog.MIN_GROUP_SIZE


@needs_postgresql
@pytest.mark.usefixtures("normalized_tables")
def test_two_measures_come_back_as_two_series_of_x_series_value(client: TestClient) -> None:
    chart = _query(client, measures=["retention", "persistence"], across="cohort_year")

    assert chart["series"] == ["Retention", "Persistence"]
    assert chart["kind"] == "line" and chart["unit"] == "%"
    assert {row["series"] for row in chart["rows"]} == {"Retention", "Persistence"}
    assert chart["title"] == "Retention and Persistence by cohort year, at Example College B"


@needs_postgresql
@pytest.mark.usefixtures("normalized_tables")
def test_a_split_shows_its_largest_groups_and_hides_small_ones(client: TestClient) -> None:
    chart = _query(
        client,
        "EXAMPLE_A",
        measures=["gateway_math"],
        across="cohort_year",
        split_by="race_ethnicity",
    )

    assert len(chart["series"]) <= catalog.MAX_SERIES
    assert {row["series"] for row in chart["rows"]} <= set(chart["series"])
    assert chart["hidden_count"] == sum(row["value"] is None for row in chart["rows"])


@needs_postgresql
@pytest.mark.usefixtures("normalized_tables")
@pytest.mark.parametrize("measure_id", sorted(catalog.MEASURES))
def test_every_measure_runs(client: TestClient, measure_id: str) -> None:
    result = _query(client, measures=[measure_id], across="cohort_year")

    assert result["rows"], measure_id
