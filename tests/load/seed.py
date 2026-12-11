"""Generate synthetic PostgreSQL data only in the dedicated kino_test_db."""
import argparse
import os

from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scale", type=int, choices=(1, 10), default=1)
    parser.add_argument("--reset", action="store_true", help="Clear the dedicated test database")
    args = parser.parse_args()
    url = make_url(os.environ["DATABASE_URL"])
    if url.get_backend_name() != "postgresql" or url.database != "kino_test_db":
        parser.error("DATABASE_URL must point to PostgreSQL database kino_test_db")
    engine = create_engine(url)
    try:
        with engine.begin() as conn:
            if conn.scalar(text("SELECT current_database()")) != "kino_test_db":
                raise RuntimeError("Not the test database")
            if args.reset:
                conn.execute(text("TRUNCATE reviews, user_movies, movies, users RESTART IDENTITY CASCADE"))
            elif any(conn.scalar(text(f"SELECT EXISTS (SELECT 1 FROM {table})"))
                     for table in ("users", "movies", "user_movies", "reviews")):
                parser.error("Database is not empty; use --reset only for disposable test data")
            n_users = 1000 * args.scale
            n_movies = 5000 * args.scale
            conn.execute(text("""
                INSERT INTO users (telegram_id, username)
                SELECT 700000000000 + i, 'test_user_' || i
                FROM generate_series(1, :n) AS i
            """), {"n": n_users})
            conn.execute(text("""
                INSERT INTO movies (tmdb_id, title, overview, vote_average, runtime)
                SELECT 800000000 + i, 'Test Movie ' || i, 'Synthetic movie description', 8.0, 90 + i % 60
                FROM generate_series(1, :n) AS i
            """), {"n": n_movies})
            # Select 20 distinct movies for each user (10 have ratings).
            conn.execute(text("""
                INSERT INTO user_movies (user_id, movie_id, status)
                SELECT u.id, m.id, CASE WHEN j % 3 = 0 THEN 'watched' ELSE 'want_to_watch' END
                FROM users u CROSS JOIN generate_series(1, 20) AS g(j)
                CROSS JOIN LATERAL (
                    SELECT id FROM movies
                    WHERE tmdb_id = 800000001 + ((u.telegram_id - 700000000001) * 7 + g.j - 1) % :n
                ) m
            """), {"n": n_movies})
            conn.execute(text("""
                INSERT INTO reviews (user_id, movie_id, rating, review_text)
                SELECT user_id, movie_id, 1 + (movie_id % 10),
                       CASE WHEN movie_id % 2 = 0 THEN 'Synthetic review' ELSE NULL END
                FROM (
                    SELECT user_id, movie_id, row_number() OVER (PARTITION BY user_id ORDER BY movie_id) AS rn
                    FROM user_movies
                ) AS ranked WHERE rn <= 10
            """))
            for table in ("users", "movies", "user_movies", "reviews"):
                conn.execute(text(f"ANALYZE {table}"))
                count = conn.scalar(text(f"SELECT count(*) FROM {table}"))
                size = conn.scalar(text(f"SELECT pg_total_relation_size('{table}')"))
                print(f"{table}: {count} rows, {size / 1024:.1f} KiB")
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
