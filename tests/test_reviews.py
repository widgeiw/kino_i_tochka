
from unittest.mock import MagicMock, patch

import pytest
from pydantic import ValidationError

from backend.app.schemas.review import ReviewCreate
from backend.app.services.reviews import (
    save_review,
    delete_review,
    get_movie_reviews,
)


# ---------- Validation tests ----------


@pytest.mark.parametrize("rating", [1, 5, 10])
def test_valid_rating(rating):
    data = ReviewCreate(
        telegram_id=123456789,
        rating=rating,
    )

    assert data.rating == rating


@pytest.mark.parametrize("rating", [0, -1, 11, 100, 5.5, "5", True])
def test_invalid_rating(rating):
    with pytest.raises(ValidationError):
        ReviewCreate(
            telegram_id=123456789,
            rating=rating,
        )


def test_rating_without_review():
    data = ReviewCreate(
        telegram_id=123456789,
        rating=8,
    )

    assert data.review_text is None


def test_empty_review():
    data = ReviewCreate(
        telegram_id=123456789,
        rating=8,
        review_text="   ",
    )

    assert data.review_text is None


def test_review_text_normalization():
    data = ReviewCreate(
        telegram_id=123456789,
        rating=9,
        review_text="  Great movie!  ",
    )

    assert data.review_text == "Great movie!"


def test_review_max_length():
    data = ReviewCreate(
        telegram_id=123456789,
        rating=9,
        review_text="a" * 2000,
    )

    assert len(data.review_text) == 2000


def test_review_too_long():
    with pytest.raises(ValidationError):
        ReviewCreate(
            telegram_id=123456789,
            rating=9,
            review_text="a" * 2001,
        )


@pytest.mark.parametrize("telegram_id", [0, -1])
def test_invalid_telegram_id(telegram_id):
    with pytest.raises(ValidationError):
        ReviewCreate(
            telegram_id=telegram_id,
            rating=8,
        )


# ---------- Service tests ----------


@patch("backend.app.services.reviews.get_or_create_movie")
@patch("backend.app.services.reviews.get_or_create_user")
def test_save_review(mock_user, mock_movie):
    db = MagicMock()

    mock_user.return_value.id = 1
    mock_movie.return_value.id = 2

    review = MagicMock()
    review.rating = 9
    review.review_text = "Great movie!"

    db.execute.return_value.scalar_one.return_value = review

    data = ReviewCreate(
        telegram_id=123456789,
        username="test_user",
        rating=9,
        review_text="Great movie!",
    )

    movie_data = {
        "id": 157336,
        "title": "Interstellar",
    }

    result = save_review(db, data, movie_data)

    assert result.rating == 9
    assert result.review_text == "Great movie!"

    mock_user.assert_called_once_with(
        db, 123456789, "test_user"
    )

    mock_movie.assert_called_once_with(db, movie_data)

    db.commit.assert_called_once()
    db.refresh.assert_called_once_with(review)
    db.rollback.assert_not_called()


@patch("backend.app.services.reviews.get_or_create_user")
def test_save_review_rollback(mock_user):
    db = MagicMock()

    mock_user.side_effect = RuntimeError("Database error")

    data = ReviewCreate(
        telegram_id=123456789,
        rating=9,
    )

    with pytest.raises(RuntimeError):
        save_review(db, data, {"id": 157336})

    db.rollback.assert_called_once()
    db.commit.assert_not_called()


def test_delete_existing_review():
    db = MagicMock()
    review = MagicMock()

    db.execute.return_value.scalar_one_or_none.return_value = review

    result = delete_review(db, 123456789, 157336)

    assert result is True

    db.delete.assert_called_once_with(review)
    db.commit.assert_called_once()


def test_delete_missing_review():
    db = MagicMock()

    db.execute.return_value.scalar_one_or_none.return_value = None

    result = delete_review(db, 123456789, 157336)

    assert result is False

    db.delete.assert_not_called()
    db.commit.assert_not_called()


def test_delete_review_rollback():
    db = MagicMock()

    db.execute.side_effect = RuntimeError("Database error")

    with pytest.raises(RuntimeError):
        delete_review(db, 123456789, 157336)

    db.rollback.assert_called_once()
    db.commit.assert_not_called()


def test_get_empty_movie_reviews():
    db = MagicMock()

    db.execute.return_value.all.return_value = []

    result = get_movie_reviews(db, 157336)

    assert result == []


def test_get_movie_reviews():
    db = MagicMock()
    review = MagicMock()

    review.rating = 9
    review.review_text = "Great movie!"

    db.execute.return_value.all.return_value = [
        (review, "test_user")
    ]

    result = get_movie_reviews(db, 157336)

    assert len(result) == 1
    assert result[0]["username"] == "test_user"
    assert result[0]["rating"] == 9
    assert result[0]["review_text"] == "Great movie!"
