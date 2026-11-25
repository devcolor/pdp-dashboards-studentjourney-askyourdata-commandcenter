"""Every view on the normalized tables: the dashboards' records, and the SQL workspace's views.

The pipeline drops and rebuilds its tables on every load, and a database won't drop a table a view
reads, so these are dropped before a load and made again after it. Migrations can't own them.
The analyst views are PostgreSQL only; the records view (app/mock_data/cohort_records.py) is made
on both.

An analyst gets every column the data model holds except who a row is about: no student ids, which
is the same line the AR cohort view draws, and no Pell status, which stays out of reach.

College data views (tutoring_participation, and each college's own datasets such as
example_a_class_attendance) join a college's own rows to PDP here, where the ids are, so an analyst
can compare students' outcomes without ever seeing an id. One is made only once a migration has made
its table.
"""

import logging

import yaml
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.tables import existing_tables
from app.mock_data.cohort_records import (
    VIEW_NAME,
    cohort_records,
    create_cohort_records_view,
    drop_cohort_records_view,
    organization_column,
)
from app.mock_data.pipeline import NORMALIZED_MODEL_FOLDER
from app.models import Base
from app.models.college_data import UPLOAD_TABLES
from app.services.sql_workspace import ANALYST_ROLE, ANALYST_SCHEMA

_HIDDEN_COLUMNS = {
    "student_id",
    "provider_id",
    "institution_id",
    "term_id",
    "course_id",
    "attribute_id",
    "enrollment_id",
    "event_id",
    "source_row_number",
    "pell_status_first_year",
}
NORMALIZED_VIEWS = (
    # The dashboards' records, as they read them (app/mock_data/cohort_records.py).
    "ar_cohort_records",
    "cohort_memberships",
    "course_enrollments",
    "student_attributes",
    "institution_events",
    "term_enrollments",
)
# Views onto the tables colleges upload into (app/models/college_data.py), each named for its table.
COLLEGE_DATA_VIEWS = tuple(table.__tablename__ for table in UPLOAD_TABLES)
# What no college data view shows: who a row is about, and the upload it came from.
_HIDDEN_UPLOAD_COLUMNS = {"id", "upload_id", "student_id"}
# Which section a class was and who taught it would let results be read by instructor. Who may see
# that isn't decided yet, so they stay in the table, for the college, and out of the view.
_HIDDEN_BY_VIEW = {"example_a_class_attendance": {"section_id", "instructor_id"}}
# Any number, the same in every process: only one of them remakes the views at a time.
_REFRESH_LOCK = 4_242_001
logger = logging.getLogger(__name__)


def _visible_columns(table: str, alias: str) -> list[str]:
    """The table's columns an analyst may read, from the schema the pipeline builds it with."""
    schema_file = NORMALIZED_MODEL_FOLDER / "config" / "destination_schema.yaml"
    fields = yaml.safe_load(schema_file.read_text())[table]
    # A table's own settings, such as foreignKeys, sit beside its columns and aren't maps.
    columns = [name for name, field in fields.items() if isinstance(field, dict)]
    return [f"{alias}.{column}" for column in columns if column not in _HIDDEN_COLUMNS]


# Each row's student as a key, not an ID: analysts count and join students with it
# (app/models/college_data.py StudentKey). Every uploaded student has one.
_STUDENT_KEY_JOIN = (
    "LEFT JOIN public.student_keys k "
    "ON k.institution_id = t.institution_id AND k.student_id = t.student_id "
)


def _college_dataset_view(table_name: str) -> str:
    """A college's own dataset, as stored, without who each row is about, joined to PDP: the college
    as organization, the student's latest cohort that began on or before the row's year, and whether
    the student is in PDP at all. A LEFT JOIN keeps rows whose student isn't (matched_to_pdp false),
    so nothing is dropped from a count. No gender, race or age: with a college's own data beside
    them they could single out a student."""
    table = Base.metadata.tables[table_name]
    hidden = _HIDDEN_UPLOAD_COLUMNS | _HIDDEN_BY_VIEW.get(table_name, set())
    columns = ", ".join(f"t.{column.name}" for column in table.c if column.name not in hidden)
    # Surveys of graduates have a graduation year instead; one left blank takes the latest cohort.
    year = "academic_year" if "academic_year" in table.c else "graduation_year"
    return (
        f"SELECT {organization_column('t.institution_id')}, k.student_key, {columns}, cm.cohort, "
        "(s.student_id IS NOT NULL) AS matched_to_pdp "
        f"FROM public.{table_name} t "
        f"{_STUDENT_KEY_JOIN}"
        "LEFT JOIN public.student s "
        "ON s.student_id = t.student_id AND s.institution_id = t.institution_id "
        "LEFT JOIN LATERAL ("
        "SELECT m.cohort FROM public.cohort_membership m "
        f"WHERE m.student_id = s.student_id AND m.cohort <= COALESCE(t.{year}, '9999-99') "
        "ORDER BY m.cohort DESC LIMIT 1"
        ") cm ON true"
    )


def _view_statements() -> dict[str, str]:
    student_columns = ", ".join(
        [organization_column("s.institution_id"), "s.gender", "s.race", "s.student_age"]
    )
    return {
        # Every column the dashboards read: the records hold no ids and no Pell.
        "ar_cohort_records": (
            f"SELECT {', '.join(column.name for column in cohort_records.columns)} "
            "FROM public.ar_cohort_records"
        ),
        "cohort_memberships": (
            f"SELECT {student_columns}, {', '.join(_visible_columns('cohort_membership', 'm'))} "
            "FROM public.cohort_membership m JOIN public.student s ON s.student_id = m.student_id"
        ),
        "course_enrollments": (
            f"SELECT {student_columns}, t.academic_year, t.academic_term, c.course_prefix, "
            f"c.course_number, {', '.join(_visible_columns('course_enrollment', 'e'))} "
            "FROM public.course_enrollment e "
            "JOIN public.student s ON s.student_id = e.student_id "
            "JOIN public.term t ON t.term_id = e.term_id "
            "LEFT JOIN public.course c ON c.course_id = e.course_id"
        ),
        "student_attributes": (
            f"SELECT {student_columns}, t.academic_year, t.academic_term, "
            f"{', '.join(_visible_columns('student_attribute', 'a'))} "
            "FROM public.student_attribute a "
            "JOIN public.student s ON s.student_id = a.student_id "
            "LEFT JOIN public.term t ON t.term_id = a.term_id"
        ),
        "institution_events": (
            f"SELECT {organization_column('v.institution_id')}, "
            f"{', '.join(_visible_columns('institution_event', 'v'))} "
            "FROM public.institution_event v"
        ),
        # One row per student per fall or spring term they took a course in, and whether they took
        # one the next term (fall to spring, spring to the next fall). Terms are numbered in order
        # (fall 2021-22 is 4042, its spring 4043, the next fall 4044), so "next term" is the
        # student's next number being one more. The join on student_id happens here: none comes out.
        "term_enrollments": (
            "SELECT organization, academic_year, academic_term, "
            "COALESCE(lead(term_number) OVER (PARTITION BY student_id ORDER BY term_number) "
            "= term_number + 1, false) AS enrolled_next_term "
            "FROM (SELECT DISTINCT e.student_id, "
            f"{organization_column('s.institution_id')}, t.academic_year, t.academic_term, "
            "left(t.academic_year, 4)::int * 2 + (t.academic_term = 'SPRING')::int AS term_number "
            "FROM public.course_enrollment e "
            "JOIN public.student s ON s.student_id = e.student_id "
            "JOIN public.term t ON t.term_id = e.term_id "
            "WHERE t.academic_term IN ('FALL', 'SPRING')) AS terms"
        ),
        # A college's tutoring rows with each student's age and year-1 gateway outcomes. A LEFT JOIN
        # keeps rows whose student isn't in PDP (matched_to_pdp false). Each row takes the student's
        # latest cohort that began on or before its year, so no student counts twice.
        # student_key counts and joins students without an id. Gender and race are left out: with
        # age, cohort and program they could single out a student at a small college.
        "tutoring_participation": (
            f"SELECT {organization_column('t.institution_id')}, k.student_key, t.institution_id, "
            "s.student_age, cm.cohort, "
            "cm.gateway_math_status, cm.completed_gateway_math_year1, "
            "cm.gateway_english_status, cm.completed_gateway_english_year1, "
            "t.academic_year, t.academic_term, t.program_name, t.sessions_attended, "
            "t.uploaded_at, t.uploaded_by, "
            "COALESCE(t.academic_year = cm.cohort, false) AS in_year_1, "
            "(s.student_id IS NOT NULL) AS matched_to_pdp "
            "FROM public.tutoring_participation t "
            f"{_STUDENT_KEY_JOIN}"
            "LEFT JOIN public.student s "
            "ON s.student_id = t.student_id AND s.institution_id = t.institution_id "
            "LEFT JOIN LATERAL ("
            "SELECT m.* FROM public.cohort_membership m "
            "WHERE m.student_id = s.student_id AND m.cohort <= t.academic_year "
            "ORDER BY m.cohort DESC LIMIT 1"
            ") cm ON true"
        ),
        **{
            table: _college_dataset_view(table)
            for table in COLLEGE_DATA_VIEWS
            if table != "tutoring_participation"
        },
    }


async def drop_analyst_views(session: AsyncSession) -> None:
    if session.get_bind().dialect.name != "postgresql":
        return
    for view in (*NORMALIZED_VIEWS, *COLLEGE_DATA_VIEWS):
        await session.execute(text(f"DROP VIEW IF EXISTS {ANALYST_SCHEMA}.{view}"))


async def create_analyst_views(session: AsyncSession) -> None:
    if session.get_bind().dialect.name != "postgresql":
        return
    statements = _view_statements()
    tables = await existing_tables(session)
    for view in COLLEGE_DATA_VIEWS:
        if view not in tables or "student_keys" not in tables:
            del statements[view]
            logger.warning(
                "Skipped the %s view: its table doesn't exist yet. Run the migrations "
                "(mise run api:migrate), then mise run api:seed.",
                view,
            )
    for view, statement in statements.items():
        await session.execute(text(f"CREATE VIEW {ANALYST_SCHEMA}.{view} AS {statement}"))
        await session.execute(text(f"GRANT SELECT ON {ANALYST_SCHEMA}.{view} TO {ANALYST_ROLE}"))


async def drop_views(session: AsyncSession) -> None:
    """Every view, before a load or a remake. Analyst views read the records view: they go first."""
    await drop_analyst_views(session)
    await drop_cohort_records_view(session)


async def create_views(session: AsyncSession) -> None:
    """Every view, records first."""
    await create_cohort_records_view(session)
    await create_analyst_views(session)


async def refresh_views(session: AsyncSession) -> str | None:
    """Remake every view from the code as it is now: the dashboards' records and the analyst views.

    The API does this on every start, so a change to a view's definition reaches the database
    without a reload of the data. Returns None once they're remade, or why it skipped them.
    """
    tables = await existing_tables(session)
    if "cohort_membership" not in tables:
        return "the PDP data isn't loaded yet (mise run api:seed)"
    if VIEW_NAME in tables:
        return f"{VIEW_NAME} is still the old table (mise run api:migrate, then mise run api:seed)"
    if session.get_bind().dialect.name == "postgresql":
        # Held until the commit: a second process starting at the same time waits its turn.
        await session.execute(text(f"SELECT pg_advisory_xact_lock({_REFRESH_LOCK})"))
    await drop_views(session)
    await create_views(session)
    await session.commit()
    return None
