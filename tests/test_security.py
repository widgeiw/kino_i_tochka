import pytest
from fastapi.testclient import TestClient

from backend.app.main import app


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("BOT_API_KEY", "test-api-key")

    with TestClient(app) as test_client:
        yield test_client


@pytest.mark.parametrize(
    "method, url, body",
    [
        (
            "POST",
            "/api/v1/users",
            {"telegram_id": 123456789},
        ),
        (
            "PUT",
            "/api/v1/users/123456789/movies/157336",
            {"status": "watched"},
        ),
        (
            "GET",
            "/api/v1/users/123456789/movies",
            None,
        ),
        (
            "DELETE",
            "/api/v1/users/123456789/movies/157336",
            None,
        ),
        ("GET", "/api/v1/movies/157336/reviews", None),
        ("PUT", "/api/v1/movies/157336/reviews", {"telegram_id": 123456789, "rating": 9}),
        ("DELETE", "/api/v1/movies/157336/reviews/123456789", None),
        ("GET", "/api/v1/users/123456789/statistics", None),
    ],
)
@pytest.mark.parametrize(
    "headers",
    [
        {},
        {"X-API-Key": "wrong-key"},
        {"X-API-Key": ""},
    ],
)
def test_unauthorized_request(client, method, url, body, headers):
    response = client.request(
        method,
        url,
        json=body,
        headers=headers,
    )

    assert response.status_code == 403


def test_api_key_not_configured(client, monkeypatch):
    monkeypatch.delenv("BOT_API_KEY", raising=False)

    response = client.get(
        "/api/v1/users/123456789/movies",
        headers={"X-API-Key": "test-api-key"},
    )

    assert response.status_code == 503


def test_health_without_api_key(client):
    response = client.get("/health")

    assert response.status_code == 200


def test_database_pool_timeout(client):
    from sqlalchemy.exc import TimeoutError
    from backend.app.routers.user_movies import get_user_movie_repository

    def unavailable_repository():
        raise TimeoutError("Pool exhausted")

    app.dependency_overrides[get_user_movie_repository] = unavailable_repository
    try:
        response = client.get(
            "/api/v1/users/123456789/movies",
            headers={"X-API-Key": "test-api-key"},
        )
        assert response.status_code == 503
        assert response.headers["Retry-After"] == "1"
    finally:
        app.dependency_overrides.pop(get_user_movie_repository, None)
