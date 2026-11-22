from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.routers.user_movies import get_user_movie_repository
from backend.app.schemas.user_movie import (
    UserMovieUpdate,
    UserMovieResponse,
)


class FakeUserMovieRepository:
    def save_movie(
        self,
        telegram_id: int,
        tmdb_id: int,
        data: UserMovieUpdate,
    ) -> UserMovieResponse:
        return UserMovieResponse(
            tmdb_id=tmdb_id,
            title="Интерстеллар",
            status=data.status,
            added_at=datetime.now(timezone.utc),
        )


@pytest.fixture
def client():
    app.dependency_overrides[get_user_movie_repository] = (
        lambda: FakeUserMovieRepository()
    )

    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.pop(get_user_movie_repository, None)


def test_add_movie(client):
    response = client.put(
        "/api/v1/users/123456789/movies/157336",
        json={"status": "want_to_watch"},
    )

    assert response.status_code == 200
    assert response.json()["tmdb_id"] == 157336
    assert response.json()["status"] == "want_to_watch"


def test_mark_movie_as_watched(client):
    response = client.put(
        "/api/v1/users/123456789/movies/157336",
        json={"status": "watched"},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "watched"


def test_invalid_status(client):
    response = client.put(
        "/api/v1/users/123456789/movies/157336",
        json={"status": "watching"},
    )

    assert response.status_code == 422


def test_invalid_movie_id(client):
    response = client.put(
        "/api/v1/users/123456789/movies/-1",
        json={"status": "watched"},
    )

    assert response.status_code == 422


def test_invalid_telegram_id(client):
    response = client.put(
        "/api/v1/users/-1/movies/157336",
        json={"status": "watched"},
    )

    assert response.status_code == 422
