"""The roles, what each lets someone do, and the Roles & Access table drawn from them.

Each role is a set of permissions (ROLE_PERMISSIONS), and a person can do whatever any of their
roles allows: `permissions_for()` answers that, and the app's access checks call it.
Command Center › Roles & Access draws its table from the same permissions (ACCESS_AREAS), so the
table can never say one thing while the app does another.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from enum import StrEnum
from typing import Literal


class Role(StrEnum):
    STUDENT_SUPPORT = "StudentSupport"
    LEADERSHIP = "Leadership"
    ANALYST = "Analyst"
    SUPER_ADMIN = "SuperAdmin"


class Permission(StrEnum):
    """Something a role lets someone do. What every signed-in person can do needs none."""

    STUDENT_DASHBOARDS = "dashboards.student"
    STUDENT_SUPPORT_DASHBOARDS = "dashboards.student_support"
    LEADERSHIP_DASHBOARDS = "dashboards.leadership"
    SHARE = "share.create"
    QUERY_DATA = "workspace.query"
    UPLOAD_DATA = "workspace.upload"
    EDIT_INSIGHTS = "insights.edit"
    COMMAND_CENTER = "command_center"


# What each permission unlocks, in the words Roles & Access uses.
PERMISSION_LABELS: dict[Permission, str] = {
    Permission.STUDENT_DASHBOARDS: "Student Overview and Student Journey",
    Permission.STUDENT_SUPPORT_DASHBOARDS: "Student Support dashboards",
    Permission.LEADERSHIP_DASHBOARDS: "Leadership dashboards",
    Permission.SHARE: "Share a dashboard page by link or PDF",
    Permission.QUERY_DATA: "SQL Playground, Table Explorer and Chart Studio",
    Permission.UPLOAD_DATA: "Data Uploads",
    Permission.EDIT_INSIGHTS: "Student Insight Builder",
    Permission.COMMAND_CENTER: "Command Center, and revoking anyone's share link",
}

ROLE_PERMISSIONS: dict[Role, frozenset[Permission]] = {
    Role.STUDENT_SUPPORT: frozenset(
        {Permission.STUDENT_DASHBOARDS, Permission.STUDENT_SUPPORT_DASHBOARDS, Permission.SHARE}
    ),
    Role.LEADERSHIP: frozenset(
        {Permission.STUDENT_DASHBOARDS, Permission.LEADERSHIP_DASHBOARDS, Permission.SHARE}
    ),
    # Listed one by one, so a permission added later isn't given to Analysts by accident.
    Role.ANALYST: frozenset(
        {
            Permission.STUDENT_DASHBOARDS,
            Permission.STUDENT_SUPPORT_DASHBOARDS,
            Permission.LEADERSHIP_DASHBOARDS,
            Permission.SHARE,
            Permission.QUERY_DATA,
            Permission.UPLOAD_DATA,
            Permission.EDIT_INSIGHTS,
        }
    ),
    # SuperAdmins can do everything, including whatever is added later.
    Role.SUPER_ADMIN: frozenset(Permission),
}

ROLE_DESCRIPTIONS: dict[Role, str] = {
    Role.STUDENT_SUPPORT: (
        "Faculty and other student support staff: Student Overview, Student Journey and the"
        " Student Support dashboards"
    ),
    Role.LEADERSHIP: "Student Overview, Student Journey and the Leadership dashboards",
    Role.ANALYST: "All dashboards and the Analyst Workspace",
    Role.SUPER_ADMIN: (
        "All dashboards, the Analyst Workspace and the Command Center: invites people, sets roles,"
        " revokes access and sees all activity"
    ),
}


_ROLES_BY_NAME = {role.value: role for role in Role}


def permissions_for(roles: Iterable[str]) -> frozenset[Permission]:
    """Everything any of these roles allows, by name as stored ("Analyst"). A role that doesn't
    exist allows nothing."""
    granted: set[Permission] = set()
    for name in roles:
        role = _ROLES_BY_NAME.get(name)
        if role is not None:
            granted |= ROLE_PERMISSIONS[role]
    return frozenset(granted)


class AiFeature(StrEnum):
    """An AI switch given per person, on top of their roles: a column of `users` named by its
    value. Askme with AI is the one switch, opening every AI use: Analyst and What-If
    (app/services/ai_settings.py: AI_USES)."""

    ASKME_WITH_AI = "askme_with_ai"


AI_FEATURE_LABELS: dict[AiFeature, str] = {AiFeature.ASKME_WITH_AI: "Askme with AI"}


def ai_features_by_role(roles: Iterable[str]) -> bool:
    """Whether these roles come with Askme with AI: Analysts and SuperAdmins have it, and
    SuperAdmins always keep it. Anyone else can be given it."""
    return bool({Role.ANALYST, Role.SUPER_ADMIN} & set(roles))


@dataclass(frozen=True)
class AreaAccess:
    """Whether a role can use an area: yes, no, part of it (`detail` says which), undecided, or
    given per person (`detail` says whether the role has it by default)."""

    level: Literal["yes", "no", "part", "to-decide", "per-person"]
    detail: str | None = None


@dataclass(frozen=True)
class AccessArea:
    area: str
    access: dict[Role, AreaAccess]
    # The sidebar group it sits under, when the group has more than one row. A group named like an
    # area (Command Center) sits under that area's own row.
    group: str | None = None


def _area(name: str, needs: tuple[Permission, ...], group: str | None = None) -> AccessArea:
    """A row of Roles & Access. With no `needs`, everyone signed in can use it. A role with every
    permission it needs has "yes", with none "no", and with some "part", naming those it has."""
    access = {}
    for role in Role:
        has = [permission for permission in needs if permission in ROLE_PERMISSIONS[role]]
        if len(has) == len(needs):
            access[role] = AreaAccess("yes")
        elif not has:
            access[role] = AreaAccess("no")
        else:
            access[role] = AreaAccess("part", ", ".join(PERMISSION_LABELS[each] for each in has))
    return AccessArea(name, access, group)


def _ai_feature_area(feature: AiFeature) -> AccessArea:
    """A row of Roles & Access for an AI feature: SuperAdmins always have it, and the others have
    it per person, by default or only once given."""
    access = {}
    for role in Role:
        if role == Role.SUPER_ADMIN:
            access[role] = AreaAccess("yes")
        else:
            default = ai_features_by_role([role])
            access[role] = AreaAccess("per-person", "By default" if default else "If given")
    return AccessArea(AI_FEATURE_LABELS[feature], access, ASK_YOUR_DATA)


# The sidebar groups with more than one row here.
DASHBOARDS = "Dashboards & Metrics"
ASK_YOUR_DATA = "Ask Your Data"
COMMAND_CENTER = "Command Center"

# In the sidebar's order, so the table reads like the app.
ACCESS_AREAS: list[AccessArea] = [
    _area("Student Overview", (Permission.STUDENT_DASHBOARDS,), DASHBOARDS),
    _area("Student Support", (Permission.STUDENT_SUPPORT_DASHBOARDS,), DASHBOARDS),
    _area("Leadership", (Permission.LEADERSHIP_DASHBOARDS,), DASHBOARDS),
    _area("Student Journey", (Permission.STUDENT_DASHBOARDS,)),
    # Askme finds a saved Student Insight: plain queries, no LLM, so it costs almost nothing and
    # stays open to everyone. Askme with AI, every AI feature, is given per person in AI Settings.
    _area("Askme", (), ASK_YOUR_DATA),
    *(_ai_feature_area(feature) for feature in AiFeature),
    _area(
        "Analyst Workspace",
        (Permission.QUERY_DATA, Permission.UPLOAD_DATA, Permission.EDIT_INSIGHTS),
    ),
    _area(COMMAND_CENTER, (Permission.COMMAND_CENTER,)),
    # A part of Command Center: no one edits their own profile, a SuperAdmin changes names, emails
    # and roles in People Directory.
    _area("User Profile Settings", (Permission.COMMAND_CENTER,), COMMAND_CENTER),
]
