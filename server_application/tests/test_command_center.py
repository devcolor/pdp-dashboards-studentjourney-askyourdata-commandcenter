"""Command Center: the roles, what each lets someone do, and its switch."""

from fastapi.testclient import TestClient

from app.core.access import ROLE_PERMISSIONS, Permission, Role, permissions_for

ROLES = ["StudentSupport", "Leadership", "Analyst", "SuperAdmin"]


def test_access_lists_every_role_in_order_with_what_it_can_use(client: TestClient) -> None:
    response = client.get("/api/v1/command-center/access")

    assert response.status_code == 200, response.text
    access = response.json()
    assert [role["name"] for role in access["roles"]] == ROLES
    assert all(role["description"] for role in access["roles"])
    assert all(list(area["access"]) == ROLES for area in access["areas"])
    by_area = {area["area"]: area["access"] for area in access["areas"]}
    assert [(area["group"], area["area"]) for area in access["areas"]] == [
        ("Dashboards & Metrics", "Student Overview"),
        ("Dashboards & Metrics", "Student Support"),
        ("Dashboards & Metrics", "Leadership"),
        (None, "Student Journey"),
        ("Ask Your Data", "Askme"),
        ("Ask Your Data", "Askme with AI"),
        (None, "Analyst Workspace"),
        (None, "Command Center"),
        ("Command Center", "User Profile Settings"),
    ]

    def allowed(area: str) -> list[str]:
        return [role for role, each in by_area[area].items() if each["level"] == "yes"]

    def levels(area: str) -> list[tuple[str, str | None]]:
        return [(each["level"], each["detail"]) for each in by_area[area].values()]

    assert allowed("Student Overview") == ROLES
    assert allowed("Student Journey") == ROLES
    assert allowed("Student Support") == ["StudentSupport", "Analyst", "SuperAdmin"]
    assert allowed("Leadership") == ["Leadership", "Analyst", "SuperAdmin"]
    assert allowed("Askme") == ROLES
    assert allowed("Analyst Workspace") == ["Analyst", "SuperAdmin"]
    assert allowed("User Profile Settings") == allowed("Command Center") == ["SuperAdmin"]
    assert by_area["Analyst Workspace"]["Leadership"] == {"level": "no", "detail": None}
    # Given per person: Analysts by default, SuperAdmins always, anyone else once given.
    per_person = [
        ("per-person", "If given"),
        ("per-person", "If given"),
        ("per-person", "By default"),
        ("yes", None),
    ]
    assert levels("Askme with AI") == per_person


def test_each_role_has_exactly_its_permissions() -> None:
    assert {
        Role.STUDENT_SUPPORT: {
            Permission.STUDENT_DASHBOARDS,
            Permission.STUDENT_SUPPORT_DASHBOARDS,
            Permission.SHARE,
        },
        Role.LEADERSHIP: {
            Permission.STUDENT_DASHBOARDS,
            Permission.LEADERSHIP_DASHBOARDS,
            Permission.SHARE,
        },
        Role.ANALYST: {
            Permission.STUDENT_DASHBOARDS,
            Permission.STUDENT_SUPPORT_DASHBOARDS,
            Permission.LEADERSHIP_DASHBOARDS,
            Permission.SHARE,
            Permission.QUERY_DATA,
            Permission.UPLOAD_DATA,
            Permission.EDIT_INSIGHTS,
        },
        Role.SUPER_ADMIN: set(Permission),
    } == ROLE_PERMISSIONS


def test_a_person_can_do_whatever_any_of_their_roles_allows() -> None:
    assert Permission.LEADERSHIP_DASHBOARDS in permissions_for(["Leadership"])
    assert Permission.STUDENT_SUPPORT_DASHBOARDS not in permissions_for(["Leadership"])
    assert Permission.STUDENT_SUPPORT_DASHBOARDS in permissions_for(
        ["Leadership", "StudentSupport"]
    )
    assert permissions_for(["Leadership", "Analyst"]) == ROLE_PERMISSIONS[Role.ANALYST]
    assert not permissions_for([])
    assert not permissions_for(["Guest"])  # a role that doesn't exist


def test_only_super_admins_can_use_command_center(client: TestClient) -> None:
    access = client.get("/api/v1/command-center/access").json()

    command_center = next(area for area in access["areas"] if area["area"] == "Command Center")
    allowed = [role for role, each in command_center["access"].items() if each["level"] == "yes"]
    assert allowed == ["SuperAdmin"]
