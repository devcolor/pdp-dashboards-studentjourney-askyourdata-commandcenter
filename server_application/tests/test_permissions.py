"""Who can use what: the server refuses what a person's roles don't allow (app/core/access.py).

401 without a working session, 403 for a role without the permission. The check runs before the
request is read, so these send a made-up id for each path parameter and no body.
"""

import re
import uuid
from collections.abc import Callable
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, update

from app.core.access import Permission, Role
from app.main import app
from app.models.session import UserSession
from app.models.user import User
from app.schemas.dashboard import DASHBOARD_PERMISSIONS
from tests.database import with_session

EVERY_ROLE = set(Role)


def _dashboards(permission: Permission) -> Callable[[str, str], bool]:
    """The dashboards that need this permission."""
    paths = {
        f"/api/v1/dashboards/{name}"
        for name, needs in DASHBOARD_PERMISSIONS.items()
        if needs == permission
    }
    return lambda _, path: path in paths


def _every_endpoint() -> set[tuple[str, str]]:
    """Every endpoint the API's OpenAPI schema lists, as (method, path), with {…} where it takes
    an id."""
    paths = app.openapi()["paths"]
    return {(method.upper(), path) for path, operations in paths.items() for method in operations}


def _endpoints(belongs: Callable[[str, str], bool]) -> list[tuple[str, str]]:
    """The endpoints that `belongs(method, path)` to an area."""
    return sorted(endpoint for endpoint in _every_endpoint() if belongs(*endpoint))


def _with_ids(path: str) -> str:
    """The path with a made-up id for each parameter."""
    return re.sub(r"\{[^}]+\}", lambda _: str(uuid.uuid4()), path)


# Each area: its endpoints, and the roles whose permissions open it.
AREAS = {
    # command_center
    "Command Center and documents": (
        _endpoints(
            lambda _, path: path.startswith(("/api/v1/command-center", "/api/v1/documents"))
        ),
        {Role.SUPER_ADMIN},
    ),
    # workspace.query, workspace.upload and insights.edit, which the same two roles have
    "Analyst Workspace": (
        _endpoints(
            lambda method, path: (
                path.startswith(
                    (
                        "/api/v1/sql/",
                        "/api/v1/uploads",
                        "/api/v1/insight-categories",
                        "/api/v1/insights/",
                    )
                )
                or (method, path)
                in {("POST", "/api/v1/charts/query"), ("POST", "/api/v1/insights")}
            )
        ),
        {Role.ANALYST, Role.SUPER_ADMIN},
    ),
    # Askme with AI: given per person in AI Settings; these two roles have it by default
    # (test_ai_settings.py has giving and taking it).
    "Askme with AI": (
        _endpoints(lambda _, path: path.startswith("/api/v1/askme-with-ai")),
        {Role.ANALYST, Role.SUPER_ADMIN},
    ),
    # The dashboards, by page, as the plan's table has them.
    "Student Overview and Student Journey": (
        _endpoints(_dashboards(Permission.STUDENT_DASHBOARDS)),
        EVERY_ROLE,
    ),
    "Student Support dashboards": (
        _endpoints(_dashboards(Permission.STUDENT_SUPPORT_DASHBOARDS)),
        {Role.STUDENT_SUPPORT, Role.ANALYST, Role.SUPER_ADMIN},
    ),
    "Leadership dashboards": (
        _endpoints(_dashboards(Permission.LEADERSHIP_DASHBOARDS)),
        {Role.LEADERSHIP, Role.ANALYST, Role.SUPER_ADMIN},
    ),
    # share.create: making a link and revoking one (test_shared_pages.py has whose and which).
    "Share links": (
        _endpoints(
            lambda method, path: method == "POST" and path.startswith("/api/v1/shared-pages")
        ),
        EVERY_ROLE,
    ),
}
AREA_ROLES = [(area, role) for area in AREAS for role in Role]


def _answers(client: TestClient, area: str) -> dict[str, int]:
    endpoints, _ = AREAS[area]
    return {
        f"{method} {path}": client.request(method, _with_ids(path)).status_code
        for method, path in endpoints
    }


def test_each_area_has_the_endpoints_it_should() -> None:
    command_center, _ = AREAS["Command Center and documents"]
    workspace, _ = AREAS["Analyst Workspace"]
    assert len(command_center) >= 20
    assert {path.split("/")[3] for _, path in workspace} == {
        "sql",
        "uploads",
        "charts",
        "insights",
        "insight-categories",
    }
    # The AI review of the published insights is Insight Builder's.
    assert {("GET", "/api/v1/insights/review-status"), ("POST", "/api/v1/insights/review")} <= set(
        workspace
    )
    # Every dashboard is in exactly one area.
    dashboards = [
        path
        for name in (
            "Student Overview and Student Journey",
            "Student Support dashboards",
            "Leadership dashboards",
        )
        for _, path in AREAS[name][0]
    ]
    assert sorted(dashboards) == sorted(
        f"/api/v1/dashboards/{name}" for name in DASHBOARD_PERMISSIONS
    )
    # What everyone uses is in none: Ask, Top Insights, every chart's field names and the filters'
    # choices.
    open_endpoints = {
        ("POST", "/api/v1/askme/ask"),
        ("GET", "/api/v1/askme/insights"),
        ("GET", "/api/v1/charts/options"),
        ("GET", "/api/v1/dashboards/filter-options"),
    }
    assert not open_endpoints & {
        endpoint for endpoints, _ in AREAS.values() for endpoint in endpoints
    }


@pytest.mark.parametrize("area", AREAS)
def test_signed_out_gets_401_from_every_endpoint(anonymous_client: TestClient, area: str) -> None:
    answers = _answers(anonymous_client, area)
    assert set(answers.values()) == {401}, answers


@pytest.mark.parametrize(("area", "role"), AREA_ROLES)
def test_a_role_gets_past_the_check_or_403_everywhere_in_an_area(
    client_as: Callable[[Role], TestClient], area: str, role: Role
) -> None:
    _, allowed = AREAS[area]
    answers = set(_answers(client_as(role), area).values())

    if role in allowed:
        assert not {401, 403} & answers, answers
    else:
        assert answers == {403}, answers


def test_a_403_says_what_their_roles_dont_include(client_as: Callable[[Role], TestClient]) -> None:
    response = client_as(Role.LEADERSHIP).post("/api/v1/sql/query", json={})

    assert response.json()["error"] == {
        "status": 403,
        "code": "forbidden",
        "message": (
            "Your roles don't include this: SQL Playground, Table Explorer and Chart Studio."
        ),
        "path": "/api/v1/sql/query",
    }


@pytest.mark.parametrize("role", sorted(EVERY_ROLE))
def test_ask_top_insights_and_chart_options_stay_open_to_every_role(
    client_as: Callable[[Role], TestClient], role: Role
) -> None:
    their = client_as(role)

    assert their.get("/api/v1/charts/options").status_code == 200
    assert their.get("/api/v1/askme/insights").status_code == 200
    assert their.post(
        "/api/v1/askme/ask", json={"question": "How many students?"}
    ).status_code not in {
        401,
        403,
    }


def test_taking_away_super_admin_applies_on_the_next_request(
    client: TestClient, client_as: Callable[[Role], TestClient]
) -> None:
    admin = client_as(Role.SUPER_ADMIN)
    # The default client, a SuperAdmin too, alongside them.
    assert admin.get("/api/v1/command-center/access").status_code == 200
    assert client.get("/api/v1/command-center/access").status_code == 200

    async def demote(session) -> None:
        await session.execute(update(User).values(roles=["Analyst"]))
        await session.commit()

    with_session(demote)

    assert admin.get("/api/v1/command-center/access").status_code == 403


# --- Everything else needs signing in, and writes need the header (8d) ---

# Open without signing in. Everything else needs a working session.
PUBLIC = {
    ("GET", "/api/v1/health"),
    ("POST", "/api/v1/auth/sign-in"),
    ("POST", "/api/v1/auth/sign-out"),
    ("GET", "/api/v1/access-links/{token}"),
    ("POST", "/api/v1/access-links/{token}"),
    ("GET", "/api/v1/shared-pages/{token}"),
}
# For anyone signed in, whatever their roles.
SIGNED_IN = {
    ("GET", "/api/v1/me"),
    ("GET", "/api/v1/ai-status"),
    ("GET", "/api/v1/askme/insights"),
    ("POST", "/api/v1/askme/ask"),
    ("GET", "/api/v1/charts/options"),
    ("GET", "/api/v1/dashboards/filter-options"),
}


def test_every_endpoint_is_public_for_anyone_signed_in_or_in_an_area() -> None:
    """A new endpoint fails this until it's given a rule: public, anyone signed in, or an area's
    permission. Each is in exactly one."""
    in_areas = [endpoint for endpoints, _ in AREAS.values() for endpoint in endpoints]

    assert len(in_areas) == len(set(in_areas))
    assert not PUBLIC & SIGNED_IN and not (PUBLIC | SIGNED_IN) & set(in_areas)
    assert _every_endpoint() - PUBLIC - SIGNED_IN - set(in_areas) == set()


def test_signed_out_only_the_public_endpoints_answer(anonymous_client: TestClient) -> None:
    answers = {
        (method, path): anonymous_client.request(method, _with_ids(path)).status_code
        for method, path in _every_endpoint()
    }

    assert {endpoint for endpoint, code in answers.items() if code != 401} == PUBLIC, answers


@pytest.mark.parametrize("role", sorted(EVERY_ROLE))
def test_anyone_signed_in_uses_the_signed_in_endpoints(
    client_as: Callable[[Role], TestClient], role: Role
) -> None:
    their = client_as(role)
    answers = {
        f"{method} {path}": their.request(method, path).status_code for method, path in SIGNED_IN
    }

    assert not {401, 403} & set(answers.values()), answers


def test_a_write_without_the_header_is_refused_signing_in_too(
    anonymous_client: TestClient, client_as: Callable[[Role], TestClient]
) -> None:
    del anonymous_client.headers["X-Requested-By"]
    signed_in = client_as(Role.SUPER_ADMIN)
    del signed_in.headers["X-Requested-By"]

    sign_in = anonymous_client.post(
        "/api/v1/auth/sign-in", json={"email": "superadmin.1@college.edu", "password": "x"}
    )
    write = signed_in.patch("/api/v1/command-center/ai-settings", json={"ai_enabled": False})

    assert sign_in.status_code == write.status_code == 403
    assert sign_in.json()["error"]["message"] == (
        "A request that changes something needs the X-Requested-By header."
    )
    # Reading needs no header.
    assert signed_in.get("/api/v1/me").status_code == 200


def test_checking_the_api_is_up_doesnt_keep_a_session_going(
    client_as: Callable[[Role], TestClient],
) -> None:
    """The app checks /health every 30 seconds; if that counted as activity, an open tab would
    never let a session time out (SESSION_IDLE_MINUTES)."""
    their = client_as(Role.LEADERSHIP)
    # Within the idle timeout, and long enough ago that any request counting as activity notes it.
    earlier = datetime.now(UTC) - timedelta(minutes=30)

    async def last_seen(session, at: datetime | None = None) -> datetime:
        if at is not None:
            await session.execute(update(UserSession).values(last_seen_at=at))
            await session.commit()
        seen = await session.scalar(select(UserSession.last_seen_at))
        return seen if seen.tzinfo else seen.replace(tzinfo=UTC)  # SQLite keeps no time zone

    with_session(lambda session: last_seen(session, earlier))
    assert their.get("/api/v1/health").status_code == 200
    after_health = with_session(last_seen)
    assert their.get("/api/v1/me").status_code == 200
    after_me = with_session(last_seen)

    assert abs(after_health - earlier) < timedelta(seconds=1)
    assert after_me - earlier > timedelta(minutes=29)
