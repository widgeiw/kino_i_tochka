"""Асинхронный доступ бота к FastAPI."""

from typing import Literal
import math

import httpx


MovieStatus = Literal["watched", "want_to_watch"]


class BackendError(Exception):
    """Ошибка API с сообщением для пользователя."""


class MovieAPI:
    def __init__(self, client: httpx.AsyncClient):
        self.client = client

    async def _get(self, path: str, params: dict | None = None) -> httpx.Response:
        try:
            response = await self.client.get(path, params=params)
            response.raise_for_status()
        except httpx.TimeoutException as exc:
            raise BackendError("Сервер отвечает слишком долго. Попробуй ещё раз.") from exc
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code == 404:
                text = "Фильм не найден. Попробуй выбрать другой."
            elif exc.response.status_code == 422:
                text = "Проверь название: оно должно содержать от 1 до 100 символов."
            else:
                text = "Каталог фильмов временно недоступен. Попробуй позже."
            raise BackendError(text) from exc
        except httpx.RequestError as exc:
            raise BackendError("Не удалось связаться с сервером. Попробуй позже.") from exc
        return response

    async def search_movies(self, query: str, page: int = 1) -> dict:
        response = await self._get("/api/v1/movies/search", {"query": query, "page": page})
        try:
            data = response.json()
            if not isinstance(data, dict) or not isinstance(data.get("results"), list):
                raise ValueError("Invalid search response")
            if (type(data.get("page")) is not int or not 1 <= data["page"] <= 500
                    or type(data.get("total_pages")) is not int or data["total_pages"] < 0
                    or (data["results"] and data["total_pages"] < data["page"])):
                raise ValueError("Invalid pagination")
            for movie in data["results"]:
                if (not isinstance(movie, dict)
                        or not isinstance(movie.get("title"), str)
                        or type(movie.get("id")) is not int or movie["id"] <= 0):
                    raise ValueError("Invalid movie")
            return data
        except (ValueError, TypeError) as exc:
            raise BackendError("Не удалось обработать ответ. Попробуй позже.") from exc

    async def movie_details(self, movie_id: int):
        from bot.movie_card import MovieDetail
        from pydantic import ValidationError

        response = await self._get(f"/api/v1/movies/{movie_id}")
        try:
            return MovieDetail.model_validate(response.json())
        except (ValueError, ValidationError) as exc:
            raise BackendError("Не удалось загрузить карточку фильма. Попробуй позже.") from exc

    async def _request(
        self,
        method: str,
        path: str,
        **kwargs,
    ) -> httpx.Response:
        try:
            response = await self.client.request(
                method,
                path,
                **kwargs,
            )
            response.raise_for_status()
            return response

        except httpx.TimeoutException as exc:
            raise BackendError(
                "Сервер отвечает слишком долго."
            ) from exc

        except httpx.HTTPStatusError as exc:
            if exc.response.status_code == 404:
                text = "Запрашиваемые данные не найдены."
            elif exc.response.status_code == 422:
                text = "Не удалось выполнить действие. Проверь введённые данные и попробуй снова."
            else:
                text = "Ошибка сервера. Попробуй позже."

            raise BackendError(text) from exc

        except httpx.RequestError as exc:
            raise BackendError(
                "Не удалось связаться с сервером."
            ) from exc

    @staticmethod
    def _read_json(response: httpx.Response, expected_type: type):
        """Проверяем JSON новых методов до передачи данных обработчикам."""
        try:
            data = response.json()
        except ValueError as exc:
            raise BackendError("Не удалось обработать ответ. Попробуй позже.") from exc
        if not isinstance(data, expected_type):
            raise BackendError("Не удалось обработать ответ. Попробуй позже.")
        return data

    @staticmethod
    def _validate_user_movie(data: dict) -> dict:
        if (type(data.get("tmdb_id")) is not int or data["tmdb_id"] <= 0
                or not isinstance(data.get("title"), str)
                or data.get("status") not in ("watched", "want_to_watch")
                or not isinstance(data.get("added_at"), str)):
            raise BackendError("Не удалось загрузить данные фильма. Попробуй позже.")
        return data

    async def register_user(
        self, telegram_id: int, username: str | None = None,
    ) -> dict:
        """Создать пользователя или обновить username существующего."""
        response = await self._request(
            "POST", "/api/v1/users",
            json={"telegram_id": telegram_id, "username": username},
        )
        data = self._read_json(response, dict)
        if (type(data.get("id")) is not int
                or type(data.get("telegram_id")) is not int
                or data["telegram_id"] != telegram_id):
            raise BackendError("Не удалось подтвердить регистрацию. Попробуй позже.")
        return data

    async def save_user_movie(
        self, telegram_id: int, tmdb_id: int, status: MovieStatus,
    ) -> dict:
        """Добавить фильм в список или сменить статус. Пользователь уже зарегистрирован."""
        if status not in ("watched", "want_to_watch"):
            raise BackendError("Не удалось выбрать список. Открой нужный список через главное меню.")
        response = await self._request(
            "PUT", f"/api/v1/users/{telegram_id}/movies/{tmdb_id}",
            json={"status": status},
        )
        return self._validate_user_movie(self._read_json(response, dict))

    async def get_user_movies(
        self, telegram_id: int, status: MovieStatus | None = None,
    ) -> list[dict]:
        """Получить все фильмы пользователя или только выбранный список."""
        if status is not None and status not in ("watched", "want_to_watch"):
            raise BackendError("Не удалось выбрать список. Открой нужный список через главное меню.")
        response = await self._request(
            "GET", f"/api/v1/users/{telegram_id}/movies",
            params={"status": status} if status is not None else None,
        )
        data = self._read_json(response, list)
        if any(not isinstance(movie, dict) for movie in data):
            raise BackendError("Не удалось загрузить список фильмов. Попробуй позже.")
        return [self._validate_user_movie(movie) for movie in data]

    async def delete_user_movie(self, telegram_id: int, tmdb_id: int) -> None:
        """Удалить фильм из списка; ответ 204 не содержит JSON."""
        await self._request(
            "DELETE", f"/api/v1/users/{telegram_id}/movies/{tmdb_id}",
        )

    async def save_review(
        self,
        movie_id: int,
        telegram_id: int,
        username: str | None,
        rating: int,
        review_text: str | None = None,
    ) -> dict:

        response = await self._request(
            "PUT",
            f"/api/v1/movies/{movie_id}/reviews",
            json={
                "telegram_id": telegram_id,
                "username": username,
                "rating": rating,
                "review_text": review_text,
            },
        )

        data = self._read_json(response, dict)
        self._validate_review(data)
        return data

    @staticmethod
    def _validate_review(data: dict):
        if (type(data.get("rating")) is not int or not 1 <= data["rating"] <= 10
                or not (data.get("review_text") is None or isinstance(data["review_text"], str))):
            raise BackendError("Не удалось обработать данные оценки и отзыва. Попробуй позже.")

    async def get_movie_reviews(
        self,
        movie_id: int,
    ) -> list[dict]:

        response = await self._request(
            "GET",
            f"/api/v1/movies/{movie_id}/reviews",
        )

        data = self._read_json(response, list)
        for review in data:
            if not isinstance(review, dict) or "username" not in review or "review_text" not in review:
                raise BackendError("Не удалось загрузить отзывы. Попробуй позже.")
            self._validate_review(review)
            if review["username"] is not None and not isinstance(review["username"], str):
                raise BackendError("Не удалось загрузить отзывы. Попробуй позже.")
        return data

    async def delete_review(
        self,
        movie_id: int,
        telegram_id: int,
    ) -> None:

        await self._request(
            "DELETE",
            f"/api/v1/movies/{movie_id}/reviews/{telegram_id}",
        )

    async def get_user_statistics(
        self,
        telegram_id: int,
    ) -> dict | None:

        try:
            response = await self._request(
                "GET",
                f"/api/v1/users/{telegram_id}/statistics",
            )
            data = self._read_json(response, dict)
            fields = ("watched_count", "wishlist_count", "ratings_count", "reviews_count", "total_watch_time")
            if any(type(data.get(key)) is not int or data[key] < 0 for key in fields):
                raise BackendError("Не удалось загрузить профиль. Попробуй позже.")
            if "average_rating" not in data:
                raise BackendError("Не удалось загрузить профиль. Попробуй позже.")
            average = data["average_rating"]
            if average is not None and (type(average) not in (int, float) or not math.isfinite(average) or not 0 <= average <= 10):
                raise BackendError("Не удалось загрузить профиль. Попробуй позже.")
            return data

        except BackendError as exc:
            cause = exc.__cause__

            if (
                isinstance(cause, httpx.HTTPStatusError)
                and cause.response.status_code == 404
            ):
                return None

            raise