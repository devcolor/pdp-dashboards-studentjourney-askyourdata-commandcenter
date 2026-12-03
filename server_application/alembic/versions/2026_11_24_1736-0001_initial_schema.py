"""initial schema: every table, the starter insights and the SQL workspace's analyst schema

One migration makes a fresh database, PostgreSQL or SQLite, as the app's models describe it. It
replaces the history that built the schema step by step; there are no older databases to upgrade.

What PostgreSQL has and SQLite doesn't: the pgvector extension and the documents' vector column and
HNSW index, UUIDv7 ids made by the database (SQLite gets ids from Python), and the `analyst` schema
for the SQL workspace (on SQLite the workspace is unavailable).

The normalized tables and the views on them belong to the data pipeline, not to migrations
(app/mock_data/analyst_views.py). So do the analyst views of the college data tables.

Revision ID: 0001
Revises:
Create Date: 2026-11-24 17:36:49.897326

"""

import uuid
from collections.abc import Sequence
from typing import Any

import sqlalchemy as sa
from pgvector.sqlalchemy import VECTOR
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0001"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

STARTER = "starter"
CATEGORIES = ["Retention & Persistence", "Gateway Courses", "Credits & Completion"]

# Every college shares one library: an insight never names a college. A strategy is catalog ids
# the chart builder writes SQL from (app/services/charts.py), with its small-group guard. What it
# can't build is handwritten SQL, with {college} filled in when it runs and the same guard.
MIN_GROUP_SIZE = 10  # as app/services/chart_catalog.py; migrations don't import the app


def _strategy(*measures: str, split_by: str | None = None) -> dict[str, Any]:
    """Measures by cohort year: a line, unless a split's groups need columns."""
    return {
        "measures": list(measures),
        "across": "cohort_year",
        "split_by": split_by,
        "kind": None if split_by else "line",
    }


def _guarded(value: str) -> str:
    return f"CASE WHEN count(*) >= {MIN_GROUP_SIZE} THEN {value} END"


_COURSE_CREDIT_COMPLETION = _guarded(
    "round(sum(number_of_credits_earned)::numeric "
    "/ nullif(sum(number_of_credits_attempted), 0)::numeric * 100)"
)
_COURSE_FIELDS = ["Academic year", "Credits attempted", "Credits completed"]
_COURSE_NOTE = f"Groups under {MIN_GROUP_SIZE} course enrollments are left out."

_COMPLETION = "Credit completion, year 1"
_ENGLISH = "Gateway English, year 1"
_MATH = "Gateway math, year 1"

# In the colleges' priority order within each category. Each is (category, definition).
INSIGHTS: list[tuple[str, dict[str, Any]]] = [
    (
        "Credits & Completion",
        {
            "question": "What are our course completion and persistence rates?",
            "title": "Credit completion and persistence, by cohort",
            "keywords": [
                "course completion",
                "completion and persistence",
                "completion rate",
                "persistence rate",
            ],
            "bullets": [
                f"Credit completion ranged from {{min:{_COMPLETION}}} to {{max:{_COMPLETION}}}, "
                "while persistence ranged from {min:Persistence} to {max:Persistence}.",
                f"In the {{latest_x}} cohort: credit completion {{latest:{_COMPLETION}}}, "
                "persistence {latest:Persistence}.",
            ],
            "chart": _strategy("credit_completion", "persistence"),
        },
    ),
    (
        "Retention & Persistence",
        {
            "question": "How many of our students stayed enrolled term-to-term?",
            "title": "Students who stayed enrolled term to term",
            "keywords": [
                "term-to-term",
                "term to term",
                "stayed enrolled",
                "enrolled again",
                "next term",
            ],
            "bullets": [
                "{latest} of the previous term's students enrolled again in {latest_x}.",
                "Across terms, it ranged from {min} to {max}.",
            ],
            "sql": {
                "sql_query": f"""SELECT CASE academic_term WHEN 'FALL' THEN 'Spr ' ELSE 'Fall ' END
         || right(academic_year, 2) AS x,
       {_guarded("round(100.0 * avg(enrolled_next_term::int))")} AS value
FROM term_enrollments
WHERE organization = {{college}} AND academic_year BETWEEN '2021-22' AND '2024-25'
GROUP BY academic_year, academic_term
ORDER BY academic_year, academic_term;""",
                "kind": "line",
                "x_label": "Term enrolled again",
                "value_label": "Enrolled again",
                "unit": "%",
                "fields": ["Academic year", "Academic term", "Enrolled the next term"],
                "notes": [f"Terms with fewer than {MIN_GROUP_SIZE} students are left out."],
            },
        },
    ),
    (
        "Retention & Persistence",
        {
            "question": "Which students persisted, and which stopped out?",
            "title": "Persisted or stopped out, by cohort",
            "keywords": ["stopped out", "stop out", "stop-out", "persisted vs", "who persisted"],
            "bullets": [
                "Averaged across cohorts, {mean:Persistence} persisted "
                "and {mean:Stopped out} stopped out.",
                "In the {latest_x} cohort, {latest:Persistence} persisted: "
                "{change:Persistence} since {first_x}.",
            ],
            "chart": _strategy("persistence", "stopped_out"),
        },
    ),
    (
        "Gateway Courses",
        {
            "question": "How many students complete gateway math and English?",
            "title": "Gateway completion in year 1, by cohort",
            "keywords": ["gateway", "english", "math"],
            "bullets": [
                f"In the {{latest_x}} cohort, {{latest:{_ENGLISH}}} completed gateway English "
                f"in year 1 and {{latest:{_MATH}}} gateway math.",
                f"The gap between English and math ranged from {{gap_range:{_ENGLISH}|{_MATH}}} "
                "across cohorts.",
            ],
            "chart": _strategy("gateway_english", "gateway_math"),
        },
    ),
    (
        "Retention & Persistence",
        {
            "question": "What are our persistence and retention rates?",
            "title": "Persistence and retention, by cohort",
            "keywords": ["persistence", "retention", "persist", "retain", "continuing"],
            "bullets": [
                "Persistence ran {gap_range:Persistence|Retention} "
                "above retention: students who continued at another college.",
                "Retention was {latest:Retention} in the {latest_x} cohort, "
                "{change:Retention} since {first_x}.",
            ],
            "chart": _strategy("persistence", "retention"),
        },
    ),
    (
        "Credits & Completion",
        {
            "question": "How do new and transfer students compare on first-year credit completion?",
            "title": "First-year credit completion, new and transfer",
            "keywords": [
                "credit completion",
                "first-year credit",
                "first year credit",
                "new and transfer",
                "transfer",
            ],
            "bullets": [
                "In the {latest_x} cohort, new students completed {latest:First-Time} of their "
                "credits and transfer students {latest:Transfer-In}.",
                "New minus transfer ranged from {gap_range:First-Time|Transfer-In} across cohorts.",
            ],
            "chart": _strategy("credit_completion", split_by="enrollment_type"),
        },
    ),
    (
        "Credits & Completion",
        {
            "question": "How many credits do students attempt and complete?",
            "title": "Credits completed of credits attempted, by cohort",
            "keywords": ["credits", "attempt", "average credit"],
            "bullets": [
                "The {latest_x} cohort completed {latest} of the credits it attempted in year 1, "
                "{change} since {first_x}.",
            ],
            "chart": _strategy("credit_completion"),
        },
    ),
    (
        "Gateway Courses",
        {
            "question": "Which courses do students struggle with most?",
            "title": "Credit completion by kind of course",
            "keywords": ["courses", "struggle", "hardest", "college algebra"],
            "bullets": [
                "Averaged across years, students completed {mean:Gateway math} "
                "of gateway math credits, {mean:Gateway English} of gateway English "
                "and {mean:Other courses} of other courses.",
            ],
            "sql": {
                "sql_query": f"""SELECT academic_year AS x,
       CASE math_or_english_gateway WHEN 'M' THEN 'Gateway math' WHEN 'E' THEN 'Gateway English'
            ELSE 'Other courses' END AS series,
       {_COURSE_CREDIT_COMPLETION} AS value
FROM course_enrollments
WHERE organization = {{college}}
GROUP BY x, series
ORDER BY x, series;""",
                "kind": "line",
                "x_label": "Academic year",
                "value_label": "Credit completion",
                "unit": "%",
                "fields": ["Math or English gateway", *_COURSE_FIELDS],
                "notes": [_COURSE_NOTE],
            },
        },
    ),
    (
        "Credits & Completion",
        {
            "question": "How do online and on-campus courses compare?",
            "title": "Credit completion online and on campus",
            "keywords": ["online", "on-campus", "on campus", "hybrid", "modality", "delivery"],
            "bullets": [
                "Averaged across years, credit completion was {mean:On campus} on campus "
                "and {mean:Online} online.",
                "The gap ranged from {gap_range:On campus|Online} a year.",
            ],
            "sql": {
                "sql_query": f"""SELECT academic_year AS x,
       CASE delivery_method WHEN 'F' THEN 'On campus' ELSE 'Online' END AS series,
       {_COURSE_CREDIT_COMPLETION} AS value
FROM course_enrollments
WHERE organization = {{college}} AND delivery_method IN ('F', 'O')
GROUP BY x, series
ORDER BY x, series;""",
                "kind": "line",
                "x_label": "Academic year",
                "value_label": "Credit completion",
                "unit": "%",
                "fields": ["Delivery method", *_COURSE_FIELDS],
                "notes": [_COURSE_NOTE],
            },
        },
    ),
]


# The SQL workspace runs analysts' queries as this role, which can only read the views in the
# `analyst` schema. The role belongs to the whole PostgreSQL server, so it's made if missing and
# never dropped (other databases on the server, such as the test one, use it too).
ANALYST_ROLE = "pdp_analyst"  # as app/services/sql_workspace.py
# Labels that name no one (compared lowercased and trimmed): Anonymous acts before sign-in, seed and
# Seed are the sample-data loaders, and starter wrote the first insights. They show as they are.
SYSTEM_LABELS = ("anonymous", "seed", STARTER)


def _initials(column: str) -> str:
    """A name as initials: 'Jo Smith' is 'J. S.'. Empty or missing stays missing."""
    return (
        f"(SELECT string_agg(upper(left(word, 1)) || '.', ' ') "
        f"FROM regexp_split_to_table(nullif(trim({column}), ''), '\\s+') AS word)"
    )


def _label(column: str) -> str:
    """Who did something: a system label as it is, anyone else as initials."""
    labels = ", ".join(f"'{label}'" for label in SYSTEM_LABELS)
    return (
        f"CASE WHEN lower(trim({column})) IN ({labels}) THEN {column} ELSE {_initials(column)} END"
    )


def _masked_email(column: str) -> str:
    """An email's first letter and domain only: 'jo@example.org' is 'j***@example.org'."""
    return f"left({column}, 1) || '***@' || split_part({column}, '@', 2)"


# An analyst never reads a raw table: each app table gets a view of the same name, without what an
# analyst must not read (password and token hashes, tokens, embeddings, a stored file path, the
# reason someone was deactivated), and with people's names and emails masked. `AS` keeps a masked
# column's name.
ANALYST_VIEWS = {
    "users": (
        "id",
        f"{_initials('name')} AS name",
        f"{_masked_email('email')} AS email",
        "roles",
        "status",
        "askme_with_ai",
        "last_signed_in_at",
        "deactivated_at",
        "created_at",
        "updated_at",
    ),
    "activity_log": (
        "id",
        "occurred_at",
        "actor_id",
        f"{_label('actor_label')} AS actor_label",
        "action",
        "subject_type",
        "subject_id",
        "organization",
        "details",
    ),
    "insight_categories": (
        "id",
        "name",
        "sort_order",
        f"{_label('created_by')} AS created_by",
        f"{_label('updated_by')} AS updated_by",
        "created_at",
        "updated_at",
    ),
    "insights": (
        "id",
        "category_id",
        "status",
        "source",
        "definition",
        "answer",
        "sort_order",
        f"{_label('created_by')} AS created_by",
        f"{_label('updated_by')} AS updated_by",
        "created_at",
        "updated_at",
    ),
    "data_uploads": (
        "id",
        "institution_id",
        "dataset",
        "file_name",
        "sha256",
        "row_count",
        "passed",
        "loaded",
        "report",
        f"{_label('uploaded_by')} AS uploaded_by",
        "uploaded_at",
    ),
    "shared_pages": (
        "id",
        "page",
        "filters",
        "tabs",
        "data_updated_at",
        "expires_at",
        f"{_label('created_by')} AS created_by",
        "revoked_at",
        f"{_label('revoked_by')} AS revoked_by",
        "created_at",
        "updated_at",
        "created_by_id",
    ),
    "access_links": (
        "id",
        "user_id",
        "kind",
        "expires_at",
        "used_at",
        "cancelled_at",
        "created_by_id",
        f"{_label('created_by_label')} AS created_by_label",
        "created_at",
        "updated_at",
    ),
    "college_settings": (
        "id",
        "singleton",
        "ai_enabled",
        "allowed_models",
        "updated_by_id",
        f"{_label('updated_by_label')} AS updated_by_label",
        "created_at",
        "updated_at",
    ),
    "documents": ("id", "content", "created_at", "updated_at"),
}
# The organizations, by code, for joining on ar_cohort_records.organization.
ORGANIZATIONS = (
    ("EXAMPLE_B", "Example College B", "Synthetic example college", "Generated"),
    ("EXAMPLE_A", "Example College A", "Synthetic example college", "Generated"),
    ("MOCK", "MockCollege", "Synthetic PDP files", "Synthetic"),
)


def upgrade() -> None:
    """Make every table, seed the starter insights, then make the analyst schema."""
    is_postgresql = op.get_bind().dialect.name == "postgresql"
    # Lives in a migration so it runs on managed databases that never execute Docker init scripts.
    if is_postgresql:
        op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    uuidv7 = sa.text("uuidv7()") if is_postgresql else None
    json_document = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")
    op.create_table(
        "data_uploads",
        sa.Column("institution_id", sa.Integer(), nullable=False),
        sa.Column("dataset", sa.String(length=64), nullable=False),
        sa.Column("file_name", sa.String(length=255), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column("row_count", sa.Integer(), nullable=False),
        sa.Column("passed", sa.Boolean(), nullable=False),
        sa.Column("loaded", sa.Boolean(), nullable=False),
        sa.Column(
            "report",
            json_document,
            nullable=False,
        ),
        sa.Column("stored_as", sa.Text(), nullable=False),
        sa.Column("uploaded_by", sa.String(length=255), nullable=True),
        sa.Column(
            "uploaded_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("id", sa.Uuid(), server_default=uuidv7, nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_data_uploads")),
    )
    op.create_index(
        op.f("ix_data_uploads_institution_id"), "data_uploads", ["institution_id"], unique=False
    )
    op.create_table(
        "documents",
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("embedding", VECTOR(dim=256) if is_postgresql else sa.JSON(), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=uuidv7, nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_documents")),
    )
    if is_postgresql:
        op.create_index(
            "ix_documents_embedding_hnsw",
            "documents",
            ["embedding"],
            unique=False,
            postgresql_using="hnsw",
            postgresql_with={"m": 16, "ef_construction": 64},
            postgresql_ops={"embedding": "vector_cosine_ops"},
        )
    categories = op.create_table(
        "insight_categories",
        sa.Column("name", sa.String(length=80), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False),
        sa.Column("created_by", sa.String(length=120), nullable=False),
        sa.Column("updated_by", sa.String(length=120), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=uuidv7, nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_insight_categories")),
        sa.UniqueConstraint("name", name=op.f("uq_insight_categories_name")),
    )
    op.create_table(
        "student_keys",
        sa.Column("institution_id", sa.Integer(), nullable=False),
        sa.Column("student_id", sa.String(length=32), nullable=False),
        sa.Column("student_key", sa.String(length=16), nullable=False),
        sa.PrimaryKeyConstraint("institution_id", "student_id", name=op.f("pk_student_keys")),
        sa.UniqueConstraint("student_key", name=op.f("uq_student_keys_student_key")),
    )
    op.create_table(
        "users",
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("email", sa.String(length=254), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=True),
        sa.Column(
            "roles",
            json_document,
            nullable=False,
        ),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("askme_with_ai", sa.Boolean(), nullable=False),
        sa.Column("password_set_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_signed_in_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deactivated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "deactivation",
            json_document,
            nullable=True,
        ),
        sa.Column("id", sa.Uuid(), server_default=uuidv7, nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "status IN ('pending', 'active', 'deactivated')", name=op.f("ck_users_status")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_users")),
    )
    op.create_index(op.f("ix_users_status"), "users", ["status"], unique=False)
    op.create_index(
        "uq_users_lower_email", "users", [sa.literal_column("lower(email)")], unique=True
    )
    op.create_table(
        "access_links",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("kind", sa.String(length=16), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by_id", sa.Uuid(), nullable=True),
        sa.Column("created_by_label", sa.String(length=120), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=uuidv7, nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint("kind IN ('invite', 'reset')", name=op.f("ck_access_links_kind")),
        sa.ForeignKeyConstraint(
            ["created_by_id"], ["users.id"], name=op.f("fk_access_links_created_by_id_users")
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_access_links_user_id_users")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_access_links")),
        sa.UniqueConstraint("token_hash", name=op.f("uq_access_links_token_hash")),
    )
    op.create_index(op.f("ix_access_links_user_id"), "access_links", ["user_id"], unique=False)
    op.create_table(
        "activity_log",
        sa.Column(
            "occurred_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("actor_id", sa.Uuid(), nullable=True),
        sa.Column("actor_label", sa.String(length=120), nullable=False),
        sa.Column("action", sa.String(length=64), nullable=False),
        sa.Column("subject_type", sa.String(length=64), nullable=False),
        sa.Column("subject_id", sa.String(length=64), nullable=False),
        sa.Column("organization", sa.String(length=16), nullable=True),
        sa.Column(
            "details",
            json_document,
            nullable=False,
        ),
        sa.Column("id", sa.Uuid(), server_default=uuidv7, nullable=False),
        sa.ForeignKeyConstraint(
            ["actor_id"], ["users.id"], name=op.f("fk_activity_log_actor_id_users")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_activity_log")),
    )
    op.create_index(op.f("ix_activity_log_action"), "activity_log", ["action"], unique=False)
    op.create_index(op.f("ix_activity_log_actor_id"), "activity_log", ["actor_id"], unique=False)
    op.create_index("ix_activity_log_occurred_at", "activity_log", ["occurred_at"], unique=False)
    op.create_table(
        "college_settings",
        sa.Column("singleton", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("ai_enabled", sa.Boolean(), nullable=False),
        sa.Column(
            "allowed_models",
            json_document,
            nullable=False,
        ),
        sa.Column("updated_by_id", sa.Uuid(), nullable=True),
        sa.Column("updated_by_label", sa.String(length=120), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=uuidv7, nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint("singleton", name=op.f("ck_college_settings_singleton")),
        sa.ForeignKeyConstraint(
            ["updated_by_id"], ["users.id"], name=op.f("fk_college_settings_updated_by_id_users")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_college_settings")),
        sa.UniqueConstraint("singleton", name=op.f("uq_college_settings_singleton")),
    )
    insights = op.create_table(
        "insights",
        sa.Column("category_id", sa.Uuid(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("source", sa.String(length=16), nullable=False),
        sa.Column(
            "definition",
            json_document,
            nullable=False,
        ),
        sa.Column(
            "answer",
            json_document,
            nullable=True,
        ),
        sa.Column("sort_order", sa.Integer(), nullable=False),
        sa.Column("created_by", sa.String(length=120), nullable=False),
        sa.Column("updated_by", sa.String(length=120), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=uuidv7, nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint("source IN ('analyst', 'ai')", name=op.f("ck_insights_source")),
        sa.CheckConstraint(
            "status IN ('draft', 'published', 'retired')", name=op.f("ck_insights_status")
        ),
        sa.ForeignKeyConstraint(
            ["category_id"],
            ["insight_categories.id"],
            name=op.f("fk_insights_category_id_insight_categories"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_insights")),
    )
    op.create_table(
        "example_a_class_attendance",
        sa.Column("academic_year", sa.String(length=7), nullable=False),
        sa.Column("academic_term", sa.String(length=16), nullable=False),
        sa.Column("course_prefix", sa.String(length=8), nullable=False),
        sa.Column("course_number", sa.String(length=8), nullable=False),
        sa.Column("section_id", sa.String(length=8), nullable=False),
        sa.Column("instructor_id", sa.String(length=16), nullable=False),
        sa.Column("class_date", sa.Date(), nullable=False),
        sa.Column("meeting_number", sa.Integer(), nullable=False),
        sa.Column("attendance_status", sa.String(length=16), nullable=False),
        sa.Column("last_date_of_attendance", sa.Date(), nullable=True),
        sa.Column("upload_id", sa.Uuid(), nullable=False),
        sa.Column("institution_id", sa.Integer(), nullable=False),
        sa.Column("student_id", sa.String(length=32), nullable=False),
        sa.Column("uploaded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("uploaded_by", sa.String(length=255), nullable=True),
        sa.Column("id", sa.Uuid(), server_default=uuidv7, nullable=False),
        sa.ForeignKeyConstraint(
            ["upload_id"],
            ["data_uploads.id"],
            name=op.f("fk_example_a_class_attendance_upload_id_data_uploads"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_example_a_class_attendance")),
        sa.UniqueConstraint(
            "institution_id",
            "student_id",
            "course_prefix",
            "course_number",
            "section_id",
            "class_date",
            "meeting_number",
            name="uq_example_a_class_attendance_student_meeting",
        ),
    )
    op.create_index(
        op.f("ix_example_a_class_attendance_institution_id"),
        "example_a_class_attendance",
        ["institution_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_example_a_class_attendance_student_id"),
        "example_a_class_attendance",
        ["student_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_example_a_class_attendance_upload_id"),
        "example_a_class_attendance",
        ["upload_id"],
        unique=False,
    )
    op.create_table(
        "example_a_needs_assessment",
        sa.Column("academic_year", sa.String(length=7), nullable=False),
        sa.Column("academic_term", sa.String(length=16), nullable=False),
        sa.Column("submitted_date", sa.Date(), nullable=False),
        sa.Column("need_elder_family_support", sa.String(length=1), nullable=False),
        sa.Column("need_housing", sa.String(length=1), nullable=False),
        sa.Column("need_barriers", sa.String(length=1), nullable=False),
        sa.Column("need_childcare", sa.String(length=1), nullable=False),
        sa.Column("need_mental_health_support", sa.String(length=1), nullable=False),
        sa.Column("need_food", sa.String(length=1), nullable=False),
        sa.Column("need_heat_energy", sa.String(length=1), nullable=False),
        sa.Column("need_transportation", sa.String(length=1), nullable=False),
        sa.Column("need_medical", sa.String(length=1), nullable=False),
        sa.Column("need_grief_cultural_support", sa.String(length=1), nullable=False),
        sa.Column("need_trauma_informed_care", sa.String(length=1), nullable=False),
        sa.Column("need_technology", sa.String(length=1), nullable=False),
        sa.Column("upload_id", sa.Uuid(), nullable=False),
        sa.Column("institution_id", sa.Integer(), nullable=False),
        sa.Column("student_id", sa.String(length=32), nullable=False),
        sa.Column("uploaded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("uploaded_by", sa.String(length=255), nullable=True),
        sa.Column("id", sa.Uuid(), server_default=uuidv7, nullable=False),
        sa.ForeignKeyConstraint(
            ["upload_id"],
            ["data_uploads.id"],
            name=op.f("fk_example_a_needs_assessment_upload_id_data_uploads"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_example_a_needs_assessment")),
        sa.UniqueConstraint(
            "institution_id",
            "student_id",
            "academic_year",
            "academic_term",
            name="uq_example_a_needs_assessment_student_term",
        ),
    )
    op.create_index(
        op.f("ix_example_a_needs_assessment_institution_id"),
        "example_a_needs_assessment",
        ["institution_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_example_a_needs_assessment_student_id"),
        "example_a_needs_assessment",
        ["student_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_example_a_needs_assessment_upload_id"),
        "example_a_needs_assessment",
        ["upload_id"],
        unique=False,
    )
    op.create_table(
        "example_a_orientation_survey",
        sa.Column("academic_year", sa.String(length=7), nullable=False),
        sa.Column("academic_term", sa.String(length=16), nullable=False),
        sa.Column("submitted_date", sa.Date(), nullable=True),
        sa.Column("orientation_experience", sa.Integer(), nullable=True),
        sa.Column("information_valuable", sa.Integer(), nullable=True),
        sa.Column("other_thing_to_see", sa.Text(), nullable=True),
        sa.Column("resources_used", sa.Text(), nullable=True),
        sa.Column("met_faculty_advisor", sa.String(length=1), nullable=True),
        sa.Column("upload_id", sa.Uuid(), nullable=False),
        sa.Column("institution_id", sa.Integer(), nullable=False),
        sa.Column("student_id", sa.String(length=32), nullable=False),
        sa.Column("uploaded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("uploaded_by", sa.String(length=255), nullable=True),
        sa.Column("id", sa.Uuid(), server_default=uuidv7, nullable=False),
        sa.ForeignKeyConstraint(
            ["upload_id"],
            ["data_uploads.id"],
            name=op.f("fk_example_a_orientation_survey_upload_id_data_uploads"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_example_a_orientation_survey")),
        sa.UniqueConstraint(
            "institution_id", "student_id", name="uq_example_a_orientation_survey_student"
        ),
    )
    op.create_index(
        op.f("ix_example_a_orientation_survey_institution_id"),
        "example_a_orientation_survey",
        ["institution_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_example_a_orientation_survey_student_id"),
        "example_a_orientation_survey",
        ["student_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_example_a_orientation_survey_upload_id"),
        "example_a_orientation_survey",
        ["upload_id"],
        unique=False,
    )
    op.create_table(
        "example_a_sense_of_belonging",
        sa.Column("academic_year", sa.String(length=7), nullable=False),
        sa.Column("academic_term", sa.String(length=16), nullable=False),
        sa.Column("submitted_date", sa.Date(), nullable=False),
        sa.Column("community", sa.Text(), nullable=True),
        sa.Column("single_choice_1", sa.Integer(), nullable=True),
        sa.Column("single_choice_2", sa.Integer(), nullable=True),
        sa.Column("single_choice_3", sa.Integer(), nullable=True),
        sa.Column("single_choice_4", sa.Integer(), nullable=True),
        sa.Column("single_choice_5", sa.Integer(), nullable=True),
        sa.Column("multichoice_1", sa.Text(), nullable=True),
        sa.Column("upload_id", sa.Uuid(), nullable=False),
        sa.Column("institution_id", sa.Integer(), nullable=False),
        sa.Column("student_id", sa.String(length=32), nullable=False),
        sa.Column("uploaded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("uploaded_by", sa.String(length=255), nullable=True),
        sa.Column("id", sa.Uuid(), server_default=uuidv7, nullable=False),
        sa.ForeignKeyConstraint(
            ["upload_id"],
            ["data_uploads.id"],
            name=op.f("fk_example_a_sense_of_belonging_upload_id_data_uploads"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_example_a_sense_of_belonging")),
        sa.UniqueConstraint(
            "institution_id",
            "student_id",
            "academic_year",
            "academic_term",
            name="uq_example_a_sense_of_belonging_student_term",
        ),
    )
    op.create_index(
        op.f("ix_example_a_sense_of_belonging_institution_id"),
        "example_a_sense_of_belonging",
        ["institution_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_example_a_sense_of_belonging_student_id"),
        "example_a_sense_of_belonging",
        ["student_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_example_a_sense_of_belonging_upload_id"),
        "example_a_sense_of_belonging",
        ["upload_id"],
        unique=False,
    )
    op.create_table(
        "example_a_wellness_center_visit",
        sa.Column("visit_id", sa.String(length=16), nullable=False),
        sa.Column("visit_timestamp", sa.DateTime(), nullable=False),
        sa.Column("academic_year", sa.String(length=7), nullable=False),
        sa.Column("academic_term", sa.String(length=16), nullable=False),
        sa.Column("has_transportation", sa.String(length=1), nullable=False),
        sa.Column("needs_transportation", sa.String(length=1), nullable=False),
        sa.Column("has_housing", sa.String(length=1), nullable=False),
        sa.Column("needs_housing", sa.String(length=1), nullable=False),
        sa.Column("has_talking_circles", sa.String(length=1), nullable=False),
        sa.Column("needs_talking_circles", sa.String(length=1), nullable=False),
        sa.Column("has_free_store", sa.String(length=1), nullable=False),
        sa.Column("needs_free_store", sa.String(length=1), nullable=False),
        sa.Column("has_gas_card", sa.String(length=1), nullable=False),
        sa.Column("needs_gas_card", sa.String(length=1), nullable=False),
        sa.Column("gas_card_amount", sa.Integer(), nullable=True),
        sa.Column("activity", sa.String(length=64), nullable=True),
        sa.Column("resources_used", sa.Text(), nullable=True),
        sa.Column("upload_id", sa.Uuid(), nullable=False),
        sa.Column("institution_id", sa.Integer(), nullable=False),
        sa.Column("student_id", sa.String(length=32), nullable=False),
        sa.Column("uploaded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("uploaded_by", sa.String(length=255), nullable=True),
        sa.Column("id", sa.Uuid(), server_default=uuidv7, nullable=False),
        sa.ForeignKeyConstraint(
            ["upload_id"],
            ["data_uploads.id"],
            name=op.f("fk_example_a_wellness_center_visit_upload_id_data_uploads"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_example_a_wellness_center_visit")),
        sa.UniqueConstraint(
            "institution_id", "visit_id", name="uq_example_a_wellness_center_visit_visit"
        ),
    )
    op.create_index(
        op.f("ix_example_a_wellness_center_visit_institution_id"),
        "example_a_wellness_center_visit",
        ["institution_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_example_a_wellness_center_visit_student_id"),
        "example_a_wellness_center_visit",
        ["student_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_example_a_wellness_center_visit_upload_id"),
        "example_a_wellness_center_visit",
        ["upload_id"],
        unique=False,
    )
    op.create_table(
        "sessions",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "last_seen_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("end_reason", sa.String(length=32), nullable=True),
        sa.Column("ip", sa.String(length=45), nullable=True),
        sa.Column("user_agent", sa.String(length=512), nullable=True),
        sa.Column("id", sa.Uuid(), server_default=uuidv7, nullable=False),
        sa.CheckConstraint(
            "end_reason IN ('signed_out', 'deactivated', 'password_changed')",
            name=op.f("ck_sessions_end_reason"),
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name=op.f("fk_sessions_user_id_users")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_sessions")),
        sa.UniqueConstraint("token_hash", name=op.f("uq_sessions_token_hash")),
    )
    op.create_index(op.f("ix_sessions_user_id"), "sessions", ["user_id"], unique=False)
    op.create_table(
        "shared_pages",
        sa.Column("token", sa.String(length=64), nullable=False),
        sa.Column("page", sa.String(length=64), nullable=False),
        sa.Column(
            "filters",
            json_document,
            nullable=False,
        ),
        sa.Column(
            "tabs",
            json_document,
            nullable=False,
        ),
        sa.Column("data_updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.String(length=120), nullable=True),
        sa.Column("created_by_id", sa.Uuid(), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_by", sa.String(length=120), nullable=True),
        sa.Column("id", sa.Uuid(), server_default=uuidv7, nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["created_by_id"], ["users.id"], name=op.f("fk_shared_pages_created_by_id_users")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_shared_pages")),
        sa.UniqueConstraint("token", name=op.f("uq_shared_pages_token")),
    )
    op.create_index(
        op.f("ix_shared_pages_created_by_id"), "shared_pages", ["created_by_id"], unique=False
    )
    op.create_table(
        "tutoring_participation",
        sa.Column("academic_year", sa.String(length=7), nullable=False),
        sa.Column("academic_term", sa.String(length=16), nullable=False),
        sa.Column("program_name", sa.String(length=120), nullable=False),
        sa.Column("sessions_attended", sa.Integer(), nullable=False),
        sa.Column("upload_id", sa.Uuid(), nullable=False),
        sa.Column("institution_id", sa.Integer(), nullable=False),
        sa.Column("student_id", sa.String(length=32), nullable=False),
        sa.Column("uploaded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("uploaded_by", sa.String(length=255), nullable=True),
        sa.Column("id", sa.Uuid(), server_default=uuidv7, nullable=False),
        sa.ForeignKeyConstraint(
            ["upload_id"],
            ["data_uploads.id"],
            name=op.f("fk_tutoring_participation_upload_id_data_uploads"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_tutoring_participation")),
        sa.UniqueConstraint(
            "institution_id",
            "student_id",
            "academic_year",
            "academic_term",
            "program_name",
            name="uq_tutoring_participation_student_program_term",
        ),
    )
    op.create_index(
        op.f("ix_tutoring_participation_institution_id"),
        "tutoring_participation",
        ["institution_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_tutoring_participation_student_id"),
        "tutoring_participation",
        ["student_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_tutoring_participation_upload_id"),
        "tutoring_participation",
        ["upload_id"],
        unique=False,
    )
    op.create_table(
        "example_b_alumni_survey",
        sa.Column("response_id", sa.String(length=16), nullable=False),
        sa.Column("submitted_date", sa.Date(), nullable=False),
        sa.Column("graduation_year", sa.String(length=7), nullable=True),
        sa.Column("likert_1", sa.Integer(), nullable=True),
        sa.Column("likert_2", sa.Integer(), nullable=True),
        sa.Column("likert_3", sa.Integer(), nullable=True),
        sa.Column("multichoice_1", sa.Text(), nullable=True),
        sa.Column("upload_id", sa.Uuid(), nullable=False),
        sa.Column("institution_id", sa.Integer(), nullable=False),
        sa.Column("student_id", sa.String(length=32), nullable=False),
        sa.Column("uploaded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("uploaded_by", sa.String(length=255), nullable=True),
        sa.Column("id", sa.Uuid(), server_default=uuidv7, nullable=False),
        sa.ForeignKeyConstraint(
            ["upload_id"],
            ["data_uploads.id"],
            name=op.f("fk_example_b_alumni_survey_upload_id_data_uploads"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_example_b_alumni_survey")),
        sa.UniqueConstraint(
            "institution_id", "response_id", name="uq_example_b_alumni_survey_response"
        ),
    )
    op.create_index(
        op.f("ix_example_b_alumni_survey_institution_id"),
        "example_b_alumni_survey",
        ["institution_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_example_b_alumni_survey_student_id"),
        "example_b_alumni_survey",
        ["student_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_example_b_alumni_survey_upload_id"),
        "example_b_alumni_survey",
        ["upload_id"],
        unique=False,
    )
    op.create_table(
        "example_b_belonging_survey",
        sa.Column("academic_year", sa.String(length=7), nullable=False),
        sa.Column("academic_term", sa.String(length=16), nullable=False),
        sa.Column("submitted_date", sa.Date(), nullable=False),
        sa.Column("culture_score", sa.Numeric(precision=3, scale=2), nullable=False),
        sa.Column("self_efficacy_mindset_score", sa.Numeric(precision=3, scale=2), nullable=False),
        sa.Column("upload_id", sa.Uuid(), nullable=False),
        sa.Column("institution_id", sa.Integer(), nullable=False),
        sa.Column("student_id", sa.String(length=32), nullable=False),
        sa.Column("uploaded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("uploaded_by", sa.String(length=255), nullable=True),
        sa.Column("id", sa.Uuid(), server_default=uuidv7, nullable=False),
        sa.ForeignKeyConstraint(
            ["upload_id"],
            ["data_uploads.id"],
            name=op.f("fk_example_b_belonging_survey_upload_id_data_uploads"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_example_b_belonging_survey")),
        sa.UniqueConstraint(
            "institution_id",
            "student_id",
            "academic_year",
            "academic_term",
            name="uq_example_b_belonging_survey_student_term",
        ),
    )
    op.create_index(
        op.f("ix_example_b_belonging_survey_institution_id"),
        "example_b_belonging_survey",
        ["institution_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_example_b_belonging_survey_student_id"),
        "example_b_belonging_survey",
        ["student_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_example_b_belonging_survey_upload_id"),
        "example_b_belonging_survey",
        ["upload_id"],
        unique=False,
    )
    op.create_table(
        "example_b_event_attendance",
        sa.Column("event_name", sa.String(length=120), nullable=False),
        sa.Column("event_date", sa.Date(), nullable=False),
        sa.Column("academic_year", sa.String(length=7), nullable=False),
        sa.Column("academic_term", sa.String(length=16), nullable=False),
        sa.Column("event_category", sa.String(length=16), nullable=False),
        sa.Column("event_type", sa.String(length=32), nullable=False),
        sa.Column("upload_id", sa.Uuid(), nullable=False),
        sa.Column("institution_id", sa.Integer(), nullable=False),
        sa.Column("student_id", sa.String(length=32), nullable=False),
        sa.Column("uploaded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("uploaded_by", sa.String(length=255), nullable=True),
        sa.Column("id", sa.Uuid(), server_default=uuidv7, nullable=False),
        sa.ForeignKeyConstraint(
            ["upload_id"],
            ["data_uploads.id"],
            name=op.f("fk_example_b_event_attendance_upload_id_data_uploads"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_example_b_event_attendance")),
        sa.UniqueConstraint(
            "institution_id",
            "student_id",
            "event_name",
            "event_date",
            name="uq_example_b_event_attendance_student_event",
        ),
    )
    op.create_index(
        op.f("ix_example_b_event_attendance_institution_id"),
        "example_b_event_attendance",
        ["institution_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_example_b_event_attendance_student_id"),
        "example_b_event_attendance",
        ["student_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_example_b_event_attendance_upload_id"),
        "example_b_event_attendance",
        ["upload_id"],
        unique=False,
    )
    op.create_table(
        "example_b_grad_survey",
        sa.Column("graduation_year", sa.String(length=7), nullable=False),
        sa.Column("submitted_date", sa.Date(), nullable=False),
        sa.Column("likert_1", sa.Integer(), nullable=True),
        sa.Column("likert_2", sa.Integer(), nullable=True),
        sa.Column("likert_3", sa.Integer(), nullable=True),
        sa.Column("likert_4", sa.Integer(), nullable=True),
        sa.Column("likert_5", sa.Integer(), nullable=True),
        sa.Column("multichoice_1", sa.Text(), nullable=True),
        sa.Column("upload_id", sa.Uuid(), nullable=False),
        sa.Column("institution_id", sa.Integer(), nullable=False),
        sa.Column("student_id", sa.String(length=32), nullable=False),
        sa.Column("uploaded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("uploaded_by", sa.String(length=255), nullable=True),
        sa.Column("id", sa.Uuid(), server_default=uuidv7, nullable=False),
        sa.ForeignKeyConstraint(
            ["upload_id"],
            ["data_uploads.id"],
            name=op.f("fk_example_b_grad_survey_upload_id_data_uploads"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_example_b_grad_survey")),
        sa.UniqueConstraint(
            "institution_id",
            "student_id",
            "graduation_year",
            name="uq_example_b_grad_survey_student_graduation",
        ),
    )
    op.create_index(
        op.f("ix_example_b_grad_survey_institution_id"),
        "example_b_grad_survey",
        ["institution_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_example_b_grad_survey_student_id"),
        "example_b_grad_survey",
        ["student_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_example_b_grad_survey_upload_id"),
        "example_b_grad_survey",
        ["upload_id"],
        unique=False,
    )
    op.create_table(
        "example_b_mindset_survey",
        sa.Column("academic_year", sa.String(length=7), nullable=False),
        sa.Column("administration", sa.String(length=8), nullable=False),
        sa.Column("submitted_date", sa.Date(), nullable=False),
        sa.Column("mindset_score", sa.Numeric(precision=3, scale=2), nullable=False),
        sa.Column("upload_id", sa.Uuid(), nullable=False),
        sa.Column("institution_id", sa.Integer(), nullable=False),
        sa.Column("student_id", sa.String(length=32), nullable=False),
        sa.Column("uploaded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("uploaded_by", sa.String(length=255), nullable=True),
        sa.Column("id", sa.Uuid(), server_default=uuidv7, nullable=False),
        sa.ForeignKeyConstraint(
            ["upload_id"],
            ["data_uploads.id"],
            name=op.f("fk_example_b_mindset_survey_upload_id_data_uploads"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_example_b_mindset_survey")),
        sa.UniqueConstraint(
            "institution_id",
            "student_id",
            "academic_year",
            "administration",
            name="uq_example_b_mindset_survey_student_administration",
        ),
    )
    op.create_index(
        op.f("ix_example_b_mindset_survey_institution_id"),
        "example_b_mindset_survey",
        ["institution_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_example_b_mindset_survey_student_id"),
        "example_b_mindset_survey",
        ["student_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_example_b_mindset_survey_upload_id"),
        "example_b_mindset_survey",
        ["upload_id"],
        unique=False,
    )
    _seed_starter_insights(categories, insights)
    if is_postgresql:
        _create_analyst_schema()


def _seed_starter_insights(categories: sa.Table, insights: sa.Table) -> None:
    """The starter categories and insights every college shares."""
    # Ids from Python (UUIDv7, so in this order) so the insights can point at their category.
    category_ids = {name: uuid.uuid7() for name in CATEGORIES}
    who = {"created_by": STARTER, "updated_by": STARTER}
    # Each insight's place in its category, in the order INSIGHTS lists them.
    places = [
        [category for category, _ in INSIGHTS[: index + 1]].count(category)
        for index, (category, _) in enumerate(INSIGHTS)
    ]
    op.bulk_insert(
        categories,
        [
            {"id": category_ids[name], "name": name, "sort_order": order, **who}
            for order, name in enumerate(CATEGORIES, start=1)
        ],
    )
    op.bulk_insert(
        insights,
        [
            {
                "id": uuid.uuid7(),
                "category_id": category_ids[category],
                "status": "published",
                "source": "analyst",
                "definition": definition,
                "answer": None,
                "sort_order": place,
                **who,
            }
            for place, (category, definition) in zip(places, INSIGHTS, strict=True)
        ],
    )


def _create_analyst_schema() -> None:
    """The SQL workspace's schema: the role, a view of each app table, and the organizations."""
    op.execute(
        f"""
        DO $$ BEGIN
          IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = '{ANALYST_ROLE}') THEN
            CREATE ROLE {ANALYST_ROLE} NOLOGIN;
          END IF;
        END $$;
        """
    )
    op.execute("CREATE SCHEMA analyst")
    for table, columns in ANALYST_VIEWS.items():
        op.execute(
            f"CREATE VIEW analyst.{table} AS SELECT {', '.join(columns)} FROM public.{table}"
        )
    rows = ", ".join(
        "(" + ", ".join(f"'{value}'" for value in organization) + ")"
        for organization in ORGANIZATIONS
    )
    op.execute(f"CREATE VIEW analyst.organizations (code, name, location, kind) AS VALUES {rows}")
    op.execute(f"GRANT USAGE ON SCHEMA analyst TO {ANALYST_ROLE}")
    for view in (*ANALYST_VIEWS, "organizations"):
        op.execute(f"GRANT SELECT ON analyst.{view} TO {ANALYST_ROLE}")
    # The app's own database user switches into the role for each query.
    op.execute(f"GRANT {ANALYST_ROLE} TO CURRENT_USER")


def downgrade() -> None:
    """Drop everything this made, back to an empty database. The analyst role stays: it belongs to
    the server. On PostgreSQL the pipeline's views read some of these tables
    (tutoring_participation, student_keys), so they go with them (CASCADE); the seed or the API
    makes them again."""
    is_postgresql = op.get_bind().dialect.name == "postgresql"
    if is_postgresql:
        op.execute("DROP SCHEMA analyst CASCADE")
    op.drop_index(
        op.f("ix_example_b_mindset_survey_upload_id"), table_name="example_b_mindset_survey"
    )
    op.drop_index(
        op.f("ix_example_b_mindset_survey_student_id"), table_name="example_b_mindset_survey"
    )
    op.drop_index(
        op.f("ix_example_b_mindset_survey_institution_id"), table_name="example_b_mindset_survey"
    )
    _drop_table("example_b_mindset_survey")
    op.drop_index(op.f("ix_example_b_grad_survey_upload_id"), table_name="example_b_grad_survey")
    op.drop_index(op.f("ix_example_b_grad_survey_student_id"), table_name="example_b_grad_survey")
    op.drop_index(
        op.f("ix_example_b_grad_survey_institution_id"), table_name="example_b_grad_survey"
    )
    _drop_table("example_b_grad_survey")
    op.drop_index(
        op.f("ix_example_b_event_attendance_upload_id"), table_name="example_b_event_attendance"
    )
    op.drop_index(
        op.f("ix_example_b_event_attendance_student_id"), table_name="example_b_event_attendance"
    )
    op.drop_index(
        op.f("ix_example_b_event_attendance_institution_id"),
        table_name="example_b_event_attendance",
    )
    _drop_table("example_b_event_attendance")
    op.drop_index(
        op.f("ix_example_b_belonging_survey_upload_id"), table_name="example_b_belonging_survey"
    )
    op.drop_index(
        op.f("ix_example_b_belonging_survey_student_id"), table_name="example_b_belonging_survey"
    )
    op.drop_index(
        op.f("ix_example_b_belonging_survey_institution_id"),
        table_name="example_b_belonging_survey",
    )
    _drop_table("example_b_belonging_survey")
    op.drop_index(
        op.f("ix_example_b_alumni_survey_upload_id"), table_name="example_b_alumni_survey"
    )
    op.drop_index(
        op.f("ix_example_b_alumni_survey_student_id"), table_name="example_b_alumni_survey"
    )
    op.drop_index(
        op.f("ix_example_b_alumni_survey_institution_id"), table_name="example_b_alumni_survey"
    )
    _drop_table("example_b_alumni_survey")
    op.drop_index(op.f("ix_tutoring_participation_upload_id"), table_name="tutoring_participation")
    op.drop_index(op.f("ix_tutoring_participation_student_id"), table_name="tutoring_participation")
    op.drop_index(
        op.f("ix_tutoring_participation_institution_id"), table_name="tutoring_participation"
    )
    _drop_table("tutoring_participation")
    op.drop_index(op.f("ix_shared_pages_created_by_id"), table_name="shared_pages")
    _drop_table("shared_pages")
    op.drop_index(op.f("ix_sessions_user_id"), table_name="sessions")
    _drop_table("sessions")
    op.drop_index(
        op.f("ix_example_a_wellness_center_visit_upload_id"),
        table_name="example_a_wellness_center_visit",
    )
    op.drop_index(
        op.f("ix_example_a_wellness_center_visit_student_id"),
        table_name="example_a_wellness_center_visit",
    )
    op.drop_index(
        op.f("ix_example_a_wellness_center_visit_institution_id"),
        table_name="example_a_wellness_center_visit",
    )
    _drop_table("example_a_wellness_center_visit")
    op.drop_index(
        op.f("ix_example_a_sense_of_belonging_upload_id"), table_name="example_a_sense_of_belonging"
    )
    op.drop_index(
        op.f("ix_example_a_sense_of_belonging_student_id"),
        table_name="example_a_sense_of_belonging",
    )
    op.drop_index(
        op.f("ix_example_a_sense_of_belonging_institution_id"),
        table_name="example_a_sense_of_belonging",
    )
    _drop_table("example_a_sense_of_belonging")
    op.drop_index(
        op.f("ix_example_a_orientation_survey_upload_id"), table_name="example_a_orientation_survey"
    )
    op.drop_index(
        op.f("ix_example_a_orientation_survey_student_id"),
        table_name="example_a_orientation_survey",
    )
    op.drop_index(
        op.f("ix_example_a_orientation_survey_institution_id"),
        table_name="example_a_orientation_survey",
    )
    _drop_table("example_a_orientation_survey")
    op.drop_index(
        op.f("ix_example_a_needs_assessment_upload_id"), table_name="example_a_needs_assessment"
    )
    op.drop_index(
        op.f("ix_example_a_needs_assessment_student_id"), table_name="example_a_needs_assessment"
    )
    op.drop_index(
        op.f("ix_example_a_needs_assessment_institution_id"),
        table_name="example_a_needs_assessment",
    )
    _drop_table("example_a_needs_assessment")
    op.drop_index(
        op.f("ix_example_a_class_attendance_upload_id"), table_name="example_a_class_attendance"
    )
    op.drop_index(
        op.f("ix_example_a_class_attendance_student_id"), table_name="example_a_class_attendance"
    )
    op.drop_index(
        op.f("ix_example_a_class_attendance_institution_id"),
        table_name="example_a_class_attendance",
    )
    _drop_table("example_a_class_attendance")
    _drop_table("insights")
    _drop_table("college_settings")
    op.drop_index("ix_activity_log_occurred_at", table_name="activity_log")
    op.drop_index(op.f("ix_activity_log_actor_id"), table_name="activity_log")
    op.drop_index(op.f("ix_activity_log_action"), table_name="activity_log")
    _drop_table("activity_log")
    op.drop_index(op.f("ix_access_links_user_id"), table_name="access_links")
    _drop_table("access_links")
    op.drop_index("uq_users_lower_email", table_name="users")
    op.drop_index(op.f("ix_users_status"), table_name="users")
    _drop_table("users")
    _drop_table("student_keys")
    _drop_table("insight_categories")
    if is_postgresql:
        op.drop_index(
            "ix_documents_embedding_hnsw",
            table_name="documents",
            postgresql_using="hnsw",
            postgresql_with={"m": 16, "ef_construction": 64},
            postgresql_ops={"embedding": "vector_cosine_ops"},
        )
    _drop_table("documents")
    op.drop_index(op.f("ix_data_uploads_institution_id"), table_name="data_uploads")
    _drop_table("data_uploads")
    if is_postgresql:
        op.execute("DROP EXTENSION IF EXISTS vector")


def _drop_table(table: str) -> None:
    if op.get_bind().dialect.name == "postgresql":
        op.execute(f"DROP TABLE {table} CASCADE")
    else:
        op.drop_table(table)
