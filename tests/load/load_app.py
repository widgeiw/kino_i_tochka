
import os

from sqlalchemy.engine import make_url


database_url = os.getenv("DATABASE_URL")

if not database_url:
    raise RuntimeError("DATABASE_URL is not configured")

if make_url(database_url).database != "kino_test_db":
    raise RuntimeError(
        "Load testing requires kino_test_db"
    )

os.environ["BOT_API_KEY"] = "load-test-api-key"

from backend.app.main import app
import backend.app.routers.reviews as review_routes


async def fake_tmdb_get(path, params=None):
    movie_id = int(path.split("/")[-1])

    return {
        "id": movie_id,
        "title": f"Load test movie {movie_id}",
        "overview": "Load testing description",
        "release_date": "2020-01-01",
        "vote_average": 8.5,
        "poster_path": None,
        "runtime": 120,
    }


review_routes.tmdb_get = fake_tmdb_get
