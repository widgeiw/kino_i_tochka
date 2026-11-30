from datetime import date

from fastapi import HTTPException
from sqlalchemy import select, delete
from sqlalchemy.dialects.postgresql import insert
from starlette.concurrency import run_in_threadpool

from ..core.database import SessionLocal
from ..models.user import User
from ..models.movie import Movie
from ..models.user_movie import UserMovie
from ..schemas.user_movie import UserMovieUpdate, UserMovieResponse, MovieStatus
from ..services.tmdb import tmdb_get


class SQLAlchemyUserMovieRepository:

    async def save_movie(
        self,
        telegram_id: int,
        tmdb_id: int,
        data: UserMovieUpdate,
    ) -> UserMovieResponse:

        result = await run_in_threadpool(self._save, telegram_id, tmdb_id, data)

        if result is not None:
            return result

        movie_data = await tmdb_get(
            f"/movie/{tmdb_id}",
            params={"language": "ru-RU"},
        )

        result = await run_in_threadpool(
            self._save,
            telegram_id,
            tmdb_id,
            data,
            movie_data,
        )

        if result is None:
            raise HTTPException(
                status_code=500,
                detail="Не удалось сохранить фильм",
            )

        return result

    def _save(
        self,
        telegram_id: int,
        tmdb_id: int,
        data: UserMovieUpdate,
        movie_data: dict | None = None,
    ) -> UserMovieResponse | None:

        with SessionLocal.begin() as session:

            user = session.scalar(select(User).where(User.telegram_id == telegram_id))

            if user is None:
                raise HTTPException(
                    status_code=404,
                    detail="Пользователь не найден",
                )

            movie = session.scalar(select(Movie).where(Movie.tmdb_id == tmdb_id))

            if movie is None:
                if movie_data is None:
                    return None

                release_date = movie_data.get("release_date")

                stmt = insert(Movie).values(
                    tmdb_id=tmdb_id,
                    title=(
                        movie_data.get("title")
                        or movie_data.get("original_title")
                        or "Без названия"
                    ),
                    overview=movie_data.get("overview"),
                    release_date=(
                        date.fromisoformat(release_date) if release_date else None
                    ),
                    vote_average=movie_data.get("vote_average"),
                    poster_path=movie_data.get("poster_path"),
                    runtime=movie_data.get("runtime") or None,
                )

                stmt = stmt.on_conflict_do_nothing(index_elements=["tmdb_id"])

                session.execute(stmt)

                movie = session.scalars(
                    select(Movie).where(Movie.tmdb_id == tmdb_id)
                ).one()

            stmt = insert(UserMovie).values(
                user_id=user.id,
                movie_id=movie.id,
                status=data.status,
            )

            stmt = stmt.on_conflict_do_update(
                index_elements=["user_id", "movie_id"],
                set_={"status": data.status},
            ).returning(UserMovie.added_at)

            added_at = session.execute(stmt).scalar_one()

            return UserMovieResponse(
                tmdb_id=movie.tmdb_id,
                title=movie.title,
                status=data.status,
                added_at=added_at,
            )

    async def get_movies(
        self,
        telegram_id: int,
        status: MovieStatus | None = None,
    ) -> list[UserMovieResponse]:

        return await run_in_threadpool(self._get_movies, telegram_id, status)

    def _get_movies(
        self,
        telegram_id: int,
        status: MovieStatus | None,
    ) -> list[UserMovieResponse]:

        with SessionLocal() as session:

            user = session.scalar(select(User).where(User.telegram_id == telegram_id))

            if user is None:
                raise HTTPException(
                    status_code=404,
                    detail="Пользователь не найден",
                )

            stmt = (
                select(
                    Movie.tmdb_id,
                    Movie.title,
                    UserMovie.status,
                    UserMovie.added_at,
                )
                .join(UserMovie, UserMovie.movie_id == Movie.id)
                .where(UserMovie.user_id == user.id)
                .order_by(UserMovie.added_at.desc())
            )

            if status is not None:
                stmt = stmt.where(UserMovie.status == status)

            rows = session.execute(stmt).mappings().all()

            return [UserMovieResponse.model_validate(dict(row)) for row in rows]

    async def delete_movie(
        self,
        telegram_id: int,
        tmdb_id: int,
    ) -> None:

        await run_in_threadpool(self._delete_movie, telegram_id, tmdb_id)

    def _delete_movie(
        self,
        telegram_id: int,
        tmdb_id: int,
    ) -> None:

        with SessionLocal.begin() as session:

            user = session.scalar(select(User).where(User.telegram_id == telegram_id))

            if user is None:
                raise HTTPException(
                    status_code=404,
                    detail="Пользователь не найден",
                )

            movie_id = (
                select(Movie.id).where(Movie.tmdb_id == tmdb_id).scalar_subquery()
            )

            stmt = delete(UserMovie).where(
                UserMovie.user_id == user.id,
                UserMovie.movie_id == movie_id,
            )

            session.execute(stmt)
