"""Signing a test client in as someone with given roles."""

from fastapi.testclient import TestClient

from app.core.access import AiFeature, Role
from app.models.user import UserStatus
from app.services.passwords import hash_password
from app.services.people import new_person
from tests.database import with_session

_TEST_PASSWORD = "correct horse 42"


def sign_in_as(
    client: TestClient,
    *roles: Role,
    email: str = "analyst@college.edu",
    given: tuple[AiFeature, ...] = (),
) -> None:
    """Add an active person with these roles, and the AI switches `given` beyond what their roles
    come with, and sign the client in as them: its later requests carry their session cookie."""

    async def add(session) -> None:
        person = new_person("Signed-in Analyst", email, list(roles), UserStatus.ACTIVE)
        for feature in given:
            person.set_ai_feature(feature, True)
        person.password_hash = hash_password(_TEST_PASSWORD)
        session.add(person)
        await session.commit()

    with_session(add)
    response = client.post(
        "/api/v1/auth/sign-in", json={"email": email, "password": _TEST_PASSWORD}
    )
    assert response.status_code == 204, response.text
