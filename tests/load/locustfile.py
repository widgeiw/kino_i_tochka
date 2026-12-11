
import os
import random
from uuid import uuid4

from locust import HttpUser, task, between


class MovieUser(HttpUser):

    wait_time = between(1, 3)

    def on_start(self):
        self.client.headers.update({
            "X-API-Key": "load-test-api-key"
        })
        
        self.telegram_id = (
            1_000_000_000
            + uuid4().int % 8_000_000_000
        )

        self.username = f"load_user_{self.telegram_id}"

        self.movie_ids = [
            550,
            157336,
            27205,
            155,
            680,
        ]

        seed_scale = int(os.getenv("LOAD_SEED_SCALE", "0"))
        if seed_scale in (1, 10):
            user_index = random.randint(0, 1000 * seed_scale - 1)
            self.telegram_id = 700000000001 + user_index
            self.username = f"test_user_{user_index + 1}"
            self.movie_ids = [
                800000001 + (user_index * 7 + offset) % (5000 * seed_scale)
                for offset in range(5)
            ]
        self.save_rating()

    @task(2)
    def save_rating(self):
        movie_id = random.choice(self.movie_ids)

        self.client.put(
            f"/api/v1/movies/{movie_id}/reviews",
            json={
                "telegram_id": self.telegram_id,
                "username": self.username,
                "rating": random.randint(1, 10),
                "review_text": random.choice([
                    "Great movie!",
                    "Interesting movie",
                    None,
                ]),
            },
            name="PUT /movies/{id}/reviews",
        )

    @task(3)
    def get_movie_reviews(self):
        movie_id = random.choice(self.movie_ids)

        self.client.get(
            f"/api/v1/movies/{movie_id}/reviews",
            name="GET /movies/{id}/reviews",
        )

    @task(5)
    def get_statistics(self):
        self.client.get(
            f"/api/v1/users/{self.telegram_id}/statistics",
            name="GET /users/{id}/statistics",
        )
