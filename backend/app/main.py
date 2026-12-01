from fastapi import FastAPI

from .routers.movies import router as movies_router
from .routers.users import router as users_router
from .routers.user_movies import router as user_movies_router

from backend.app.routers.reviews import router as reviews_router

from backend.app.routers.statistics import router as statistics_router

app = FastAPI(title="Кино и точка API", version="0.1.0")

app.include_router(reviews_router, prefix="/api/v1")

app.include_router(
    statistics_router,
    prefix="/api/v1",
)

@app.get("/health", tags=["System"])
async def health_check():
    return {"status": "ok"}


app.include_router(movies_router, prefix="/api/v1")
app.include_router(users_router, prefix="/api/v1")
app.include_router(user_movies_router, prefix="/api/v1")
