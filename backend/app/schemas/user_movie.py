from datetime import datetime
from typing import Literal

from pydantic import BaseModel

MovieStatus = Literal["watched", "want_to_watch"]


class UserMovieUpdate(BaseModel):
    status: MovieStatus


class UserMovieResponse(BaseModel):
    tmdb_id: int
    title: str
    status: MovieStatus
    added_at: datetime
