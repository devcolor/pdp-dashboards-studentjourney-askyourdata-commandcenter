"""AR cohort records: the dashboards' view onto the normalized tables, a row per student per cohort.

The normalized tables hold what the files say, as the files' codes. The ar_cohort_records view
translates every PDP code to our vocabulary, in one place: the label maps below become its SQL.
Blanks and unknown codes become empty values or "Unknown", never a guess. No student id leaves the
view, and Pell and financial aid aren't in it. Colleges' own data joins in too: tutored_year_1
comes from their tutoring uploads.

On PostgreSQL it's a materialized view: the database keeps the SELECT's result, so pages read stored
rows instead of redoing every join. It's made from this one SQL, never filled by hand, and a load
makes it afresh. Beside it, ar_cohort_records_live is the same SQL as a plain view, always current,
and cohort_records_drift compares the two (mise run api:check-records). Anything that later writes
to the tables between loads calls refresh_cohort_records in the same transaction: every college
upload does (app/services/uploads/ingest.py). On SQLite, which has no materialized views, it's a
plain view, current by definition.

The pipeline drops and rebuilds its tables on every load, so the views (and the index they lean on)
are dropped before a load and made again after it, with the analyst views
(app/mock_data/analyst_views.py). The API also remakes them on every start, so a change to the SQL
here reaches the database without reloading any data.
"""

from sqlalchemy import (
    Boolean,
    Column,
    Connection,
    Float,
    Integer,
    MetaData,
    String,
    Table,
    inspect,
    text,
)
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncSession

from app.db.tables import existing_tables
from app.mock_data.ar_cohort_file import ORGANIZATION_PROFILES

MOCK_COLLEGE_CODE = "MOCK"
MOCK_COLLEGE_NAME = "MockCollege"
# The pipeline loads every student into institution 1, its placeholder, which stays MockCollege's.
MOCK_COLLEGE_INSTITUTION_ID = 1
INSTITUTION_IDS = {
    MOCK_COLLEGE_CODE: MOCK_COLLEGE_INSTITUTION_ID,
    **{profile.code: index for index, profile in enumerate(ORGANIZATION_PROFILES, start=2)},
}
ORGANIZATION_CODES = {institution_id: code for code, institution_id in INSTITUTION_IDS.items()}

UNKNOWN = "Unknown"

TERM_LABELS = {"FALL": "Fall", "SPRING": "Spring", "SUMMER": "Summer", "WINTER": "Winter"}
ENROLLMENT_TYPE_LABELS = {
    "First-Time": "First-Time",
    "Transfer-In": "Transfer-In",
    "Re-admit": "Re-Admit",
    "Continuing": "Continuing",
}
ENROLLMENT_INTENSITY_LABELS = {"Full-Time": "Full-Time", "Part-Time": "Part-Time"}
GENDER_LABELS = {"F": "Female", "M": "Male", "X": "Non-Binary"}
AGE_GROUP_LABELS = {
    "20 and younger": "20 and younger",
    ">20 - 24": "21 to 24",
    "Older than 24": "Older than 24",
}
# The pipeline's data fixes restore the labels the mock files cut short; this is just shorter.
RACE_LABELS = {"Hispanic": "Hispanic or Latino"}
# "Nonresident alien" is a citizenship status the file reports in place of a student's race, so
# their race is unknown. The original value stays in the normalized tables.
RACE_UNKNOWN_CODES = {"", "UK", "Unknown", "UNKNOWN", "Nonresident alien"}
YES_NO = {"Y": True, "N": False}
# C completed, D did not, NA did not attempt (so did not complete). Blank: the file doesn't say.
GATEWAY_COMPLETED = {"C": True, "D": False, "NA": False}
DELIVERY_METHOD_LABELS = {"O": "Online", "F": "On campus", "H": "Hybrid"}

VIEW_NAME = "ar_cohort_records"
# The same SQL as a plain view (PostgreSQL only): always current, to check the stored copy against.
LIVE_VIEW_NAME = "ar_cohort_records_live"
# Each student's first-year courses, looked up per student for their course modality.
_DELIVERY_INDEX = "ix_course_enrollment_student_cohort"

# The view's columns, for the dashboards' queries. Its own metadata, so migrations never see it.
cohort_records = Table(
    VIEW_NAME,
    MetaData(),
    Column("organization", String),
    Column("cohort_year", Integer),
    Column("cohort_term", String),
    Column("enrollment_type", String),
    Column("enrollment_intensity", String),
    Column("gender", String),
    Column("race_ethnicity", String),
    Column("age_group", String),
    # Empty where the file doesn't say, so unknowns aren't counted as "no".
    Column("first_generation", Boolean),
    # From the course file: where most first-year courses were taught ("Unknown" without any).
    Column("course_modality", String),
    Column("credits_attempted_year_1", Float),
    Column("credits_earned_year_1", Float),
    Column("completed_gateway_math_year_1", Boolean),
    Column("completed_gateway_english_year_1", Boolean),
    # Enrolled the next fall at this institution (retention) or at any institution (persistence).
    Column("retained_next_year", Boolean),
    Column("persisted_next_year", Boolean),
    # Years from first enrollment to a credential; empty for students without one yet.
    Column("years_to_credential", Float),
    # From the college's own tutoring upload, not PDP: tutored in the cohort's first academic year.
    # Empty for a college that hasn't uploaded tutoring data.
    Column("tutored_year_1", Boolean),
)
_TUTORING_TABLE = "tutoring_participation"


def _quote(value: object) -> str:
    """A SQL literal: a string in quotes, a bool as TRUE or FALSE."""
    if isinstance(value, bool):
        return "TRUE" if value else "FALSE"
    return "'" + str(value).replace("'", "''") + "'"


def _translate(column: str, labels: dict[str, object], otherwise: str = _quote(UNKNOWN)) -> str:
    """CASE column WHEN code THEN label ... ELSE otherwise END, from one of the label maps."""
    whens = " ".join(f"WHEN {_quote(code)} THEN {_quote(label)}" for code, label in labels.items())
    return f"CASE {column} {whens} ELSE {otherwise} END"


def organization_column(institution_id_column: str) -> str:
    """The college's code ("EXAMPLE_B") from its institution_id, AS organization. Used by every
    view."""
    whens = " ".join(
        f"WHEN {institution_id} THEN {_quote(code)}"
        for code, institution_id in INSTITUTION_IDS.items()
    )
    return f"CASE {institution_id_column} {whens} END AS organization"


def cohort_records_view_sql(has_tutoring: bool = True, with_student: bool = False) -> str:
    """The view's SELECT: every student in every cohort, in our vocabulary. Without the tutoring
    table yet (before its migration), tutored_year_1 is empty for everyone.

    `with_student` adds who each row is about and retention as the file gave it (blank while not yet
    known), for a server-side query that joins a college's own rows by student. The view itself
    never has them."""
    unknown_races = ", ".join(_quote(code) for code in sorted(RACE_UNKNOWN_CODES))
    race_labels = " ".join(
        f"WHEN s.race = {_quote(code)} THEN {_quote(label)}" for code, label in RACE_LABELS.items()
    )
    delivery_codes = ", ".join(_quote(code) for code in DELIVERY_METHOD_LABELS)
    # The delivery method of most of the cohort's first-year courses; a tie goes to the code that
    # sorts first. Per student, so a query for one college only does that college's students.
    first_year_delivery = (
        "(SELECT e.delivery_method FROM course_enrollment e JOIN term t ON t.term_id = e.term_id "
        "WHERE e.student_id = m.student_id AND e.cohort = m.cohort AND t.academic_year = m.cohort "
        f"AND e.delivery_method IN ({delivery_codes}) "
        "GROUP BY e.delivery_method ORDER BY count(*) DESC, e.delivery_method LIMIT 1)"
    )
    retained = "COALESCE(m.retention, FALSE)"
    # Known only for a college that has sent tutoring rows: then a row in the cohort's first
    # academic year ("2022-23" for the 2022 cohort) means tutored, and none means not.
    tutored = (
        f"CASE WHEN EXISTS (SELECT 1 FROM {_TUTORING_TABLE} a "
        "WHERE a.institution_id = s.institution_id) "
        f"THEN EXISTS (SELECT 1 FROM {_TUTORING_TABLE} a "
        "WHERE a.institution_id = s.institution_id AND a.student_id = m.student_id "
        "AND a.academic_year = m.cohort) END"
        if has_tutoring
        else "CAST(NULL AS BOOLEAN)"
    )
    student_columns = (
        ",\n  m.student_id, s.institution_id, m.retention AS retention_reported"
        if with_student
        else ""
    )
    return f"""SELECT
  {organization_column("s.institution_id")},
  -- "2022-23" is the cohort that started in fall 2022.
  CAST(substr(m.cohort, 1, 4) AS INTEGER) AS cohort_year,
  {_translate("m.cohort_term", TERM_LABELS)} AS cohort_term,
  {_translate("m.enrollment_type", ENROLLMENT_TYPE_LABELS)} AS enrollment_type,
  {_translate("m.enrollment_intensity_first_term", ENROLLMENT_INTENSITY_LABELS)}
    AS enrollment_intensity,
  {_translate("s.gender", GENDER_LABELS)} AS gender,
  CASE WHEN s.race IS NULL OR s.race IN ({unknown_races}) THEN {_quote(UNKNOWN)} {race_labels}
    ELSE s.race END AS race_ethnicity,
  {_translate("s.student_age", AGE_GROUP_LABELS)} AS age_group,
  {_translate("s.first_gen", YES_NO, "NULL")} AS first_generation,
  {_translate(first_year_delivery, DELIVERY_METHOD_LABELS)} AS course_modality,
  m.number_of_credits_attempted_yr_1 AS credits_attempted_year_1,
  m.number_of_credits_earned_yr_1 AS credits_earned_year_1,
  {_translate("m.completed_gateway_math_year1", GATEWAY_COMPLETED, "NULL")}
    AS completed_gateway_math_year_1,
  {_translate("m.completed_gateway_english_year1", GATEWAY_COMPLETED, "NULL")}
    AS completed_gateway_english_year_1,
  -- The files' Retention is continuing at this institution, their Persistence at another. Ours is
  -- the briefs' definition, continuing anywhere: either one, to confirm with Example College B.
  {retained} AS retained_next_year,
  ({retained} OR COALESCE(m.persistence, FALSE)) AS persisted_next_year,
  m.time_to_credential AS years_to_credential,
  {tutored} AS tutored_year_1{student_columns}
FROM cohort_membership m
JOIN student s ON s.student_id = m.student_id"""


def _is_postgresql(session: AsyncSession) -> bool:
    return session.get_bind().dialect.name == "postgresql"


async def drop_cohort_records_view(session: AsyncSession) -> None:
    """Before a load or a remake: the pipeline can't drop a table these views read."""
    if not _is_postgresql(session):
        await session.execute(text(f"DROP VIEW IF EXISTS {VIEW_NAME}"))
        return
    await session.execute(text(f"DROP MATERIALIZED VIEW IF EXISTS {VIEW_NAME}"))
    await session.execute(text(f"DROP VIEW IF EXISTS {LIVE_VIEW_NAME}"))


async def create_cohort_records_view(session: AsyncSession) -> None:
    """After a load: the records, and the index their per-student course lookup needs to be quick.
    On PostgreSQL, the stored copy (filled as it's made) and the live view beside it."""
    sql = cohort_records_view_sql(_TUTORING_TABLE in await existing_tables(session))
    await session.execute(
        text(
            f"CREATE INDEX IF NOT EXISTS {_DELIVERY_INDEX} "
            "ON course_enrollment (student_id, cohort)"
        )
    )
    if not _is_postgresql(session):
        await session.execute(text(f"CREATE VIEW {VIEW_NAME} AS {sql}"))
        return
    await session.execute(text(f"CREATE VIEW {LIVE_VIEW_NAME} AS {sql}"))
    await session.execute(text(f"CREATE MATERIALIZED VIEW {VIEW_NAME} AS {sql}"))
    # The dashboards filter by college first, then by cohort year.
    await session.execute(
        text(
            f"CREATE INDEX ix_{VIEW_NAME}_organization_cohort_year "
            f"ON {VIEW_NAME} (organization, cohort_year)"
        )
    )


async def refresh_cohort_records(session: AsyncSession) -> None:
    """Bring the stored copy up to date with the tables, after anything writes to them.

    Inside the caller's transaction, so the new rows and the refreshed copy commit together, or
    neither. Not CONCURRENTLY: that needs a unique key per row, which here would be a student's id,
    and the records never hold one. Pages wait for the refresh instead, a fraction of a second.
    """
    if _is_postgresql(session):
        await session.execute(text(f"REFRESH MATERIALIZED VIEW {VIEW_NAME}"))


# What every page that reads data says while the records are missing (app/core/errors.py).
RECORDS_NOT_BUILT = (
    'The dashboard records aren\'t built yet. Run "mise run api:seed", then try again.'
)


class RecordsNotBuiltError(Exception):
    """A read failed because the records view doesn't exist: nothing reads data until it does."""

    def __init__(self) -> None:
        super().__init__(RECORDS_NOT_BUILT)


async def records_built(connection: AsyncConnection) -> bool:
    """Whether the records view exists. The analyst views are dropped and made with it, so they're
    there too. A materialized view isn't in get_view_names on PostgreSQL, so those are asked for."""

    def has_records_view(sync_connection: Connection) -> bool:
        inspector = inspect(sync_connection)
        views = inspector.get_view_names()
        if sync_connection.dialect.name == "postgresql":
            views += inspector.get_materialized_view_names()
        return VIEW_NAME in views

    return await connection.run_sync(has_records_view)


async def cohort_records_drift(session: AsyncSession) -> int:
    """How many rows the stored copy and the live view disagree on, both ways. 0 means current.
    Always 0 on SQLite, where the records are a plain view."""
    if not _is_postgresql(session):
        return 0
    return await session.scalar(
        text(
            f"SELECT (SELECT count(*) FROM (SELECT * FROM {VIEW_NAME} EXCEPT ALL "
            f"SELECT * FROM {LIVE_VIEW_NAME}) a) + (SELECT count(*) FROM (SELECT * FROM "
            f"{LIVE_VIEW_NAME} EXCEPT ALL SELECT * FROM {VIEW_NAME}) b)"
        )
    )
