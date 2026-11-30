from fastapi import APIRouter, Depends, HTTPException, Path
from sqlalchemy.orm import Session

from backend.app.core.database import get_db
from backend.app.schemas.statistics import UserStatisticsResponse
from backend.app.services.statistics import get_user_statistics
from backend.app.core.security import verify_api_key

router = APIRouter(
    tags=["Statistics"],
    dependencies=[Depends(verify_api_key)],
)


@router.get(
    "/users/{telegram_id}/statistics",
    response_model=UserStatisticsResponse,
)
def read_user_statistics(
    telegram_id: int = Path(gt=0),
    db: Session = Depends(get_db),
):
    statistics = get_user_statistics(
        db,
        telegram_id,
    )

    if statistics is None:
        raise HTTPException(
            status_code=404,
            detail="User not found",
        )

    return statistics