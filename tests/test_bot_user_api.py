"""Контракты пользовательского API; HTTP полностью подменён."""
import json
import unittest
import httpx
from bot.api_client import BackendError, MovieAPI


class UserAPITests(unittest.IsolatedAsyncioTestCase):
    async def call(self, method, args, response, verb, path, body=None, params=None):
        def handler(request):
            self.assertEqual(request.method, verb)
            self.assertEqual(request.url.path, path)
            self.assertEqual(request.headers["X-API-Key"], "test-key")
            if body is not None:
                self.assertEqual(json.loads(request.content), body)
            if params is not None:
                self.assertEqual(dict(request.url.params), params)
            return response
        async with httpx.AsyncClient(base_url="http://backend", trust_env=False,
                headers={"X-API-Key": "test-key"}, transport=httpx.MockTransport(handler)) as client:
            return await getattr(MovieAPI(client), method)(*args)

    async def test_registration(self):
        data = {"id": 1, "telegram_id": 123}
        result = await self.call("register_user", (123, None), httpx.Response(200, json=data),
            "POST", "/api/v1/users", {"telegram_id": 123, "username": None})
        self.assertEqual(result, data)

    async def test_save_and_change_status(self):
        for status in ("watched", "want_to_watch"):
            with self.subTest(status=status):
                data = {"tmdb_id": 42, "title": "Film", "status": status, "added_at": "2026-12-04T00:00:00Z"}
                result = await self.call("save_user_movie", (123, 42, status), httpx.Response(200, json=data),
                    "PUT", "/api/v1/users/123/movies/42", {"status": status})
                self.assertEqual(result, data)

    async def test_lists_and_filter(self):
        for status in (None, "watched", "want_to_watch"):
            with self.subTest(status=status):
                result = await self.call("get_user_movies", (123, status), httpx.Response(200, json=[]),
                    "GET", "/api/v1/users/123/movies", params={} if status is None else {"status": status})
                self.assertEqual(result, [])

    async def test_delete_no_content(self):
        for method, path in (("delete_user_movie", "/api/v1/users/123/movies/42"),
                              ("delete_review", "/api/v1/movies/123/reviews/42")):
            with self.subTest(method=method):
                self.assertIsNone(await self.call(method, (123, 42), httpx.Response(204), "DELETE", path))

    async def test_save_review(self):
        for text in (None, "Отзыв"):
            with self.subTest(text=text):
                data = {"rating": 8, "review_text": text}
                result = await self.call("save_review", (42, 123, "user", 8, text), httpx.Response(200, json=data),
                    "PUT", "/api/v1/movies/42/reviews",
                    {"telegram_id": 123, "username": "user", **data})
                self.assertEqual(result["rating"], 8)

    async def test_read_reviews(self):
        data = [{"username": None, "rating": 8, "review_text": None}]
        result = await self.call("get_movie_reviews", (42,), httpx.Response(200, json=data),
            "GET", "/api/v1/movies/42/reviews")
        self.assertEqual(result, data)

    async def test_statistics_and_new_user(self):
        data = {"watched_count": 2, "wishlist_count": 1, "ratings_count": 1,
                "reviews_count": 0, "total_watch_time": 120, "average_rating": 8.0}
        result = await self.call("get_user_statistics", (123,), httpx.Response(200, json=data),
            "GET", "/api/v1/users/123/statistics")
        self.assertEqual(result, data)
        result = await self.call("get_user_statistics", (123,), httpx.Response(404),
            "GET", "/api/v1/users/123/statistics")
        self.assertIsNone(result)

    async def test_invalid_payloads(self):
        cases = [("register_user", (123,), {"id": 1, "telegram_id": 999}, "POST", "/api/v1/users"),
                 ("get_user_movies", (123,), [None], "GET", "/api/v1/users/123/movies"),
                 ("save_review", (42,123,None,8), {"rating": 11}, "PUT", "/api/v1/movies/42/reviews"),
                 ("get_movie_reviews", (42,), [{"rating": 8}], "GET", "/api/v1/movies/42/reviews"),
                 ("get_user_statistics", (123,), {}, "GET", "/api/v1/users/123/statistics")]
        for method, args, payload, verb, path in cases:
            with self.subTest(method=method), self.assertRaises(BackendError):
                await self.call(method, args, httpx.Response(200,json=payload), verb, path)
        with self.assertRaises(BackendError):
            await self.call("get_movie_reviews", (42,), httpx.Response(200,text="bad json"),
                "GET", "/api/v1/movies/42/reviews")

    async def test_user_api_http_and_network_errors(self):
        for status in (403,404,422,503):
            with self.subTest(status=status), self.assertRaises(BackendError):
                await self.call("register_user", (123,), httpx.Response(status), "POST", "/api/v1/users")
        for error in (httpx.ConnectError, httpx.ReadTimeout):
            def handler(request):
                raise error("test failure",request=request)
            async with httpx.AsyncClient(base_url="http://backend",trust_env=False,
                    transport=httpx.MockTransport(handler)) as client:
                with self.subTest(error=error), self.assertRaises(BackendError):
                    await MovieAPI(client).register_user(123)
