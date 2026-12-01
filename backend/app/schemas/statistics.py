from pydantic import BaseModel


class UserStatisticsResponse(BaseModel):
    telegram_id: int
    username: str | None

    watched_count: int
    wishlist_count: int

    ratings_count: int
    reviews_count: int

    average_rating: float | None

    total_watch_time: int