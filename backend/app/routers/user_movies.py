from typing import Annotated, Protocol

from fastapi import APIRouter, Depends, Path, Response

from ..core.security import verify_api_key

from ..schemas.user_movie import (
    MovieStatus,
    UserMovieUpdate,
    UserMovieResponse,
)

router = APIRouter(
    tags=["User Movies"],
    dependencies=[Depends(verify_api_key)],
)


class UserMovieRepository(Protocol):

    async def save_movie(
        self,
        telegram_id: int,
        tmdb_id: int,
        data: UserMovieUpdate,
    ) -> UserMovieResponse: ...

    async def get_movies(
        self,
        telegram_id: int,
        status: MovieStatus | None = None,
    ) -> list[UserMovieResponse]: ...

    async def delete_movie(
        self,
        telegram_id: int,
        tmdb_id: int,
    ) -> None: ...


def get_user_movie_repository() -> UserMovieRepository:
    from ..repositories.user_movies import (
        SQLAlchemyUserMovieRepository,
    )

    return SQLAlchemyUserMovieRepository()


@router.put(
    "/users/{telegram_id}/movies/{tmdb_id}",
    response_model=UserMovieResponse,
)
async def save_user_movie(
    telegram_id: Annotated[int, Path(gt=0)],
    tmdb_id: Annotated[int, Path(gt=0)],
    data: UserMovieUpdate,
    repository: Annotated[UserMovieRepository, Depends(get_user_movie_repository)],
):
    return await repository.save_movie(telegram_id, tmdb_id, data)


@router.get(
    "/users/{telegram_id}/movies",
    response_model=list[UserMovieResponse],
)
async def get_user_movies(
    telegram_id: Annotated[int, Path(gt=0)],
    repository: Annotated[UserMovieRepository, Depends(get_user_movie_repository)],
    status: MovieStatus | None = None,
):
    return await repository.get_movies(telegram_id, status)


@router.delete(
    "/users/{telegram_id}/movies/{tmdb_id}",
    status_code=204,
)
async def delete_user_movie(
    telegram_id: Annotated[int, Path(gt=0)],
    tmdb_id: Annotated[int, Path(gt=0)],
    repository: Annotated[UserMovieRepository, Depends(get_user_movie_repository)],
):
    await repository.delete_movie(telegram_id, tmdb_id)

    return Response(status_code=204)
