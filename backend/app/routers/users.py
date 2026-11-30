from collections.abc import Iterator
from typing import Annotated, Protocol

from fastapi import APIRouter, Depends

from ..schemas.user import UserCreate, UserResponse
from ..core.security import verify_api_key

router = APIRouter(
    tags=["Users"],
    dependencies=[Depends(verify_api_key)],
)


class UserRepository(Protocol):
    def upsert_user(self, user: UserCreate) -> UserResponse: ...


def get_user_repository() -> Iterator[UserRepository]:
    from ..core.database import SessionLocal
    from ..repositories.users import SQLAlchemyUserRepository

    with SessionLocal() as session:
        yield SQLAlchemyUserRepository(session)


@router.post("/users", response_model=UserResponse)
def register_user(
    user: UserCreate,
    repository: Annotated[UserRepository, Depends(get_user_repository)],
):
    return repository.upsert_user(user)
