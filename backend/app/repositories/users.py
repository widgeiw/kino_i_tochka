from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from ..models.user import User
from ..schemas.user import UserCreate, UserResponse


class SQLAlchemyUserRepository:
    def __init__(self, session: Session):
        self.session = session

    def upsert_user(self, user: UserCreate) -> UserResponse:
        stmt = insert(User).values(
            telegram_id=user.telegram_id,
            username=user.username,
        )

        stmt = stmt.on_conflict_do_update(
            index_elements=["telegram_id"],
            set_={"username": user.username},
        ).returning(
            User.id,
            User.telegram_id,
            User.username,
            User.created_at,
        )

        try:
            result = self.session.execute(stmt).mappings().one()
            response = UserResponse.model_validate(dict(result))
            self.session.commit()
            return response

        except Exception:
            self.session.rollback()
            raise
