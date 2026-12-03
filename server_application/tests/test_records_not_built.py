"""While the dashboards' records aren't built, every page that reads data says how to build them,
and no SQL error reaches the app."""

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from httpx import Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.mock_data.analyst_views import create_views, drop_views
from app.mock_data.cohort_records import RECORDS_NOT_BUILT, VIEW_NAME
from tests.database import with_session

needs_postgresql = pytest.mark.skipif(
    settings.database_engine != "postgresql", reason="Charts and SQL run on PostgreSQL."
)
pytestmark = pytest.mark.usefixtures("normalized_tables")


async def _drop_views(session: AsyncSession) -> None:
    await drop_views(session)
    await session.commit()


async def _create_views(session: AsyncSession) -> None:
    await create_views(session)
    await session.commit()


@pytest.fixture
def records_missing() -> Iterator[None]:
    """The records and analyst views dropped, as mid-seed or before any seed; made again after."""
    with_session(_drop_views)
    yield
    with_session(_create_views)


def _assert_says_records_not_built(response: Response) -> None:
    assert response.status_code == 503
    error = response.json()["error"]
    assert error["code"] == "records_not_built"
    assert error["message"] == RECORDS_NOT_BUILT
    assert VIEW_NAME not in response.text


@pytest.mark.usefixtures("records_missing")
@pytest.mark.parametrize(
    "path",
    [
        "/api/v1/dashboards/student-support",
        "/api/v1/dashboards/filter-options?organization=EXAMPLE_B",
    ],
)
def test_dashboards_say_the_records_arent_built(client: TestClient, path: str) -> None:
    _assert_says_records_not_built(client.get(path))


@needs_postgresql
@pytest.mark.usefixtures("records_missing")
def test_insight_preview_and_sql_say_the_records_arent_built(client: TestClient) -> None:
    preview = client.post(
        "/api/v1/insights/preview",
        json={
            "definition": {
                "question": "How is retention doing?",
                "title": "Retention, by cohort",
                "keywords": ["retention"],
                "bullets": [],
                "chart": {"measures": ["retention"], "across": "cohort_year"},
            },
            "college": "EXAMPLE_B",
        },
    )
    _assert_says_records_not_built(preview)
    _assert_says_records_not_built(
        client.post("/api/v1/sql/query", json={"sql": f"SELECT * FROM {VIEW_NAME}"})
    )


@needs_postgresql
def test_a_typo_still_shows_the_databases_own_message(client: TestClient) -> None:
    response = client.post("/api/v1/sql/query", json={"sql": "SELECT * FROM no_such_view"})
    assert response.status_code == 400
    assert "no_such_view" in response.json()["error"]["message"]
