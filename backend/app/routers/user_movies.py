from typing import Annotated, Protocol

from fastapi import APIRouter, Depends, HTTPException, Path

from ..schemas.user_movie import UserMovieUpdate, UserMovieResponse

router = APIRouter(tags=["User Movies"])


class UserMovieRepository(Protocol):
    def save_movie(
        self,
        telegram_id: int,
        tmdb_id: int,
        data: UserMovieUpdate,
    ) -> UserMovieResponse: ...


def get_user_movie_repository() -> UserMovieRepository:
    raise HTTPException(status_code=503, detail="База данных пока не подключена")


@router.put("/users/{telegram_id}/movies/{tmdb_id}", response_model=UserMovieResponse)
def save_user_movie(
    telegram_id: Annotated[int, Path(gt=0)],
    tmdb_id: Annotated[int, Path(gt=0)],
    data: UserMovieUpdate,
    repository: Annotated[UserMovieRepository, Depends(get_user_movie_repository)],
):
    return repository.save_movie(telegram_id, tmdb_id, data)
