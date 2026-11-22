from typing import Annotated, Protocol

from fastapi import APIRouter, Depends, HTTPException

from ..schemas.user import UserCreate, UserResponse

router = APIRouter(tags=["Users"])


class UserRepository(Protocol):
    def upsert_user(self, user: UserCreate) -> UserResponse: ...


def get_user_repository() -> UserRepository:
    raise HTTPException(status_code=503, detail="База данных пока не подключена")


@router.post("/users", response_model=UserResponse)
def register_user(
    user: UserCreate,
    repository: Annotated[UserRepository, Depends(get_user_repository)],
):
    return repository.upsert_user(user)
