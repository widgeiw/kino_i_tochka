import os
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, text

from backend.app.main import app


@pytest.fixture
def db_client(monkeypatch):
    monkeypatch.setenv("BOT_API_KEY", "test-api-key")
    if os.getenv("RUN_DB_TESTS") != "1":
        pytest.skip("Интеграционные тесты отключены")

    from backend.app.core.database import engine, SessionLocal
    from backend.app.models.user import User
    from backend.app.models.movie import Movie
    from backend.app.repositories import user_movies

    if engine.url.database not in {"kino_test_db", "kino_i_tochka_test"}:
        pytest.fail("Подключена не тестовая база!")

    with engine.connect() as connection:
        assert (
            connection.scalar(text("SELECT current_database()")) == engine.url.database
        )

    telegram_id = 10**12 + uuid4().int % 10**12
    tmdb_id = 10**9 + uuid4().int % 10**9

    async def fake_tmdb_get(*args, **kwargs):
        return {
            "id": tmdb_id,
            "title": "Тестовый фильм",
            "overview": "Описание фильма",
            "release_date": "2014-11-07",
            "vote_average": 8.5,
            "poster_path": None,
            "runtime": 169,
        }

    monkeypatch.setattr(user_movies, "tmdb_get", fake_tmdb_get)

    try:
        with TestClient(
            app,
            headers={"X-API-Key": "test-api-key"},
        ) as client:
            yield client, telegram_id, tmdb_id

    finally:
        with SessionLocal.begin() as session:
            session.execute(delete(User).where(User.telegram_id == telegram_id))

            session.execute(delete(Movie).where(Movie.tmdb_id == tmdb_id))


def test_user_registration(db_client):
    client, telegram_id, _ = db_client

    response = client.post(
        "/api/v1/users",
        json={
            "telegram_id": telegram_id,
            "username": "test_user",
        },
    )

    assert response.status_code == 200

    user_id = response.json()["id"]

    response = client.post(
        "/api/v1/users",
        json={
            "telegram_id": telegram_id,
            "username": "new_username",
        },
    )

    assert response.status_code == 200
    assert response.json()["id"] == user_id
    assert response.json()["username"] == "new_username"


def test_movie_lifecycle(db_client):
    client, telegram_id, tmdb_id = db_client

    response = client.post(
        "/api/v1/users",
        json={
            "telegram_id": telegram_id,
            "username": "test_user",
        },
    )

    assert response.status_code == 200

    url = f"/api/v1/users/{telegram_id}/movies"
    movie_url = f"{url}/{tmdb_id}"

    response = client.put(
        movie_url,
        json={"status": "want_to_watch"},
    )

    assert response.status_code == 200

    response = client.get(url)

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["tmdb_id"] == tmdb_id
    assert response.json()[0]["status"] == "want_to_watch"

    response = client.put(
        movie_url,
        json={"status": "watched"},
    )

    assert response.status_code == 200

    response = client.get(url, params={"status": "watched"})

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["status"] == "watched"

    response = client.get(url, params={"status": "want_to_watch"})

    assert response.status_code == 200
    assert response.json() == []

    response = client.get(url)

    assert response.status_code == 200
    assert len(response.json()) == 1

    response = client.delete(movie_url)

    assert response.status_code == 204

    response = client.get(url)

    assert response.status_code == 200
    assert response.json() == []


def test_user_not_found(db_client):
    client, telegram_id, tmdb_id = db_client

    response = client.get(f"/api/v1/users/{telegram_id}/movies")

    assert response.status_code == 404

    response = client.put(
        f"/api/v1/users/{telegram_id}/movies/{tmdb_id}",
        json={"status": "watched"},
    )

    assert response.status_code == 404


def test_user_movies_isolation(db_client):
    from backend.app.core.database import SessionLocal
    from backend.app.models.user import User

    client, telegram_id, tmdb_id = db_client
    second_user = telegram_id + 10**12

    try:
        for user_id in (telegram_id, second_user):
            response = client.post(
                "/api/v1/users",
                json={"telegram_id": user_id},
            )
            assert response.status_code == 200

        first_url = f"/api/v1/users/{telegram_id}/movies"
        second_url = f"/api/v1/users/{second_user}/movies"

        response = client.put(
            f"{first_url}/{tmdb_id}",
            json={"status": "watched"},
        )
        assert response.status_code == 200

        response = client.get(second_url)
        assert response.status_code == 200
        assert response.json() == []

        response = client.put(
            f"{second_url}/{tmdb_id}",
            json={"status": "want_to_watch"},
        )
        assert response.status_code == 200

        response = client.delete(f"{first_url}/{tmdb_id}")
        assert response.status_code == 204

        response = client.get(second_url)
        assert response.status_code == 200
        assert len(response.json()) == 1
        assert response.json()[0]["status"] == "want_to_watch"

    finally:
        with SessionLocal.begin() as session:
            session.execute(delete(User).where(User.telegram_id == second_user))
