
from datetime import date

from sqlalchemy import select, func
from sqlalchemy.orm import Session
from sqlalchemy.dialects.postgresql import insert

from backend.app.models.user import User
from backend.app.models.movie import Movie
from backend.app.models.review import Review
from backend.app.schemas.review import ReviewCreate


def get_or_create_user(
    db: Session,
    telegram_id: int,
    username: str | None = None,
) -> User:

    stmt = insert(User).values(
        telegram_id=telegram_id,
        username=username,
    )

    stmt = stmt.on_conflict_do_nothing(
        index_elements=[User.telegram_id]
    )

    db.execute(stmt)

    return db.execute(
        select(User).where(
            User.telegram_id == telegram_id
        )
    ).scalar_one()


def get_or_create_movie(
    db: Session,
    movie_data: dict,
) -> Movie:

    release_date = movie_data.get("release_date")
    runtime = movie_data.get("runtime")

    stmt = insert(Movie).values(
        tmdb_id=movie_data["id"],
        title=(
            movie_data.get("title")
            or movie_data.get("original_title")
            or "Без названия"
        ),
        overview=movie_data.get("overview"),
        release_date=(
            date.fromisoformat(release_date)
            if release_date else None
        ),
        vote_average=movie_data.get("vote_average"),
        poster_path=movie_data.get("poster_path"),
        runtime=runtime if runtime and runtime > 0 else None,
    )

    stmt = stmt.on_conflict_do_nothing(
        index_elements=[Movie.tmdb_id]
    )

    db.execute(stmt)

    return db.execute(
        select(Movie).where(
            Movie.tmdb_id == movie_data["id"]
        )
    ).scalar_one()


def save_review(
    db: Session,
    data: ReviewCreate,
    movie_data: dict,
) -> Review:

    try:
        user = get_or_create_user(
            db,
            data.telegram_id,
            data.username,
        )

        movie = get_or_create_movie(
            db,
            movie_data,
        )

        stmt = insert(Review).values(
            user_id=user.id,
            movie_id=movie.id,
            rating=data.rating,
            review_text=data.review_text,
        )

        stmt = stmt.on_conflict_do_update(
            constraint="uq_user_movie_review",
            set_={
                "rating": data.rating,
                "review_text": data.review_text,
                "updated_at": func.now(),
            },
        )

        stmt = stmt.returning(Review)

        review = db.execute(
            stmt,
            execution_options={"populate_existing": True},
        ).scalar_one()

        db.commit()
        db.refresh(review)

        return review

    except Exception:
        db.rollback()
        raise


def get_movie_reviews(
    db: Session,
    tmdb_id: int,
) -> list[dict]:

    stmt = (
        select(Review, User.username)
        .join(User, Review.user_id == User.id)
        .join(Movie, Review.movie_id == Movie.id)
        .where(Movie.tmdb_id == tmdb_id)
        .order_by(Review.created_at.desc(), Review.id.desc())
    )

    rows = db.execute(stmt).all()

    return [
        {
            "username": username,
            "rating": review.rating,
            "review_text": review.review_text,
            "created_at": review.created_at,
            "updated_at": review.updated_at,
        }
        for review, username in rows
    ]


def delete_review(
    db: Session,
    telegram_id: int,
    tmdb_id: int,
) -> bool:

    stmt = (
        select(Review)
        .join(User, Review.user_id == User.id)
        .join(Movie, Review.movie_id == Movie.id)
        .where(
            User.telegram_id == telegram_id,
            Movie.tmdb_id == tmdb_id,
        )
        .with_for_update(of=Review)
    )

    try:
        review = db.execute(stmt).scalar_one_or_none()

        if review is None:
            return False

        db.delete(review)
        db.commit()

        return True

    except Exception:
        db.rollback()
        raise
