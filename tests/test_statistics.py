
from unittest.mock import MagicMock
from decimal import Decimal

from backend.app.services.statistics import get_user_statistics


def create_mock_db(
    watched=0,
    wishlist=0,
    ratings=0,
    reviews=0,
    average=None,
    watch_time=0,
):
    db = MagicMock()

    user = MagicMock()
    user.id = 1
    user.telegram_id = 123456789
    user.username = "test_user"

    db.execute.return_value.scalar_one_or_none.return_value = user

    db.execute.return_value.one.side_effect = [
        (watched, wishlist, watch_time),
        (ratings, reviews, average),
    ]

    return db


def test_full_statistics():
    db = create_mock_db(
        watched=2,
        wishlist=1,
        ratings=2,
        reviews=1,
        average=Decimal("9.0"),
        watch_time=308,
    )

    result = get_user_statistics(db, 123456789)

    assert result == {
        "telegram_id": 123456789,
        "username": "test_user",
        "watched_count": 2,
        "wishlist_count": 1,
        "ratings_count": 2,
        "reviews_count": 1,
        "average_rating": 9.0,
        "total_watch_time": 308,
    }


def test_empty_statistics():
    db = create_mock_db()

    result = get_user_statistics(db, 123456789)

    assert result["watched_count"] == 0
    assert result["wishlist_count"] == 0
    assert result["ratings_count"] == 0
    assert result["reviews_count"] == 0
    assert result["average_rating"] is None
    assert result["total_watch_time"] == 0


def test_average_rating_rounding():
    db = create_mock_db(
        ratings=3,
        average=Decimal("8.6666666667"),
    )

    result = get_user_statistics(db, 123456789)

    assert result["average_rating"] == 8.67


def test_ratings_without_reviews():
    db = create_mock_db(
        ratings=5,
        reviews=0,
        average=Decimal("7.4"),
    )

    result = get_user_statistics(db, 123456789)

    assert result["ratings_count"] == 5
    assert result["reviews_count"] == 0
    assert result["average_rating"] == 7.4


def test_watched_movies_without_ratings():
    db = create_mock_db(
        watched=3,
        watch_time=420,
    )

    result = get_user_statistics(db, 123456789)

    assert result["watched_count"] == 3
    assert result["ratings_count"] == 0
    assert result["average_rating"] is None
    assert result["total_watch_time"] == 420


def test_wishlist_statistics():
    db = create_mock_db(wishlist=10)

    result = get_user_statistics(db, 123456789)

    assert result["wishlist_count"] == 10
    assert result["watched_count"] == 0
    assert result["total_watch_time"] == 0


def test_large_statistics():
    db = create_mock_db(
        watched=10000,
        wishlist=5000,
        ratings=8000,
        reviews=3000,
        average=Decimal("8.25"),
        watch_time=1200000,
    )

    result = get_user_statistics(db, 123456789)

    assert result["watched_count"] == 10000
    assert result["wishlist_count"] == 5000
    assert result["ratings_count"] == 8000
    assert result["reviews_count"] == 3000
    assert result["average_rating"] == 8.25
    assert result["total_watch_time"] == 1200000


def test_user_without_username():
    db = create_mock_db()

    user = db.execute.return_value.scalar_one_or_none.return_value
    user.username = None

    result = get_user_statistics(db, 123456789)

    assert result["username"] is None


def test_user_not_found():
    db = MagicMock()

    db.execute.return_value.scalar_one_or_none.return_value = None

    result = get_user_statistics(db, 999999999)

    assert result is None

    db.execute.assert_called_once()


def test_statistics_does_not_modify_database():
    db = create_mock_db()

    get_user_statistics(db, 123456789)

    db.commit.assert_not_called()
    db.delete.assert_not_called()
    db.add.assert_not_called()
    db.flush.assert_not_called()


def test_statistics_uses_three_queries():
    db = create_mock_db()
    get_user_statistics(db, 123456789)
    assert db.execute.call_count == 3
