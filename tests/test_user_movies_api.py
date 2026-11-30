from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.routers.user_movies import get_user_movie_repository
from backend.app.schemas.user_movie import (
    MovieStatus,
    UserMovieUpdate,
    UserMovieResponse,
)


class FakeUserMovieRepository:
    def __init__(self):
        self.movies: dict[tuple[int, int], UserMovieResponse] = {}

    async def save_movie(
        self,
        telegram_id: int,
        tmdb_id: int,
        data: UserMovieUpdate,
    ) -> UserMovieResponse:

        key = (telegram_id, tmdb_id)
        existing = self.movies.get(key)

        movie = UserMovieResponse(
            tmdb_id=tmdb_id,
            title="Интерстеллар",
            status=data.status,
            added_at=(existing.added_at if existing else datetime.now(timezone.utc)),
        )

        self.movies[key] = movie

        return movie

    async def get_movies(
        self,
        telegram_id: int,
        status: MovieStatus | None = None,
    ) -> list[UserMovieResponse]:

        return [
            movie
            for (user_id, _), movie in self.movies.items()
            if user_id == telegram_id and (status is None or movie.status == status)
        ]

    async def delete_movie(
        self,
        telegram_id: int,
        tmdb_id: int,
    ) -> None:

        self.movies.pop((telegram_id, tmdb_id), None)


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("BOT_API_KEY", "test-api-key")

    repository = FakeUserMovieRepository()

    app.dependency_overrides[get_user_movie_repository] = lambda: repository

    try:
        with TestClient(
            app,
            headers={"X-API-Key": "test-api-key"},
        ) as test_client:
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


def test_get_movies(client):
    client.put(
        "/api/v1/users/123456789/movies/157336",
        json={"status": "want_to_watch"},
    )

    response = client.get("/api/v1/users/123456789/movies")

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["tmdb_id"] == 157336


def test_get_empty_movies(client):
    response = client.get("/api/v1/users/123456789/movies")

    assert response.status_code == 200
    assert response.json() == []


def test_filter_movies_by_status(client):
    client.put(
        "/api/v1/users/123456789/movies/157336",
        json={"status": "watched"},
    )

    client.put(
        "/api/v1/users/123456789/movies/550",
        json={"status": "want_to_watch"},
    )

    response = client.get(
        "/api/v1/users/123456789/movies",
        params={"status": "watched"},
    )

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["status"] == "watched"
    assert response.json()[0]["tmdb_id"] == 157336


def test_update_movie_without_duplicates(client):
    url = "/api/v1/users/123456789/movies/157336"

    client.put(url, json={"status": "want_to_watch"})
    client.put(url, json={"status": "watched"})

    response = client.get("/api/v1/users/123456789/movies")

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["status"] == "watched"


def test_delete_movie(client):
    url = "/api/v1/users/123456789/movies/157336"

    client.put(url, json={"status": "watched"})

    response = client.delete(url)

    assert response.status_code == 204
    assert response.content == b""

    response = client.get("/api/v1/users/123456789/movies")

    assert response.json() == []


def test_delete_missing_movie(client):
    response = client.delete("/api/v1/users/123456789/movies/157336")

    assert response.status_code == 204


def test_users_have_separate_movie_lists(client):
    client.put(
        "/api/v1/users/111/movies/157336",
        json={"status": "watched"},
    )

    client.put(
        "/api/v1/users/222/movies/550",
        json={"status": "want_to_watch"},
    )

    response = client.get("/api/v1/users/111/movies")

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["tmdb_id"] == 157336


def test_invalid_status_filter(client):
    response = client.get(
        "/api/v1/users/123456789/movies",
        params={"status": "watching"},
    )

    assert response.status_code == 422
