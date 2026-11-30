import pytest
from pydantic import ValidationError

from backend.app.schemas.user import UserCreate
from backend.app.schemas.user_movie import UserMovieUpdate


def test_create_user():
    user = UserCreate(telegram_id=123456789, username="test_user")

    assert user.telegram_id == 123456789
    assert user.username == "test_user"


def test_user_without_username():
    user = UserCreate(telegram_id=123456789)

    assert user.username is None


def test_invalid_telegram_id():
    with pytest.raises(ValidationError):
        UserCreate(telegram_id=-1)


def test_valid_movie_status():
    movie = UserMovieUpdate(status="watched")

    assert movie.status == "watched"


def test_invalid_movie_status():
    with pytest.raises(ValidationError):
        UserMovieUpdate(status="watching")
