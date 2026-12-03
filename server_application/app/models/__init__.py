"""Every model is imported here so Alembic autogenerate can see the full schema.

The dashboards' records aren't a model: they're a view, made by code
(app/mock_data/cohort_records.py).
"""

from app.db.base import Base
from app.models.access_link import AccessLink
from app.models.activity import ActivityLog
from app.models.college_data import DataUpload, TutoringParticipation
from app.models.college_settings import CollegeSettings
from app.models.document import Document
from app.models.insight import Insight, InsightCategory
from app.models.session import UserSession
from app.models.shared_page import SharedPage
from app.models.user import User

__all__ = [
    "AccessLink",
    "ActivityLog",
    "Base",
    "CollegeSettings",
    "DataUpload",
    "Document",
    "Insight",
    "InsightCategory",
    "SharedPage",
    "TutoringParticipation",
    "User",
    "UserSession",
]
