"""Обработчики проверяются без Telegram, TMDB и БД."""
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from aiogram.types import Message
from bot import main as bot
from bot.api_client import BackendError
from bot.states import ReviewStates


class State:
    def __init__(self):
        self.data = {"token": "search", "query": "Film", "search": {"page": 1}}
        self.state = None
    async def clear(self):
        self.data = {}
        self.state = None
    async def get_data(self):
        return self.data.copy()
    async def set_data(self, data):
        self.data = data.copy()
    async def update_data(self, **data):
        self.data.update(data)
    async def set_state(self, state):
        self.state = state


def message(text="Отзыв"):
    msg = MagicMock(spec=Message)
    msg.answer = AsyncMock()
    msg.text = text
    msg.from_user = SimpleNamespace(id=123, username="user", first_name="Name")
    return msg


def callback(data):
    event = SimpleNamespace(data=data, message=message(), answer=AsyncMock(),
                            from_user=SimpleNamespace(id=123,username="user"))
    return event


class HandlerTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.state = State()
        self.api = SimpleNamespace(**{name: AsyncMock() for name in (
            "register_user", "get_user_movies", "save_user_movie", "delete_user_movie",
            "save_review", "get_movie_reviews", "delete_review", "get_user_statistics")})

    async def test_start_registration_and_menu(self):
        msg = message()
        await bot.start_handler(msg,self.state,self.api)
        self.api.register_user.assert_awaited_once_with(123,"user")
        self.assertEqual(self.state.data,{})
        self.assertEqual(msg.answer.call_args.kwargs["reply_markup"],bot.main_keyboard)

    async def test_start_error_still_shows_menu(self):
        self.api.register_user.side_effect=BackendError("Offline")
        msg=message()
        await bot.start_handler(msg,self.state,self.api)
        self.assertEqual(msg.answer.await_count,2)
        self.assertEqual(msg.answer.call_args.kwargs["reply_markup"],bot.main_keyboard)

    async def test_open_empty_list_registers_user(self):
        self.api.get_user_movies.return_value=[]
        await bot.wishlist_handler(message(),self.state,self.api)
        self.api.register_user.assert_awaited_once_with(123,"user")
        self.api.get_user_movies.assert_awaited_once_with(123,"want_to_watch")
        self.assertEqual(self.state.data["list_movies"],[])

    async def test_card_adds_to_list(self):
        await bot.save_movie_handler(callback("save:search:watched:42"),self.state,self.api)
        self.api.save_user_movie.assert_awaited_once_with(123,42,"watched")

    async def test_stale_card_does_not_save(self):
        await bot.save_movie_handler(callback("save:old:watched:42"),self.state,self.api)
        self.api.save_user_movie.assert_not_awaited()

    async def test_move_and_delete_refresh_list(self):
        for action in ("listmove:list:watched:42","listdelete:list:42"):
            self.state.data={"list_token":"list","list_movies":[{"tmdb_id":42,"title":"Film"}],
                             "list_status":"want_to_watch","list_page":1}
            await bot.user_list_action_handler(callback(action),self.state,self.api)
            self.assertEqual(self.state.data["list_movies"],[])
            self.assertNotEqual(self.state.data["list_token"],"list")
        self.api.save_user_movie.assert_awaited_once_with(123,42,"watched")
        self.api.delete_user_movie.assert_awaited_once_with(123,42)

    async def begin_review(self):
        await bot.start_review_handler(callback("review:start:search:42"),self.state)
        token=self.state.data["review_token"]
        await bot.rating_handler(callback(f"rating:{token}:8"),self.state)
        return token

    async def test_review_saved_preserves_search(self):
        await self.begin_review()
        self.api.save_review.return_value={"rating":8}
        await bot.review_text_handler(message("  Хороший фильм  "),self.state,self.api)
        self.api.save_review.assert_awaited_once_with(42,123,"user",8,"Хороший фильм")
        self.assertEqual(self.state.data["token"],"search")
        self.assertNotIn("review_token",self.state.data)
        self.assertIsNone(self.state.state)

    async def test_skip_and_cancel(self):
        token=await self.begin_review()
        self.api.save_review.return_value={"rating":8}
        await bot.skip_review_handler(callback(f"review:skip:{token}"),self.state,self.api)
        self.api.save_review.assert_awaited_once_with(42,123,"user",8,None)
        token=await self.begin_review()
        await bot.cancel_review_handler(callback(f"review:cancel:{token}"),self.state)
        self.assertEqual(self.state.data["query"],"Film")
        self.assertNotIn("review_token",self.state.data)

    async def test_old_rating_does_not_change_dialog(self):
        await self.begin_review()
        await bot.rating_handler(callback("rating:old:3"),self.state)
        self.assertEqual(self.state.data["rating"],8)

    async def test_review_error_keeps_draft(self):
        await self.begin_review()
        self.api.save_review.side_effect=BackendError("Offline")
        await bot.review_text_handler(message(),self.state,self.api)
        self.assertEqual(self.state.state,ReviewStates.waiting_for_review)
        self.assertEqual(self.state.data["rating"],8)

    async def test_long_review_not_sent(self):
        await self.begin_review()
        await bot.review_text_handler(message("x"*2001),self.state,self.api)
        self.api.save_review.assert_not_awaited()

    async def test_read_and_delete_reviews(self):
        self.api.get_movie_reviews.return_value=[]
        await bot.movie_reviews_handler(callback("review:list:search:42"),self.state,self.api)
        await bot.delete_review_handler(callback("review:delete:search:42"),self.state,self.api)
        self.api.get_movie_reviews.assert_awaited_once_with(42)
        self.api.delete_review.assert_awaited_once_with(42,123)

    async def test_profile_new_user(self):
        self.api.get_user_statistics.return_value=None
        msg=message()
        await bot.profile_handler(msg,self.state,self.api)
        self.api.get_user_statistics.assert_awaited_once_with(123)
        self.assertIn("Просмотрено: 0",msg.answer.call_args.args[0])

    async def test_invalid_input_hints(self):
        for handler in (bot.invalid_rating_handler,bot.invalid_review_handler):
            msg=message()
            await handler(msg)
            msg.answer.assert_awaited_once()
