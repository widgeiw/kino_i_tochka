
import os

import pytest

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select, text, func
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker

from backend.app.main import app
from backend.app.core.database import get_db
from backend.app.models.user import User
from backend.app.models.movie import Movie
from backend.app.models.review import Review
from backend.app.models.user_movie import UserMovie

import backend.app.routers.reviews as review_routes


TEST_DATABASE_URL = os.getenv("TEST_DATABASE_URL")

pytestmark = pytest.mark.skipif(
    not TEST_DATABASE_URL,
    reason="TEST_DATABASE_URL is not configured",
)


# ---------- Test database ----------


@pytest.fixture(scope="module")
def test_engine():
    url = make_url(TEST_DATABASE_URL)

    if url.database != "kino_test_db":
        pytest.fail("Only kino_test_db is allowed")

    engine = create_engine(
        TEST_DATABASE_URL,
        pool_pre_ping=True,
    )

    yield engine

    engine.dispose()


@pytest.fixture
def db(test_engine):
    Session = sessionmaker(bind=test_engine)

    # Clean the test database before each test
    with test_engine.begin() as connection:
        connection.execute(text("""
            TRUNCATE TABLE
                reviews,
                user_movies,
                movies,
                users
            RESTART IDENTITY CASCADE
        """))

    session = Session()

    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def client(test_engine, db, monkeypatch):
    Session = sessionmaker(bind=test_engine)

    def override_get_db():
        session = Session()

        try:
            yield session
        finally:
            session.close()

    async def fake_tmdb_get(path, params=None):
        movie_id = int(path.split("/")[-1])

        return {
            "id": movie_id,
            "title": f"Test movie {movie_id}",
            "overview": "Test description",
            "release_date": "2014-11-05",
            "vote_average": 8.5,
            "poster_path": None,
            "runtime": 150,
        }

    monkeypatch.setattr(
        review_routes,
        "tmdb_get",
        fake_tmdb_get,
    )

    monkeypatch.setenv("BOT_API_KEY", "test-api-key")

    app.dependency_overrides[get_db] = override_get_db

    try:
        with TestClient(
            app,
            headers={"X-API-Key": "test-api-key"},
        ) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.pop(get_db, None)


# ---------- Helper function ----------


def create_review(
    client,
    movie_id=157336,
    telegram_id=123456789,
    rating=9,
    review_text="Great movie!",
):
    return client.put(
        f"/api/v1/movies/{movie_id}/reviews",
        json={
            "telegram_id": telegram_id,
            "username": "test_user",
            "rating": rating,
            "review_text": review_text,
        },
    )


# ---------- Review integration tests ----------


def test_create_review_in_database(client, db):
    response = create_review(client)

    assert response.status_code == 200
    assert response.json()["rating"] == 9

    review = db.execute(
        select(Review)
    ).scalar_one()

    assert review.rating == 9
    assert review.review_text == "Great movie!"

    user = db.execute(
        select(User)
    ).scalar_one()

    movie = db.execute(
        select(Movie)
    ).scalar_one()

    assert user.telegram_id == 123456789
    assert movie.tmdb_id == 157336

    assert review.user_id == user.id
    assert review.movie_id == movie.id


def test_update_review_without_duplicates(client, db):
    first = create_review(client, rating=9)

    second = create_review(
        client,
        rating=7,
        review_text="Updated review",
    )

    assert first.status_code == 200
    assert second.status_code == 200

    assert first.json()["id"] == second.json()["id"]

    count = db.scalar(
        select(func.count()).select_from(Review)
    )

    assert count == 1

    review = db.execute(
        select(Review)
    ).scalar_one()

    assert review.rating == 7
    assert review.review_text == "Updated review"


def test_multiple_users_review_same_movie(client, db):
    first = create_review(
        client,
        telegram_id=111111111,
        rating=9,
    )

    second = create_review(
        client,
        telegram_id=222222222,
        rating=7,
    )

    assert first.status_code == 200
    assert second.status_code == 200

    reviews_count = db.scalar(
        select(func.count()).select_from(Review)
    )

    movies_count = db.scalar(
        select(func.count()).select_from(Movie)
    )

    users_count = db.scalar(
        select(func.count()).select_from(User)
    )

    assert reviews_count == 2
    assert movies_count == 1
    assert users_count == 2


def test_get_movie_reviews(client):
    assert create_review(client).status_code == 200

    response = client.get(
        "/api/v1/movies/157336/reviews"
    )

    assert response.status_code == 200

    reviews = response.json()

    assert len(reviews) == 1
    assert reviews[0]["rating"] == 9
    assert reviews[0]["username"] == "test_user"


def test_rating_without_review_text(client, db):
    response = create_review(
        client,
        review_text=None,
    )

    assert response.status_code == 200

    review = db.execute(
        select(Review)
    ).scalar_one()

    assert review.rating == 9
    assert review.review_text is None


@pytest.mark.parametrize("rating", [0, -1, 11])
def test_invalid_rating_not_saved(client, db, rating):
    response = create_review(
        client,
        rating=rating,
    )

    assert response.status_code == 422

    count = db.scalar(
        select(func.count()).select_from(Review)
    )

    assert count == 0


def test_delete_review(client, db):
    assert create_review(client).status_code == 200

    response = client.delete(
        "/api/v1/movies/157336/reviews/123456789"
    )

    assert response.status_code == 204

    count = db.scalar(
        select(func.count()).select_from(Review)
    )

    assert count == 0


def test_delete_missing_review(client):
    response = client.delete(
        "/api/v1/movies/157336/reviews/123456789"
    )

    assert response.status_code == 404


# ---------- Statistics integration tests ----------


def test_user_statistics(client, db):
    assert create_review(
        client,
        movie_id=157336,
        rating=10,
        review_text="Excellent",
    ).status_code == 200

    assert create_review(
        client,
        movie_id=550,
        rating=8,
        review_text=None,
    ).status_code == 200

    assert create_review(
        client,
        movie_id=27205,
        rating=6,
        review_text=None,
    ).status_code == 200

    user = db.execute(
        select(User).where(
            User.telegram_id == 123456789
        )
    ).scalar_one()

    movies = db.execute(
        select(Movie)
    ).scalars().all()

    movie_ids = {
        movie.tmdb_id: movie.id
        for movie in movies
    }

    db.add_all([
        UserMovie(
            user_id=user.id,
            movie_id=movie_ids[157336],
            status="watched",
        ),
        UserMovie(
            user_id=user.id,
            movie_id=movie_ids[550],
            status="watched",
        ),
        UserMovie(
            user_id=user.id,
            movie_id=movie_ids[27205],
            status="want_to_watch",
        ),
    ])

    db.commit()

    response = client.get(
        "/api/v1/users/123456789/statistics"
    )

    assert response.status_code == 200

    result = response.json()

    assert result["watched_count"] == 2
    assert result["wishlist_count"] == 1
    assert result["ratings_count"] == 3
    assert result["reviews_count"] == 1
    assert result["average_rating"] == 8.0
    assert result["total_watch_time"] == 300


def test_empty_user_statistics(client, db):
    user = User(
        telegram_id=123456789,
        username="new_user",
    )

    db.add(user)
    db.commit()

    response = client.get(
        "/api/v1/users/123456789/statistics"
    )

    assert response.status_code == 200

    result = response.json()

    assert result["watched_count"] == 0
    assert result["wishlist_count"] == 0
    assert result["ratings_count"] == 0
    assert result["reviews_count"] == 0
    assert result["average_rating"] is None
    assert result["total_watch_time"] == 0


def test_statistics_after_review_deletion(client):
    assert create_review(client).status_code == 200

    response = client.delete(
        "/api/v1/movies/157336/reviews/123456789"
    )

    assert response.status_code == 204

    response = client.get(
        "/api/v1/users/123456789/statistics"
    )

    assert response.status_code == 200
    assert response.json()["ratings_count"] == 0
    assert response.json()["reviews_count"] == 0
    assert response.json()["average_rating"] is None


def test_statistics_user_not_found(client):
    response = client.get(
        "/api/v1/users/999999999/statistics"
    )

    assert response.status_code == 404
