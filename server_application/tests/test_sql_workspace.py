import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.mock_data.analyst_views import COLLEGE_DATA_VIEWS, NORMALIZED_VIEWS
from app.services.sql_workspace import (
    PAGE_SIZE,
    ROW_LIMIT,
    TABLE_DESCRIPTIONS,
    SqlWorkspaceError,
    prepare_query,
)
from app.services.uploads.datasets import college_of, find_dataset
from tests.database import execute

pytestmark = pytest.mark.skipif(
    settings.database_engine != "postgresql", reason="The SQL workspace needs PostgreSQL."
)


# The app's own tables, each with a view of the same name in the analyst schema (a migration).
APP_TABLE_VIEWS = (
    "users",
    "activity_log",
    "insights",
    "insight_categories",
    "data_uploads",
    "shared_pages",
    "access_links",
    "college_settings",
    "documents",
)
# What an analyst must never read: the view leaves each of these out.
HIDDEN_COLUMNS = (
    ("users", "password_hash"),
    ("users", "password_set_at"),
    ("users", "deactivation"),
    ("access_links", "token_hash"),
    ("shared_pages", "token"),
    ("documents", "embedding"),
    ("data_uploads", "stored_as"),
)


def _browse(client: TestClient, table: str, **params: str | int | bool):
    return client.get(f"/api/v1/sql/tables/{table}/rows", params=params)


def _run(client: TestClient, sql: str) -> tuple[int, dict]:
    response = client.post("/api/v1/sql/query", json={"sql": sql})
    return response.status_code, response.json()


@pytest.mark.usefixtures("normalized_tables")
def test_a_join_returns_rows_and_a_summary(client: TestClient) -> None:
    status, result = _run(
        client,
        "SELECT o.name, count(*) AS students FROM ar_cohort_records r "
        "JOIN organizations o ON o.code = r.organization GROUP BY o.name ORDER BY o.name;",
    )

    assert status == 200
    assert [column["name"] for column in result["columns"]] == ["name", "students"]
    assert [row[0] for row in result["rows"]] == [
        "Example College A",
        "Example College B",
    ]
    assert result["summary"] == "2 rows and 2 columns."
    assert any("students ranges from" in fact for fact in result["facts"])


@pytest.mark.parametrize(
    "sql",
    [
        "DELETE FROM ar_cohort_records",
        "UPDATE ar_cohort_records SET gender = 'x'",
        "WITH gone AS (DELETE FROM ar_cohort_records RETURNING 1) SELECT count(*) FROM gone",
        "SELECT 1; DROP VIEW organizations",
    ],
)
@pytest.mark.usefixtures("normalized_tables")
def test_writes_are_refused_and_nothing_changes(client: TestClient, sql: str) -> None:
    status, _ = _run(client, sql)

    assert status == 400
    assert _run(client, "SELECT count(*) AS students FROM ar_cohort_records")[1]["rows"][0][0] > 0


# The records are a view made with the data, so they exist only once it's loaded.
@pytest.mark.usefixtures("normalized_tables")
def test_raw_tables_and_student_ids_are_out_of_reach(client: TestClient) -> None:
    status, result = _run(client, "SELECT * FROM public.ar_cohort_records")

    assert status == 400
    assert "permission denied" in result["error"]["message"]
    # The records hold no student id or key at all.
    assert _run(client, "SELECT student_id FROM ar_cohort_records")[0] == 400
    assert _run(client, "SELECT student_key FROM ar_cohort_records")[0] == 400


@pytest.mark.usefixtures("normalized_tables")
def test_results_stop_at_the_row_limit(client: TestClient) -> None:
    status, result = _run(client, "SELECT * FROM ar_cohort_records")

    assert status == 200
    assert result["row_count"] == ROW_LIMIT
    assert result["truncated"] is True
    assert result["cautions"]


@pytest.mark.usefixtures("normalized_tables")
def test_small_counts_carry_a_caution(client: TestClient) -> None:
    _, result = _run(
        client,
        "SELECT organization, cohort_year, cohort_term, gender, count(*) AS students "
        "FROM ar_cohort_records GROUP BY 1, 2, 3, 4",
    )

    assert any("fewer than 10 students" in caution for caution in result["cautions"])


@pytest.mark.usefixtures("normalized_tables")
def test_the_schema_lists_the_analyst_views(client: TestClient) -> None:
    schema = client.get("/api/v1/sql/schema").json()

    names = {table["name"] for table in schema["tables"]}
    assert names == {
        "ar_cohort_records",
        "organizations",
        *NORMALIZED_VIEWS,
        *COLLEGE_DATA_VIEWS,
        *APP_TABLE_VIEWS,
    }
    columns = next(table for table in schema["tables"] if table["name"] == "ar_cohort_records")
    assert not {"student_id", "student_key"} & {column["name"] for column in columns["columns"]}


@pytest.mark.parametrize("table", APP_TABLE_VIEWS)
def test_every_app_table_has_a_view_an_analyst_can_query(client: TestClient, table: str) -> None:
    status, result = _run(client, f"SELECT count(*) AS n FROM {table}")

    assert status == 200, result


@pytest.mark.parametrize(("table", "column"), HIDDEN_COLUMNS)
def test_hidden_columns_cant_be_selected(client: TestClient, table: str, column: str) -> None:
    status, result = _run(client, f"SELECT {column} FROM {table}")

    assert status == 400
    assert "does not exist" in result["error"]["message"]
    # Not through SELECT * either: the view doesn't hold the column at all.
    _, everything = _run(client, f"SELECT * FROM {table}")
    assert column not in [each["name"] for each in everything["columns"]]


def test_the_schema_lists_hidden_columns_marked_and_leaves_passwords_out(
    client: TestClient,
) -> None:
    schema = client.get("/api/v1/sql/schema").json()
    columns = {
        table["name"]: {column["name"]: column for column in table["columns"]}
        for table in schema["tables"]
    }

    for table, column in (
        ("users", "deactivation"),
        ("access_links", "token_hash"),
        ("shared_pages", "token"),
        ("documents", "embedding"),
        ("data_uploads", "stored_as"),
    ):
        assert columns[table][column]["hidden"] is True
    assert columns["documents"]["embedding"]["type"] == "vector"
    assert columns["users"]["email"]["hidden"] is False
    assert "password_hash" not in columns["users"]
    assert "password_set_at" not in columns["users"]
    # The view's columns in its order, then the hidden ones.
    assert list(columns["documents"]) == ["id", "content", "created_at", "updated_at", "embedding"]


def test_browse_shows_a_hidden_column_without_its_values(client: TestClient) -> None:
    execute(
        "INSERT INTO users (name, email, password_hash, roles, status, "
        "askme_with_ai, deactivation) "
        "VALUES ('Jo Smith', 'jo@example.org', 'argon2-hash', '[]', 'deactivated', false, "
        '\'{"reason": "left"}\')'
    )

    page = _browse(client, "users").json()
    names = [column["name"] for column in page["columns"]]
    row = dict(zip(names, page["rows"][0], strict=True))

    assert row["deactivation"] is None
    assert row["name"] == "J. S."
    assert row["email"] == "j***@example.org"
    assert "password_hash" not in names
    assert _browse(client, "users", sort="deactivation").status_code == 400


@pytest.mark.parametrize("table", APP_TABLE_VIEWS)
def test_every_app_table_opens_in_the_table_explorer(client: TestClient, table: str) -> None:
    response = _browse(client, table)

    assert response.status_code == 200, response.json()


def test_system_labels_are_shown_and_only_people_are_masked(client: TestClient) -> None:
    execute(
        "INSERT INTO activity_log (actor_label, action, subject_type, subject_id, details) VALUES "
        "('Anonymous', 'insight.published', 'insight', 'a', '{}'), "
        "(' Seed ', 'upload.loaded', 'upload', 'b', '{}'), "
        "('seed', 'upload.loaded', 'upload', 'c', '{}'), "
        "('Jo Smith', 'insight.published', 'insight', 'd', '{}')"
    )
    execute(
        "INSERT INTO data_uploads (institution_id, dataset, file_name, sha256, row_count, passed, "
        "loaded, report, stored_as, uploaded_by) VALUES "
        "(2, 'tutoring', 'a.csv', 'x', 1, true, true, '{}', 'p', 'Anonymous'), "
        "(2, 'tutoring', 'b.csv', 'y', 1, true, true, '{}', 'p', 'Jo Smith')"
    )

    _, activity = _run(client, "SELECT actor_label FROM activity_log")
    _, uploads = _run(client, "SELECT uploaded_by FROM data_uploads")

    assert sorted(row[0] for row in activity["rows"]) == [" Seed ", "Anonymous", "J. S.", "seed"]
    assert sorted(row[0] for row in uploads["rows"]) == ["Anonymous", "J. S."]


@pytest.mark.parametrize("table", APP_TABLE_VIEWS)
def test_the_raw_app_tables_are_out_of_reach(client: TestClient, table: str) -> None:
    status, result = _run(client, f"SELECT * FROM public.{table}")

    assert status == 400
    assert "permission denied" in result["error"]["message"]


def test_sign_in_sessions_have_no_view_and_are_out_of_reach(client: TestClient) -> None:
    """Sessions hold token hashes, IP addresses and browsers: unlike every other app table, they
    get no analyst view, and the raw table is out of reach."""
    no_view, _ = _run(client, "SELECT * FROM sessions")
    raw, result = _run(client, "SELECT * FROM public.sessions")

    assert no_view == 400
    assert raw == 400 and "permission denied" in result["error"]["message"]


@pytest.mark.parametrize("table", APP_TABLE_VIEWS)
def test_writes_to_an_app_table_are_refused(client: TestClient, table: str) -> None:
    execute(
        "INSERT INTO users (name, email, roles, status, askme_with_ai) "
        "VALUES ('Jo Smith', 'jo@example.org', '[]', 'active', false)"
    )
    for sql in (
        f"DELETE FROM {table}",
        f"UPDATE {table} SET id = id",
        f"WITH gone AS (DELETE FROM {table} RETURNING 1) SELECT count(*) FROM gone",
        f"SELECT 1; DROP VIEW {table}",
    ):
        assert _run(client, sql)[0] == 400, sql

    assert _run(client, "SELECT count(*) AS n FROM users")[1]["rows"] == [[1]]
    assert _run(client, f"SELECT count(*) AS n FROM {table}")[0] == 200


def test_people_are_masked(client: TestClient) -> None:
    execute(
        "INSERT INTO users (name, email, password_hash, roles, status, "
        "askme_with_ai) "
        "VALUES ('Jo Smith', 'jo@example.org', 'argon2-hash', '[\"Analyst\"]', 'active', "
        "false)"
    )
    execute(
        "INSERT INTO activity_log (actor_label, action, subject_type, subject_id, details) "
        "VALUES ('Jo Smith', 'insight.published', 'insight', 'x', '{}')"
    )

    _, users = _run(client, "SELECT name, email FROM users")
    _, activity = _run(client, "SELECT actor_label FROM activity_log")

    assert users["rows"] == [["J. S.", "j***@example.org"]]
    assert activity["rows"] == [["J. S."]]


@pytest.mark.usefixtures("normalized_tables")
def test_the_normalized_views_hold_every_college_with_no_ids_or_pell(client: TestClient) -> None:
    schema = client.get("/api/v1/sql/schema").json()
    columns = {
        table["name"]: {column["name"] for column in table["columns"]} for table in schema["tables"]
    }

    for view in (*NORMALIZED_VIEWS, *COLLEGE_DATA_VIEWS):
        assert "organization" in columns[view]
        assert "student_id" not in columns[view]
        assert not [column for column in columns[view] if "pell" in column]
    assert "number_of_credits_earned_yr_4" in columns["cohort_memberships"]
    assert {"course_prefix", "grade", "academic_year"} <= columns["course_enrollments"]

    status, result = _run(
        client,
        "SELECT organization, count(*) AS courses FROM course_enrollments "
        "GROUP BY organization ORDER BY organization",
    )
    assert status == 200
    assert [row[0] for row in result["rows"]] == ["EXAMPLE_A", "EXAMPLE_B"]


@pytest.mark.usefixtures("normalized_tables")
def test_analysts_cannot_reach_the_normalized_tables_themselves(client: TestClient) -> None:
    status, _ = _run(client, "SELECT pell_status_first_year FROM public.cohort_membership")
    assert status == 400


@pytest.mark.parametrize(
    "sql",
    [
        "-- a note\nSELECT 1",
        "/* a note\n   on two lines */ SELECT 1",
        "-- one\n-- two; with a semicolon\n  WITH a AS (SELECT 1) SELECT * FROM a;",
    ],
)
def test_comments_before_the_query_are_skipped(sql: str) -> None:
    assert prepare_query(sql).lower().startswith(("select", "with"))


@pytest.mark.parametrize(
    "sql",
    [
        "-- just a note",
        "-- a note\nDELETE FROM organizations",
        "/* SELECT */ DROP VIEW organizations",
    ],
)
def test_a_comment_cant_hide_a_write(sql: str) -> None:
    with pytest.raises(SqlWorkspaceError):
        prepare_query(sql)


@pytest.mark.usefixtures("normalized_tables")
@pytest.mark.parametrize(
    "sql", ["-- a note above\nSELECT count(*) AS n FROM organizations", "SELECT 1 AS n -- after"]
)
def test_queries_run_with_their_comments(client: TestClient, sql: str) -> None:
    status, result = _run(client, sql)
    assert status == 200, result


@pytest.mark.usefixtures("normalized_tables")
def test_browse_pages_and_sorts_a_view_as_stored(client: TestClient) -> None:
    first = _browse(client, "course_enrollments", sort="academic_year", descending=True).json()
    second = _browse(client, "course_enrollments", sort="academic_year", page=2).json()
    _, counted = _run(client, "SELECT count(*) AS n FROM course_enrollments")

    assert first["total_rows"] == counted["rows"][0][0] > PAGE_SIZE
    assert len(first["rows"]) == PAGE_SIZE and first["page_count"] > 1
    years = [column["name"] for column in first["columns"]].index("academic_year")
    assert first["rows"][0][years] >= first["rows"][-1][years]
    assert second["page"] == 2 and second["descending"] is False
    assert "student_id" not in {column["name"] for column in first["columns"]}


@pytest.mark.usefixtures("normalized_tables")
@pytest.mark.parametrize(
    "table", ["student", "cohort_membership", 'organizations"; DROP TABLE x; --']
)
def test_browse_only_opens_views_an_analyst_can_read(client: TestClient, table: str) -> None:
    response = _browse(client, table)

    assert response.status_code == 404
    assert "isn't a table an analyst can read" in response.json()["error"]["message"]


@pytest.mark.usefixtures("normalized_tables")
def test_browse_refuses_a_sort_column_the_view_doesnt_have(client: TestClient) -> None:
    response = _browse(client, "organizations", sort="code; DROP TABLE x")

    assert response.status_code == 400


def _schema_names(client: TestClient, college: str) -> set[str]:
    response = client.get("/api/v1/sql/schema", params={"college": college})
    assert response.status_code == 200, response.json()
    return {table["name"] for table in response.json()["tables"]}


# Views every college sees: the PDP views, the app's own tables and any college's datasets.
_SHARED_VIEWS = {
    "organizations",
    *NORMALIZED_VIEWS,
    *APP_TABLE_VIEWS,
    *(view for view in COLLEGE_DATA_VIEWS if college_of(view) is None),
}


@pytest.mark.usefixtures("normalized_tables")
@pytest.mark.parametrize(
    ("college", "other"), [("example_a", "example_b"), ("example_b", "example_a")]
)
def test_the_schema_for_a_college_lists_its_views_and_the_shared_ones(
    client: TestClient, college: str, other: str
) -> None:
    names = _schema_names(client, college)

    own = {view for view in COLLEGE_DATA_VIEWS if college_of(view) == college}
    assert own and all(view.startswith(f"{college}_") for view in own)
    assert names == _SHARED_VIEWS | own
    assert not [name for name in names if name.startswith(f"{other}_")]


@pytest.mark.usefixtures("normalized_tables")
def test_a_college_with_no_datasets_of_its_own_sees_the_shared_views(client: TestClient) -> None:
    assert _schema_names(client, "mock") == _SHARED_VIEWS


def test_the_schema_refuses_an_unknown_college(client: TestClient) -> None:
    response = client.get("/api/v1/sql/schema", params={"college": "nowhere"})

    assert response.status_code == 422
    assert "nowhere" in response.json()["error"]["message"]


@pytest.mark.usefixtures("normalized_tables")
def test_browse_for_a_college_refuses_another_colleges_view(client: TestClient) -> None:
    refused = _browse(client, "example_b_event_attendance", college="example_a")
    own = _browse(client, "example_a_class_attendance", college="example_a")
    shared = _browse(client, "organizations", college="example_a")
    unknown = _browse(client, "organizations", college="nowhere")

    assert refused.status_code == 404
    assert "isn't a table an analyst can read" in refused.json()["error"]["message"]
    assert own.status_code == 200 and shared.status_code == 200
    assert unknown.status_code == 422


@pytest.mark.usefixtures("normalized_tables")
def test_a_query_may_still_name_another_colleges_view(client: TestClient) -> None:
    # The dropdown narrows what's listed. It doesn't stop a query.
    status, result = _run(client, "SELECT count(*) AS n FROM example_b_event_attendance")
    assert status == 200, result


@pytest.mark.usefixtures("normalized_tables")
def test_college_data_views_are_described_by_their_source(client: TestClient) -> None:
    schema = client.get("/api/v1/sql/schema").json()
    descriptions = {table["name"]: table["description"] for table in schema["tables"]}

    for view in COLLEGE_DATA_VIEWS:
        source = find_dataset(view)
        assert source is not None and source.description
        assert descriptions[view] == source.description
    assert descriptions["organizations"] == TABLE_DESCRIPTIONS["organizations"]
    browsed = _browse(client, "example_a_class_attendance").json()
    assert browsed["description"] == find_dataset("example_a_class_attendance").description
