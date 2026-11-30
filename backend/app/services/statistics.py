from sqlalchemy import select, func
from sqlalchemy.orm import Session

from backend.app.models.user import User
from backend.app.models.movie import Movie
from backend.app.models.user_movie import UserMovie
from backend.app.models.review import Review


def get_user_statistics(
    db: Session,
    telegram_id: int,
) -> dict | None:

    user = db.execute(
        select(User).where(
            User.telegram_id == telegram_id
        )
    ).scalar_one_or_none()

    if user is None:
        return None

    watched_count = db.scalar(
        select(func.count(UserMovie.id))
        .where(
            UserMovie.user_id == user.id,
            UserMovie.status == "watched",
        )
    )

    wishlist_count = db.scalar(
        select(func.count(UserMovie.id))
        .where(
            UserMovie.user_id == user.id,
            UserMovie.status == "want_to_watch",
        )
    )

    ratings_count = db.scalar(
        select(func.count(Review.id))
        .where(Review.user_id == user.id)
    )

    reviews_count = db.scalar(
        select(func.count(Review.id))
        .where(
            Review.user_id == user.id,
            Review.review_text.is_not(None),
            func.trim(Review.review_text) != "",
        )
    )

    average_rating = db.scalar(
        select(func.avg(Review.rating))
        .where(Review.user_id == user.id)
    )

    total_watch_time = db.scalar(
        select(
            func.coalesce(func.sum(Movie.runtime), 0)
        )
        .join(
            UserMovie,
            UserMovie.movie_id == Movie.id,
        )
        .where(
            UserMovie.user_id == user.id,
            UserMovie.status == "watched",
        )
    )

    return {
        "telegram_id": user.telegram_id,
        "username": user.username,
        "watched_count": watched_count,
        "wishlist_count": wishlist_count,
        "ratings_count": ratings_count,
        "reviews_count": reviews_count,
        "average_rating": (
            round(float(average_rating), 2)
            if average_rating is not None
            else None
        ),
        "total_watch_time": total_watch_time,
    }