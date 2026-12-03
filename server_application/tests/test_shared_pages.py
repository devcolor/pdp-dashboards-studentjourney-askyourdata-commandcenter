"""Sharing a dashboard page by link: frozen numbers, only the page's own tabs, links that expire."""

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from app.core.access import Role
from app.core.config import settings
from app.mock_data.college_samples import write_samples
from app.schemas.dashboard import DASHBOARD_PAGES
from tests.database import execute, fetch_mappings, logged

SHARE = {
    "page": "Leadership",
    "dashboards": ["leadership", "leadership-persistence-retention"],
    "filters": {"organization": "EXAMPLE_B", "cohort_year": 2022},
}


def _share(client: TestClient, payload: dict) -> dict:
    response = client.post("/api/v1/shared-pages", json=payload)
    assert response.status_code == 201, response.text
    return response.json()


@pytest.mark.usefixtures("normalized_tables")
def test_a_link_opens_the_numbers_the_page_showed(client: TestClient) -> None:
    created = _share(client, SHARE)

    shared = client.get(f"/api/v1/shared-pages/{created['token']}").json()
    live = client.get(
        "/api/v1/dashboards/leadership", params={"organization": "EXAMPLE_B", "cohort_year": 2022}
    ).json()

    assert (shared["page"], shared["college"]) == ("Leadership", "Example College B")
    assert [tab["label"] for tab in shared["tabs"]] == ["Overview", "Persistence and retention"]
    # The same numbers, less its small groups (below).
    snapshot = shared["tabs"][0]["dashboard"]
    assert (snapshot["student_count"], snapshot["stats"]) == (live["student_count"], live["stats"])
    assert [panel["title"] for panel in snapshot["panels"]] == [p["title"] for p in live["panels"]]
    assert shared["filters"]["cohort_year"] == 2022
    assert shared["data_updated_at"] is not None
    expires_in = datetime.fromisoformat(shared["expires_at"]) - datetime.now(UTC)
    assert timedelta(days=settings.SHARED_PAGE_DAYS - 1) < expires_in
    assert expires_in <= timedelta(days=settings.SHARED_PAGE_DAYS)
    log = logged()
    assert [row["action"] for row in log] == ["shared_page.created", "shared_page.opened"]
    assert {row["subject_id"] for row in log} != {created["token"]}  # its id, never its token
    assert {(row["actor_label"], row["organization"]) for row in log} == {
        ("Test SuperAdmin", "EXAMPLE_B")
    }


@pytest.mark.usefixtures("normalized_tables")
def test_links_are_long_random_tokens(client: TestClient) -> None:
    tokens = {_share(client, SHARE)["token"] for _ in range(3)}

    assert len(tokens) == 3
    assert all(len(token) >= 40 for token in tokens)


@pytest.mark.parametrize(
    ("payload", "message"),
    [
        (SHARE | {"page": "Payroll"}, "no page called"),
        (SHARE | {"dashboards": ["student-support"]}, "isn't on the Leadership page"),
    ],
)
def test_only_a_pages_own_tabs_can_be_shared(
    client: TestClient, payload: dict, message: str
) -> None:
    response = client.post("/api/v1/shared-pages", json=payload)

    assert response.status_code == 400
    assert message in response.json()["error"]["message"]


def test_sharing_needs_at_least_one_tab(client: TestClient) -> None:
    assert client.post("/api/v1/shared-pages", json=SHARE | {"dashboards": []}).status_code == 422


def test_an_unknown_link_is_not_found(client: TestClient) -> None:
    assert client.get("/api/v1/shared-pages/not-a-real-token").status_code == 404


@pytest.mark.usefixtures("normalized_tables")
def test_an_expired_link_stops_working(client: TestClient) -> None:
    token = _share(client, SHARE)["token"]
    yesterday = (datetime.now(UTC) - timedelta(days=1)).isoformat()
    execute(f"UPDATE shared_pages SET expires_at = '{yesterday}' WHERE token = '{token}'")

    assert client.get(f"/api/v1/shared-pages/{token}").status_code == 404


@pytest.mark.usefixtures("normalized_tables")
def test_a_revoked_link_stops_working_at_once(client: TestClient) -> None:
    created = _share(client, SHARE)
    shared_page_id = fetch_mappings("SELECT id FROM shared_pages")[0]["id"]

    revoked = client.post(f"/api/v1/shared-pages/{shared_page_id}/revoke")
    again = client.post(f"/api/v1/shared-pages/{shared_page_id}/revoke")

    assert revoked.status_code == again.status_code == 204
    assert client.get(f"/api/v1/shared-pages/{created['token']}").status_code == 404
    assert [row["action"] for row in logged()] == ["shared_page.created", "shared_page.revoked"]
    unknown = "019a0000-0000-7000-8000-000000000000"
    assert client.post(f"/api/v1/shared-pages/{unknown}/revoke").status_code == 404


# Who can share and revoke (8c): what their roles open, and their own links.


def _person_id(email_start: str) -> str:
    return str(fetch_mappings(f"SELECT id FROM users WHERE email LIKE '{email_start}%'")[0]["id"])


def test_signed_out_nobody_shares_or_revokes(anonymous_client: TestClient) -> None:
    unknown = "019a0000-0000-7000-8000-000000000000"

    assert anonymous_client.post("/api/v1/shared-pages", json=SHARE).status_code == 401
    assert anonymous_client.post(f"/api/v1/shared-pages/{unknown}/revoke").status_code == 401


def test_a_page_their_roles_dont_open_cant_be_shared(client_as) -> None:
    response = client_as(Role.STUDENT_SUPPORT).post("/api/v1/shared-pages", json=SHARE)

    assert response.status_code == 403
    assert response.json()["error"]["message"] == (
        "You can't share the Leadership page: your roles don't include Leadership dashboards."
    )
    assert fetch_mappings("SELECT id FROM shared_pages") == []


@pytest.mark.usefixtures("normalized_tables")
def test_a_page_their_roles_open_is_shared_under_their_name(client_as) -> None:
    support = client_as(Role.STUDENT_SUPPORT)
    page = {
        "page": "Student Support",
        "dashboards": ["student-support"],
        "filters": {"organization": "EXAMPLE_B"},
    }

    created = _share(support, page)

    [row] = fetch_mappings("SELECT created_by, created_by_id FROM shared_pages")
    assert row["created_by"] == "Test StudentSupport"
    # Compared as UUIDs: raw SQL gives an object on PostgreSQL, 32 hex digits on SQLite.
    assert uuid.UUID(str(row["created_by_id"])) == uuid.UUID(_person_id("studentsupport."))
    assert created["token"]


@pytest.mark.usefixtures("normalized_tables")
def test_only_the_person_who_made_a_link_or_a_super_admin_can_revoke_it(
    client_as, anonymous_client: TestClient
) -> None:
    maker, other = client_as(Role.LEADERSHIP), client_as(Role.ANALYST)
    first, second = _share(maker, SHARE), _share(maker, SHARE)
    ids = {row["token"]: row["id"] for row in fetch_mappings("SELECT id, token FROM shared_pages")}

    refused = other.post(f"/api/v1/shared-pages/{ids[first['token']]}/revoke")
    by_maker = maker.post(f"/api/v1/shared-pages/{ids[first['token']]}/revoke")
    by_super_admin = client_as(Role.SUPER_ADMIN).post(
        f"/api/v1/shared-pages/{ids[second['token']]}/revoke"
    )

    assert refused.status_code == 403
    assert refused.json()["error"]["message"] == (
        "Only the person who made this link, or a SuperAdmin, can revoke it."
    )
    assert by_maker.status_code == by_super_admin.status_code == 204
    # Opening a link needs no sign-in; a revoked one is gone for everyone.
    assert anonymous_client.get(f"/api/v1/shared-pages/{first['token']}").status_code == 404


@pytest.mark.usefixtures("normalized_tables")
def test_a_link_with_no_maker_only_a_super_admin_can_revoke(
    client: TestClient, client_as, anonymous_client: TestClient
) -> None:
    # The default client is a stand-in with no row in users: its link has no maker, like the links
    # made before sign-in was enforced.
    created = _share(client, SHARE)
    [row] = fetch_mappings("SELECT id, created_by_id FROM shared_pages")
    assert row["created_by_id"] is None

    refused = client_as(Role.LEADERSHIP).post(f"/api/v1/shared-pages/{row['id']}/revoke")
    assert anonymous_client.get(f"/api/v1/shared-pages/{created['token']}").status_code == 200
    revoked = client_as(Role.SUPER_ADMIN).post(f"/api/v1/shared-pages/{row['id']}/revoke")

    assert refused.status_code == 403
    assert revoked.status_code == 204


# Small groups: a shared link holds no number about a group of 10 or fewer students.

HIDDEN_AT_OR_BELOW = 10
# Re-admitted students at Example College A: 87 of them, so groups of 1 to 10 on every page.
SMALL_GROUPS = {"organization": "EXAMPLE_A", "enrollment_type": "Re-Admit"}


def _items(dashboard: dict) -> list[dict]:
    """Every breakdown and progress item, in panel order."""
    items = []
    for panel in dashboard["panels"]:
        items += panel.get("items", [])
        items += [item for group in panel.get("groups", []) for item in group["items"]]
    return items


def _open_shared(client: TestClient, anonymous_client: TestClient, payload: dict) -> dict:
    """Shared by a signed-in person, opened by someone who isn't."""
    response = anonymous_client.get(f"/api/v1/shared-pages/{_share(client, payload)['token']}")
    assert response.status_code == 200, response.text
    return response.json()


def _whole_page(page: str) -> dict:
    return {
        "page": page,
        "dashboards": [name for _, name in DASHBOARD_PAGES[page]],
        "filters": SMALL_GROUPS,
    }


def _compare(live: dict, snapshot: dict) -> tuple[int, int]:
    """Asserts each item, column and trend point in `snapshot` is either `live`'s, unchanged, or
    hidden with no number. Returns how many were kept and how many hidden."""
    kept, hidden = _compare_cells(live, snapshot, ("columns", "trend"))
    for live_stat, stat in zip(live["stats"], snapshot["stats"], strict=True):
        count = live_stat["student_count"]
        if live_stat["value"] == "—":
            assert stat == live_stat  # no number to hide
        elif count > HIDDEN_AT_OR_BELOW:
            assert stat == live_stat, stat
            kept += 1
        else:
            _assert_stat_hidden(stat)
            hidden += 1
    for live_item, item in zip(_items(live), _items(snapshot), strict=True):
        count = live_item.get("student_count")
        if count is not None and count > HIDDEN_AT_OR_BELOW:
            assert item == live_item, item
            kept += 1
        else:
            assert item["hidden"] is True, item
            assert (item["value"], item["student_count"]) == (None, None)
            assert item["display"] == "10 or fewer students"
            hidden += 1
    return kept, hidden


def _compare_cells(live: dict, snapshot: dict, kinds: tuple[str, ...]) -> tuple[int, int]:
    """The same for the columns or trend points of panels of `kinds`: a value per row and series,
    with its count beside the rows."""
    kept = hidden = 0
    cells = [
        (a, b)
        for a, b in zip(live["panels"], snapshot["panels"], strict=True)
        if a["kind"] in kinds
    ]
    for live_panel, panel in cells:
        keys = [series["key"] for series in live_panel["series"]]
        x_key = live_panel["x_key"]
        for live_row, row, live_counts, counts in zip(
            live_panel["rows"],
            panel["rows"],
            live_panel["student_counts"],
            panel["student_counts"],
            strict=True,
        ):
            small = [k for k in keys if live_counts.get(k, 0) <= HIDDEN_AT_OR_BELOW]
            for key in keys:
                if key in small:
                    assert row[key] is None and key not in counts, (panel["title"], row)
                    assert {"category": row[x_key], "series": key} in panel["hidden"]
                    assert "10 or fewer students" in panel["caption"]
                else:
                    assert (row[key], counts[key]) == (live_row[key], live_counts[key])
            # A row with a column left out keeps no counts or words about them, e.g. "4 students".
            assert row == ({x_key: row[x_key], **{k: row[k] for k in keys}} if small else live_row)
            kept, hidden = kept + len(keys) - len(small), hidden + len(small)
    return kept, hidden


def _check_page(client: TestClient, shared: dict) -> None:
    assert shared["hidden_group_size"] == HIDDEN_AT_OR_BELOW
    assert shared["privacy_rule"] == "Groups of 10 or fewer students are left out."
    kept = hidden = 0
    for tab in shared["tabs"]:
        name = tab["dashboard"]["name"]
        live = client.get(f"/api/v1/dashboards/{name}", params=SMALL_GROUPS).json()
        tab_kept, tab_hidden = _compare(live, tab["dashboard"])
        kept, hidden = kept + tab_kept, hidden + tab_hidden
    assert kept and hidden, "the bundled data should give both"


@pytest.mark.usefixtures("normalized_tables")
@pytest.mark.parametrize("page", ["Student Overview", "Student Support", "Leadership"])
def test_a_shared_page_leaves_out_every_group_of_10_or_fewer(
    client: TestClient, anonymous_client: TestClient, page: str
) -> None:
    _check_page(client, _open_shared(client, anonymous_client, _whole_page(page)))


@pytest.fixture
def college_samples(tutoring_uploaded: None, tmp_path, client_as) -> None:
    """Every college dataset's sample, uploaded as an Analyst would, so Student Journey has data.
    tutoring_uploaded points uploads at a temporary folder."""
    analyst = client_as(Role.ANALYST)
    for dataset, path in write_samples(tmp_path / "samples").items():
        college = "_".join(dataset.split("_")[:2])
        report = analyst.post(
            "/api/v1/uploads",
            data={"college": college, "dataset": dataset},
            files={"file": (path.name, path.read_bytes(), "text/csv")},
        ).json()
        assert report["passed"] and report["loaded"], report["errors"]


@pytest.mark.usefixtures("normalized_tables", "college_samples")
@pytest.mark.parametrize(
    "more_filters",
    # Orientation and Class attendance are Example College A's; Activities, Example College B's,
    # where one cohort gives groups of 5, 7 and exactly 10.
    [{}, {"organization": "EXAMPLE_B", "cohort_year": 2022}],
)
def test_student_journey_leaves_out_small_columns_and_meters(
    client: TestClient, anonymous_client: TestClient, more_filters: dict, monkeypatch
) -> None:
    for key, value in more_filters.items():
        monkeypatch.setitem(SMALL_GROUPS, key, value)
    _check_page(client, _open_shared(client, anonymous_client, _whole_page("Student Journey")))


@pytest.mark.usefixtures("normalized_tables")
def test_a_view_of_10_or_fewer_students_cant_be_shared(client: TestClient) -> None:
    few = SMALL_GROUPS | {"cohort_year": 2022, "gender": "Male"}
    live = client.get("/api/v1/dashboards/leadership", params=few).json()
    assert 0 < live["student_count"] <= HIDDEN_AT_OR_BELOW  # a real handful, not nobody

    response = client.post(
        "/api/v1/shared-pages", json=_whole_page("Leadership") | {"filters": few}
    )

    assert response.status_code == 400
    assert response.json()["error"]["message"] == (
        "Too few students to share: 10 or fewer match these filters."
    )
    assert fetch_mappings("SELECT id FROM shared_pages") == []


# Trend points: a 1-student cohort can't plot as 0% or 100% on a link.


@pytest.mark.usefixtures("normalized_tables")
@pytest.mark.parametrize("page", ["Student Overview", "Student Support", "Leadership"])
def test_a_shared_trend_leaves_out_every_point_of_10_or_fewer(
    client: TestClient, anonymous_client: TestClient, page: str
) -> None:
    # Re-admitted women at Example College A: about 7 a cohort, so small points on every trend.
    small_cohorts = SMALL_GROUPS | {"gender": "Female"}
    shared = _open_shared(client, anonymous_client, _whole_page(page) | {"filters": small_cohorts})
    kept = hidden = 0
    for tab in shared["tabs"]:
        name = tab["dashboard"]["name"]
        live = client.get(f"/api/v1/dashboards/{name}", params=small_cohorts).json()
        tab_kept, tab_hidden = _compare_cells(live, tab["dashboard"], ("trend",))
        kept, hidden = kept + tab_kept, hidden + tab_hidden
    assert kept and hidden, "the bundled data should give both"


# Stat tiles: a tile over a group of 10 or fewer says no more than the panel beside it.


def _stats(dashboard: dict) -> dict[str, dict]:
    return {stat["label"]: stat for stat in dashboard["stats"]}


def _assert_stat_hidden(stat: dict) -> None:
    assert stat == {
        "label": stat["label"],
        "value": "10 or fewer students",
        "detail": "",
        "student_count": None,
        "hidden": True,
    }


@pytest.mark.usefixtures("normalized_tables")
def test_a_shared_page_hides_stat_tiles_about_10_or_fewer_completers(
    client: TestClient, anonymous_client: TestClient
) -> None:
    # Example College A's 2024 cohort: about 60 students, a handful of them completers.
    few_completers = {"organization": "EXAMPLE_A", "cohort_year": 2024}
    live = client.get(
        "/api/v1/dashboards/leadership-time-to-completion", params=few_completers
    ).json()
    pie = next(panel for panel in live["panels"] if panel["kind"] == "pie")
    completers = next(i for i in pie["items"] if i["label"] == "Earned a credential")
    assert 0 < completers["student_count"] <= HIDDEN_AT_OR_BELOW
    assert live["student_count"] > HIDDEN_AT_OR_BELOW

    shared = _open_shared(
        client,
        anonymous_client,
        {
            "page": "Leadership",
            "dashboards": ["leadership-time-to-completion"],
            "filters": few_completers,
        },
    )
    stats, live_stats = _stats(shared["tabs"][0]["dashboard"]), _stats(live)

    # The average and the share within 3 years are about the completers alone.
    time_to_credential = live["stats"][0]["label"]
    for label in (time_to_credential, "Within 3 years"):
        _assert_stat_hidden(stats[label])
    # The share who earned one, and the head count, rest on every student in the view.
    for label in ("Earned a credential", "Students"):
        assert stats[label] == live_stats[label]

    # So does every bar of the average by student group, and its all-students marker.
    by_group = next(
        p for p in shared["tabs"][0]["dashboard"]["panels"] if p["kind"] == "grouped_bars"
    )
    items = [item for group in by_group["groups"] for item in group["items"]]
    assert items and all(item["hidden"] and item["value"] is None for item in items)
    assert (by_group["reference"], by_group["reference_display"]) == (None, None)


@pytest.mark.usefixtures("normalized_tables", "tutoring_uploaded")
def test_a_shared_page_hides_stat_tiles_about_10_or_fewer_tutored_students(
    client: TestClient, anonymous_client: TestClient
) -> None:
    # Example College A's 2020 cohort: the tutored side of the comparison is a handful.
    few_tutored = {"organization": "EXAMPLE_A", "cohort_year": 2020}
    shared = _open_shared(
        client,
        anonymous_client,
        {
            "page": "Student Journey",
            "dashboards": ["student-journey-tutoring"],
            "filters": few_tutored,
        },
    )["tabs"][0]["dashboard"]
    by_tutoring = next(panel for panel in shared["panels"] if panel["kind"] == "columns")
    assert {"category": "Tutored", "series": "math"} in by_tutoring["hidden"]

    stats = list(_stats(shared).values())
    tutored, not_tutored, difference = stats[1], stats[2], stats[3]
    _assert_stat_hidden(tutored)
    _assert_stat_hidden(difference)
    # The other side is large enough, and the share tutored rests on everyone.
    assert not not_tutored["hidden"] and not_tutored["student_count"] > HIDDEN_AT_OR_BELOW
    assert not stats[0]["hidden"]


# Notes: a note under a chart says nothing about a group the chart leaves out.


@pytest.mark.usefixtures("normalized_tables", "college_samples")
def test_a_shared_page_says_nothing_in_its_notes_about_a_group_it_leaves_out(
    client: TestClient, anonymous_client: TestClient
) -> None:
    # Women in Example College A's 2021 cohort: one of them skipped the orientation survey, and
    # didn't come back, which the live note says (0%).
    filters = {"organization": "EXAMPLE_A", "cohort_year": 2021, "gender": "Female"}
    live = client.get("/api/v1/dashboards/student-journey-orientation", params=filters).json()
    panel = next(p for p in live["panels"] if p["title"] in live["notes"][-1])
    no_survey = panel["student_counts"][[r["band"] for r in panel["rows"]].index("No survey")]
    assert max(no_survey.values()) <= HIDDEN_AT_OR_BELOW
    assert any("No survey" in note and "(0%)" in note for note in live["notes"])

    shared = _open_shared(
        client,
        anonymous_client,
        {
            "page": "Student Journey",
            "dashboards": ["student-journey-orientation"],
            "filters": filters,
        },
    )["tabs"][0]["dashboard"]

    assert not any("No survey" in note for note in shared["notes"])
    shared_panel = next(p for p in shared["panels"] if p["title"] == panel["title"])
    assert "No survey" in shared_panel["caption"]  # named only as left out
