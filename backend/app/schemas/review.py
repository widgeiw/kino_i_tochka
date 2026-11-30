
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ReviewCreate(BaseModel):
    telegram_id: int = Field(gt=0)
    username: str | None = Field(default=None, max_length=255)
    rating: int = Field(ge=1, le=10, strict=True)
    review_text: str | None = Field(default=None, max_length=2000)

    @field_validator("review_text")
    @classmethod
    def normalize_review_text(cls, value: str | None) -> str | None:
        if value is None:
            return None

        return value.strip() or None


class ReviewResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    movie_id: int
    rating: int
    review_text: str | None
    created_at: datetime
    updated_at: datetime


class MovieReviewResponse(BaseModel):
    username: str | None
    rating: int
    review_text: str | None
    created_at: datetime
    updated_at: datetime
