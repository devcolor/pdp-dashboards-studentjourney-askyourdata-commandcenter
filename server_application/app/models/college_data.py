"""Data a college sends us itself (data/colleges/README.md): every upload, and each dataset's rows.

Migrations make the tables before any upload; an upload only adds or replaces rows. A dataset's
rows always say which college they belong to, so one college or many works the same way.
"""

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, UUIDPrimaryKeyMixin
from app.db.types import JsonDocument


class DataUpload(UUIDPrimaryKeyMixin, Base):
    """One upload, passed or not, with its check report: the log of what each college sent."""

    __tablename__ = "data_uploads"

    # The college: 1 MockCollege, 2 EXAMPLE_B, 3 EXAMPLE_A
    # (app/mock_data/cohort_records.py INSTITUTION_IDS).
    institution_id: Mapped[int] = mapped_column(Integer, index=True)
    dataset: Mapped[str] = mapped_column(String(64))
    # As the browser named it. Reported back, never used as a path.
    file_name: Mapped[str] = mapped_column(String(255))
    sha256: Mapped[str] = mapped_column(String(64))
    row_count: Mapped[int]
    passed: Mapped[bool]
    # Whether its rows are in the dataset's table now: false for a failed upload, or one that
    # passed but couldn't load. The report says why.
    loaded: Mapped[bool]
    report: Mapped[dict[str, Any]] = mapped_column(JsonDocument)
    # Where the file was saved, from the repository root.
    stored_as: Mapped[str] = mapped_column(Text)
    # Who uploaded it: the name the uploader gave on Data Uploads, else "Anonymous" until sign-in;
    # "seed" for the sample files `mise run api:seed` sends. Empty for uploads from before the
    # activity log.
    uploaded_by: Mapped[str | None] = mapped_column(String(255))
    uploaded_at: Mapped[datetime] = mapped_column(server_default=func.now())


class UploadedRowMixin(UUIDPrimaryKeyMixin):
    """What every uploaded row holds besides its file's columns: its upload, its college, its
    student, and when and by whom it was uploaded (the same values as its upload's log entry).

    No foreign key to student: the data model's pipeline rebuilds that table on every PDP load, and
    a row whose student isn't in PDP is kept (the analyst view marks it unmatched).
    """

    upload_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("data_uploads.id"), index=True)
    institution_id: Mapped[int] = mapped_column(Integer, index=True)
    student_id: Mapped[str] = mapped_column(String(32), index=True)
    uploaded_at: Mapped[datetime]
    uploaded_by: Mapped[str | None] = mapped_column(String(255))


# Columns most datasets share, typed as their source.yaml checks them.
def _academic_year() -> Mapped[str]:
    return mapped_column(String(7))


def _academic_term() -> Mapped[str]:
    return mapped_column(String(16))


def _yes_no() -> Mapped[str]:
    """Y or N, kept as the college wrote it, as PDP's own files do."""
    return mapped_column(String(1))


def _score() -> Mapped[Decimal]:
    """A survey score, 1.00 to 5.00."""
    return mapped_column(Numeric(3, 2))


class TutoringParticipation(UploadedRowMixin, Base):
    """One student's tutoring in one program and term (sources/tutoring_participation/). Any
    college uploads it."""

    __tablename__ = "tutoring_participation"

    academic_year: Mapped[str] = _academic_year()
    academic_term: Mapped[str] = _academic_term()
    program_name: Mapped[str] = mapped_column(String(120))
    sessions_attended: Mapped[int]

    __table_args__ = (
        # One row per student, program and term at a college; the upload checks refuse repeats.
        UniqueConstraint(
            "institution_id",
            "student_id",
            "academic_year",
            "academic_term",
            "program_name",
            name="uq_tutoring_participation_student_program_term",
        ),
    )


# Each college's own datasets: each table holds one college's rows, and its name starts with the
# college's code (app/services/uploads/datasets.py college_of). Columns are the file's, in lower
# case. Surveys are stored as they arrive, one row per response and one column per question, with
# answers as given: nothing is scored or split.


class ExampleASenseOfBelonging(UploadedRowMixin, Base):
    """Example College A's sense-of-belonging survey (sources/example_a_sense_of_belonging/)."""

    __tablename__ = "example_a_sense_of_belonging"

    academic_year: Mapped[str] = _academic_year()
    academic_term: Mapped[str] = _academic_term()
    submitted_date: Mapped[date]
    community: Mapped[str | None] = mapped_column(Text)  # options separated by ;
    single_choice_1: Mapped[int | None]
    single_choice_2: Mapped[int | None]
    single_choice_3: Mapped[int | None]
    single_choice_4: Mapped[int | None]
    single_choice_5: Mapped[int | None]
    multichoice_1: Mapped[str | None] = mapped_column(Text)  # options separated by ;

    __table_args__ = (
        UniqueConstraint(
            "institution_id",
            "student_id",
            "academic_year",
            "academic_term",
            name="uq_example_a_sense_of_belonging_student_term",
        ),
    )


class ExampleAOrientationSurvey(UploadedRowMixin, Base):
    """Example College A's orientation survey (sources/example_a_orientation_survey/): one row per
    student, given when their cohort comes in. No demographics: those come from the student's PDP
    record."""

    __tablename__ = "example_a_orientation_survey"

    academic_year: Mapped[str] = _academic_year()
    academic_term: Mapped[str] = _academic_term()
    submitted_date: Mapped[date | None]
    orientation_experience: Mapped[int | None]  # 1 to 10
    information_valuable: Mapped[int | None]  # 1 to 10
    other_thing_to_see: Mapped[str | None] = mapped_column(Text)  # free text, never shown
    resources_used: Mapped[str | None] = mapped_column(Text)  # options separated by ;
    met_faculty_advisor: Mapped[str | None] = mapped_column(String(1))  # Y or N

    __table_args__ = (
        UniqueConstraint(
            "institution_id", "student_id", name="uq_example_a_orientation_survey_student"
        ),
    )


class ExampleANeedsAssessment(UploadedRowMixin, Base):
    """Example College A's needs assessment: which kinds of support a student says they need
    (sources/example_a_needs_assessment/)."""

    __tablename__ = "example_a_needs_assessment"

    academic_year: Mapped[str] = _academic_year()
    academic_term: Mapped[str] = _academic_term()
    submitted_date: Mapped[date]
    need_elder_family_support: Mapped[str] = _yes_no()
    need_housing: Mapped[str] = _yes_no()
    need_barriers: Mapped[str] = _yes_no()
    need_childcare: Mapped[str] = _yes_no()
    need_mental_health_support: Mapped[str] = _yes_no()
    need_food: Mapped[str] = _yes_no()
    need_heat_energy: Mapped[str] = _yes_no()
    need_transportation: Mapped[str] = _yes_no()
    need_medical: Mapped[str] = _yes_no()
    need_grief_cultural_support: Mapped[str] = _yes_no()
    need_trauma_informed_care: Mapped[str] = _yes_no()
    need_technology: Mapped[str] = _yes_no()

    __table_args__ = (
        UniqueConstraint(
            "institution_id",
            "student_id",
            "academic_year",
            "academic_term",
            name="uq_example_a_needs_assessment_student_term",
        ),
    )


class ExampleAWellnessCenterVisit(UploadedRowMixin, Base):
    """Visits to Example College A's wellness center, and the help given at each
    (sources/example_a_wellness_center_visit/)."""

    __tablename__ = "example_a_wellness_center_visit"

    visit_id: Mapped[str] = mapped_column(String(16))
    # The college's local time, as the form records it: no time zone.
    visit_timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=False))
    academic_year: Mapped[str] = _academic_year()
    academic_term: Mapped[str] = _academic_term()
    has_transportation: Mapped[str] = _yes_no()
    needs_transportation: Mapped[str] = _yes_no()
    has_housing: Mapped[str] = _yes_no()
    needs_housing: Mapped[str] = _yes_no()
    has_talking_circles: Mapped[str] = _yes_no()
    needs_talking_circles: Mapped[str] = _yes_no()
    has_free_store: Mapped[str] = _yes_no()
    needs_free_store: Mapped[str] = _yes_no()
    has_gas_card: Mapped[str] = _yes_no()
    needs_gas_card: Mapped[str] = _yes_no()
    gas_card_amount: Mapped[int | None]
    activity: Mapped[str | None] = mapped_column(String(64))
    resources_used: Mapped[str | None] = mapped_column(Text)  # options separated by ;

    __table_args__ = (
        UniqueConstraint(
            "institution_id", "visit_id", name="uq_example_a_wellness_center_visit_visit"
        ),
    )


class ExampleAClassAttendance(UploadedRowMixin, Base):
    """Example College A's class attendance: one row per student, class section and meeting
    (sources/example_a_class_attendance/). The course and section use PDP's course-file columns, so
    attendance joins to grades."""

    __tablename__ = "example_a_class_attendance"

    academic_year: Mapped[str] = _academic_year()
    academic_term: Mapped[str] = _academic_term()
    course_prefix: Mapped[str] = mapped_column(String(8))
    course_number: Mapped[str] = mapped_column(String(8))
    section_id: Mapped[str] = mapped_column(String(8))
    instructor_id: Mapped[str] = mapped_column(String(16))
    class_date: Mapped[date]
    # The section's meetings that date, counted from 1.
    meeting_number: Mapped[int]
    attendance_status: Mapped[str] = mapped_column(String(16))
    last_date_of_attendance: Mapped[date | None]

    __table_args__ = (
        UniqueConstraint(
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


class ExampleBEventAttendance(UploadedRowMixin, Base):
    """Example College B's event attendance: activities and clubs, and career prep, told apart by
    event_category (sources/example_b_event_attendance/)."""

    __tablename__ = "example_b_event_attendance"

    event_name: Mapped[str] = mapped_column(String(120))
    event_date: Mapped[date]
    academic_year: Mapped[str] = _academic_year()
    academic_term: Mapped[str] = _academic_term()
    event_category: Mapped[str] = mapped_column(String(16))
    event_type: Mapped[str] = mapped_column(String(32))

    __table_args__ = (
        UniqueConstraint(
            "institution_id",
            "student_id",
            "event_name",
            "event_date",
            name="uq_example_b_event_attendance_student_event",
        ),
    )


class ExampleBBelongingSurvey(UploadedRowMixin, Base):
    """Example College B's belonging survey scores (sources/example_b_belonging_survey/)."""

    __tablename__ = "example_b_belonging_survey"

    academic_year: Mapped[str] = _academic_year()
    academic_term: Mapped[str] = _academic_term()
    submitted_date: Mapped[date]
    culture_score: Mapped[Decimal] = _score()
    self_efficacy_mindset_score: Mapped[Decimal] = _score()

    __table_args__ = (
        UniqueConstraint(
            "institution_id",
            "student_id",
            "academic_year",
            "academic_term",
            name="uq_example_b_belonging_survey_student_term",
        ),
    )


class ExampleBMindsetSurvey(UploadedRowMixin, Base):
    """Example College B's mindset survey, before and after a year of events
    (sources/example_b_mindset_survey/)."""

    __tablename__ = "example_b_mindset_survey"

    academic_year: Mapped[str] = _academic_year()
    administration: Mapped[str] = mapped_column(String(8))  # PRE or POST
    submitted_date: Mapped[date]
    mindset_score: Mapped[Decimal] = _score()

    __table_args__ = (
        UniqueConstraint(
            "institution_id",
            "student_id",
            "academic_year",
            "administration",
            name="uq_example_b_mindset_survey_student_administration",
        ),
    )


class ExampleBGradSurvey(UploadedRowMixin, Base):
    """Example College B's graduating student survey (sources/example_b_grad_survey/). A student
    who earns a certificate and later a degree answers once for each."""

    __tablename__ = "example_b_grad_survey"

    graduation_year: Mapped[str] = _academic_year()
    submitted_date: Mapped[date]
    likert_1: Mapped[int | None]
    likert_2: Mapped[int | None]
    likert_3: Mapped[int | None]
    likert_4: Mapped[int | None]
    likert_5: Mapped[int | None]
    multichoice_1: Mapped[str | None] = mapped_column(Text)  # options separated by ;

    __table_args__ = (
        UniqueConstraint(
            "institution_id",
            "student_id",
            "graduation_year",
            name="uq_example_b_grad_survey_student_graduation",
        ),
    )


class ExampleBAlumniSurvey(UploadedRowMixin, Base):
    """Example College B's alumni survey, linked to the student
    (sources/example_b_alumni_survey/)."""

    __tablename__ = "example_b_alumni_survey"

    response_id: Mapped[str] = mapped_column(String(16))
    submitted_date: Mapped[date]
    graduation_year: Mapped[str | None] = _academic_year()
    likert_1: Mapped[int | None]
    likert_2: Mapped[int | None]
    likert_3: Mapped[int | None]
    multichoice_1: Mapped[str | None] = mapped_column(Text)  # options separated by ;

    __table_args__ = (
        UniqueConstraint(
            "institution_id", "response_id", name="uq_example_b_alumni_survey_response"
        ),
    )


# Every table an upload loads into, by dataset: tutoring, then each college's own.
class StudentKey(Base):
    """Each uploaded student's key: a random stand-in the analyst views show in place of their ID,
    so analysts can count students and join a college's datasets without seeing who they are.

    Made by the server when a student is first uploaded, and never changed. Nothing derives it
    from the ID, so neither the college nor an analyst can work it back. Only the views read it.
    """

    __tablename__ = "student_keys"

    institution_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    student_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    student_key: Mapped[str] = mapped_column(String(16), unique=True)


UPLOAD_TABLES = (
    TutoringParticipation,
    ExampleAOrientationSurvey,
    ExampleASenseOfBelonging,
    ExampleANeedsAssessment,
    ExampleAWellnessCenterVisit,
    ExampleAClassAttendance,
    ExampleBEventAttendance,
    ExampleBBelongingSurvey,
    ExampleBMindsetSurvey,
    ExampleBGradSurvey,
    ExampleBAlumniSurvey,
)
