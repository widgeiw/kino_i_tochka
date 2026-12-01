from fastapi import APIRouter, Depends, HTTPException, Path, Response
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from backend.app.core.database import get_db
from backend.app.schemas.review import (
    ReviewCreate,
    ReviewResponse,
    MovieReviewResponse,
)
from backend.app.services.reviews import (
    save_review,
    get_movie_reviews,
    delete_review,
)
from backend.app.services.tmdb import tmdb_get
from backend.app.core.security import verify_api_key

router = APIRouter(
    tags=["Reviews"],
    dependencies=[Depends(verify_api_key)],
)


@router.put(
    "/movies/{movie_id}/reviews",
    response_model=ReviewResponse,
)
async def create_or_update_review(
    data: ReviewCreate,
    movie_id: int = Path(gt=0),
    db: Session = Depends(get_db),
):
    movie_data = await tmdb_get(
        f"/movie/{movie_id}",
        params={"language": "ru-RU"},
    )

    review = await run_in_threadpool(
        save_review,
        db,
        data,
        movie_data,
    )

    return review


@router.get(
    "/movies/{movie_id}/reviews",
    response_model=list[MovieReviewResponse],
)
def read_movie_reviews(
    movie_id: int = Path(gt=0),
    db: Session = Depends(get_db),
):
    return get_movie_reviews(db, movie_id)


@router.delete(
    "/movies/{movie_id}/reviews/{telegram_id}",
    status_code=204,
)
def remove_review(
    movie_id: int = Path(gt=0),
    telegram_id: int = Path(gt=0),
    db: Session = Depends(get_db),
):
    deleted = delete_review(
        db,
        telegram_id,
        movie_id,
    )

    if not deleted:
        raise HTTPException(
            status_code=404,
            detail="Review not found",
        )

    return Response(status_code=204)