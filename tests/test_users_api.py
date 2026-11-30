from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.routers.users import get_user_repository
from backend.app.schemas.user import UserCreate, UserResponse


class FakeUserRepository:
    def upsert_user(self, user: UserCreate) -> UserResponse:
        return UserResponse(
            id=1,
            telegram_id=user.telegram_id,
            username=user.username,
            created_at=datetime.now(timezone.utc),
        )


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("BOT_API_KEY", "test-api-key")
    app.dependency_overrides[get_user_repository] = lambda: FakeUserRepository()

    try:
        yield TestClient(
            app,
            headers={"X-API-Key": "test-api-key"},
        )
    finally:
        app.dependency_overrides.pop(get_user_repository, None)


def test_register_user(client):
    response = client.post(
        "/api/v1/users", json={"telegram_id": 123456789, "username": "test_user"}
    )

    assert response.status_code == 200
    assert response.json()["telegram_id"] == 123456789
    assert response.json()["username"] == "test_user"
    assert response.json()["id"] == 1


def test_invalid_telegram_id(client):
    response = client.post(
        "/api/v1/users", json={"telegram_id": -1, "username": "test_user"}
    )

    assert response.status_code == 422
