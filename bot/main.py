import asyncio
import os
from uuid import uuid4

import httpx

from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart, Command
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, CallbackQuery
from aiogram.exceptions import TelegramBadRequest
from dotenv import load_dotenv

from bot.api_client import BackendError, MovieAPI
from bot.keyboards import (
    main_keyboard,
    movie_selection_keyboard,
    navigation_keyboard,
    movie_actions_keyboard,
    rating_keyboard,
    review_text_keyboard,
    user_list_keyboard,
)
from bot.movie_card import format_movie_card
from bot.states import SearchStates, ReviewStates

from aiogram.client.session.aiohttp import AiohttpSession

load_dotenv()

TOKEN = os.getenv("BOT_TOKEN")

dp = Dispatcher()


@dp.message(CommandStart())
async def start_handler(message: Message, state: FSMContext, movie_api: MovieAPI):
    await state.clear()

    if message.from_user is not None:
        try:
            await movie_api.register_user(
                message.from_user.id, message.from_user.username,
            )
        except BackendError:
            await message.answer(
                "Не удалось завершить регистрацию. Попробуй /start позже."
            )

    await message.answer(
        "Привет! 🎬 Добро пожаловать в «Кино и точка»!\n\n"
        "Выбери, что хочешь сделать:",
        reply_markup=main_keyboard,
    )


@dp.message(Command("cancel"))
async def cancel_handler(message: Message, state: FSMContext):
    await state.clear()

    await message.answer("Действие отменено.", reply_markup=main_keyboard)


@dp.message(F.text == "🔎 Поиск фильма")
async def search_handler(message: Message, state: FSMContext):
    await state.clear()
    await state.set_state(SearchStates.waiting_for_title)

    await message.answer(
        "🔎 Введи название фильма, который хочешь найти.\n\n"
        "Для отмены отправь /cancel."
    )


LIST_PAGE_SIZE = 8
LIST_NAMES = {"watched": "✅ Просмотрено", "want_to_watch": "❤️ Хочу посмотреть"}


async def send_user_list(message: Message, movies: list[dict], status: str,
                         token: str, page: int = 1):
    pages = max(1, (len(movies) + LIST_PAGE_SIZE - 1) // LIST_PAGE_SIZE)
    page = max(1, min(page, pages))
    visible = movies[(page - 1) * LIST_PAGE_SIZE:page * LIST_PAGE_SIZE]
    lines = [f"{LIST_NAMES[status]} — страница {page} из {pages}"]
    lines.extend(f"{i}. {movie['title'][:100]}" for i, movie in enumerate(visible, 1))
    if not movies:
        lines.append("Список пока пуст. Найди фильм через поиск и добавь его в карточке.")
    await message.answer("\n".join(lines), reply_markup=user_list_keyboard(
        visible, token, page, pages, status,
    ))
    return page


async def open_user_list(message: Message, state: FSMContext, movie_api: MovieAPI, status: str):
    if message.from_user is None:
        return
    await state.clear()
    token = uuid4().hex[:12]
    await state.set_data({"list_token": token})
    try:
        await movie_api.register_user(message.from_user.id, message.from_user.username)
        movies = await movie_api.get_user_movies(message.from_user.id, status)
    except BackendError as exc:
        await message.answer(str(exc))
        return
    if (await state.get_data()).get("list_token") != token:
        return
    await state.update_data(list_movies=movies, list_status=status, list_page=1)
    await send_user_list(message, movies, status, token)


@dp.message(F.text == "✅ Просмотрено")
async def watched_handler(message: Message, state: FSMContext, movie_api: MovieAPI):
    await open_user_list(message, state, movie_api, "watched")


@dp.message(F.text == "❤️ Хочу посмотреть")
async def wishlist_handler(message: Message, state: FSMContext, movie_api: MovieAPI):
    await open_user_list(message, state, movie_api, "want_to_watch")


@dp.callback_query(F.data.startswith("save:"))
async def save_movie_handler(callback: CallbackQuery, state: FSMContext, movie_api: MovieAPI):
    await callback.answer()
    if not isinstance(callback.message, Message):
        return
    parts = (callback.data or "").split(":")
    saved = await state.get_data()
    if len(parts) != 4 or not saved.get("token") or parts[1] != saved["token"]:
        await callback.message.answer("Карточка устарела. Найди фильм заново.")
        return
    status, raw_id = parts[2:]
    if status not in LIST_NAMES or not raw_id.isascii() or not raw_id.isdigit() or len(raw_id) > 12 or int(raw_id) <= 0:
        return
    try:
        await movie_api.register_user(callback.from_user.id, callback.from_user.username)
        await movie_api.save_user_movie(callback.from_user.id, int(raw_id), status)
    except BackendError as exc:
        await callback.message.answer(str(exc))
        return
    await callback.message.answer(f"Фильм сохранён в «{LIST_NAMES[status]}». Статус обновлён.")


@dp.callback_query(F.data.startswith("listpage:") | F.data.startswith("listmove:") | F.data.startswith("listdelete:"))
async def user_list_action_handler(callback: CallbackQuery, state: FSMContext, movie_api: MovieAPI):
    await callback.answer()
    if not isinstance(callback.message, Message):
        return
    parts = (callback.data or "").split(":")
    saved = await state.get_data()
    if len(parts) < 3 or not saved.get("list_token") or parts[1] != saved["list_token"]:
        await callback.message.answer("Этот список устарел. Открой его заново через меню.")
        return
    action = parts[0]
    number = parts[-1]
    if not number.isascii() or not number.isdigit() or len(number) > 12 or int(number) <= 0:
        return
    number = int(number)
    movies = saved["list_movies"]
    page = saved["list_page"]
    if action == "listpage" and len(parts) == 3:
        pages = max(1, (len(movies) + LIST_PAGE_SIZE - 1) // LIST_PAGE_SIZE)
        if number > pages:
            return
        page = number
    else:
        if number not in {movie["tmdb_id"] for movie in movies}:
            await callback.message.answer("Фильм уже удалён или перемещён. Открой список заново.")
            return
        try:
            if action == "listmove" and len(parts) == 4 and parts[2] in LIST_NAMES:
                await movie_api.save_user_movie(callback.from_user.id, number, parts[2])
            elif action == "listdelete" and len(parts) == 3:
                await movie_api.delete_user_movie(callback.from_user.id, number)
            else:
                return
        except BackendError as exc:
            await callback.message.answer(str(exc))
            return
        if (await state.get_data()).get("list_token") != saved["list_token"]:
            return
        movies = [movie for movie in movies if movie["tmdb_id"] != number]
        text = "Фильм перемещён." if action == "listmove" else "Фильм удалён из списка. Оценка и отзыв сохранены."
        await callback.message.answer(text)
    # Новый токен делает предыдущие кнопки списка неактуальными.
    token = uuid4().hex[:12]
    page = max(1, min(page, max(1, (len(movies) + LIST_PAGE_SIZE - 1) // LIST_PAGE_SIZE)))
    await state.update_data(list_movies=movies, list_page=page, list_token=token)
    await send_user_list(callback.message, movies, saved["list_status"], token, page)


@dp.message(F.text == "👤 Мой профиль")
async def profile_handler(
    message: Message,
    state: FSMContext,
    movie_api: MovieAPI,
):
    await state.clear()

    if message.from_user is None:
        return

    try:
        stats = await movie_api.get_user_statistics(
            message.from_user.id
        )

    except BackendError as exc:
        await message.answer(str(exc))
        return

    if stats is None:
        stats = {
            "watched_count": 0,
            "wishlist_count": 0,
            "ratings_count": 0,
            "reviews_count": 0,
            "average_rating": None,
            "total_watch_time": 0,
        }

    average = stats["average_rating"]

    average_text = (
        f"{average:.2f}/10"
        if average is not None
        else "Пока нет оценок"
    )

    hours, minutes = divmod(
        stats["total_watch_time"],
        60,
    )

    username = (
        f"@{message.from_user.username}"
        if message.from_user.username
        else message.from_user.first_name
    )

    await message.answer(
        f"👤 Мой профиль\n\n"
        f"Пользователь: {username}\n\n"
        f"🎬 Просмотрено: {stats['watched_count']}\n"
        f"❤️ Хочу посмотреть: {stats['wishlist_count']}\n"
        f"⭐ Оценок: {stats['ratings_count']}\n"
        f"📝 Отзывов: {stats['reviews_count']}\n"
        f"📊 Средняя оценка: {average_text}\n"
        f"⏳ Время просмотра: {hours} ч. {minutes} мин.",
        reply_markup=main_keyboard,
    )


@dp.message(SearchStates.waiting_for_title, F.text)
async def movie_title_handler(message: Message, state: FSMContext, movie_api: MovieAPI):
    if message.text is None:
        await message.answer("Пожалуйста, отправь название фильма текстом.")
        return

    title = message.text.strip()

    if not title:
        await message.answer("Введи непустое название фильма.")
        return

    if len(title) > 100:
        await message.answer("Название должно содержать не больше 100 символов.")
        return

    try:
        data = await movie_api.search_movies(title)
    except BackendError as exc:
        await message.answer(str(exc))
        return

    if not data["results"]:
        await message.answer(
            "Ничего не найдено. Введи другое название или отправь /cancel."
        )
        return

    token = uuid4().hex[:12]
    await send_search_results(message, data, token)
    await state.set_state(None)
    await state.set_data({"query": title, "search": data, "token": token})


async def send_search_results(message: Message, data: dict, token: str):
    lines = [
        f"🎬 Найденные фильмы — страница {data['page']} из {min(data['total_pages'], 500)}:"
    ]
    for index, movie in enumerate(data["results"][:20], start=1):
        date = movie.get("release_date")
        year = date[:4] if isinstance(date, str) and date else "год неизвестен"
        lines.append(f"{index}. {movie['title'][:60]} ({year})")
    await message.answer(
        "\n".join(lines),
        reply_markup=movie_selection_keyboard(
            data["results"],
            data["page"],
            data["total_pages"],
            token,
        ),
    )


@dp.callback_query(F.data.in_({"search:new", "nav:menu"}))
async def navigation_handler(callback: CallbackQuery, state: FSMContext):
    await callback.answer()
    if not isinstance(callback.message, Message):
        return
    if callback.data == "search:new":
        await search_handler(callback.message, state)
    else:
        await state.clear()
        await callback.message.answer(
            "Выбери, что хочешь сделать:", reply_markup=main_keyboard
        )


@dp.callback_query(F.data.startswith("page:") | F.data.startswith("results:"))
async def search_page_handler(
    callback: CallbackQuery, state: FSMContext, movie_api: MovieAPI
):
    await callback.answer()
    if not isinstance(callback.message, Message):
        return
    data = callback.data

    if data is None:
        return

    parts = data.split(":")
    saved = await state.get_data()
    if len(parts) < 2 or not saved.get("token") or parts[1] != saved["token"]:
        await callback.message.answer(
            "Этот поиск устарел. Начни новый поиск.", reply_markup=navigation_keyboard()
        )
        return
    if parts[0] == "results":
        await send_search_results(callback.message, saved["search"], saved["token"])
        return
    if (
        len(parts) != 3
        or not parts[2].isascii()
        or not parts[2].isdigit()
        or len(parts[2]) > 3
    ):
        return
    page = int(parts[2])
    if not 1 <= page <= min(saved["search"]["total_pages"], 500):
        return
    try:
        data = await movie_api.search_movies(saved["query"], page)
    except BackendError as exc:
        await callback.message.answer(str(exc))
        return
    # Не возвращаем старый поиск, если пользователь уже начал новый.
    if (await state.get_data()).get("token") != saved["token"]:
        return
    if not data["results"]:
        await callback.message.answer(
            "На этой странице ничего нет. Выбери другую страницу."
        )
        return
    await send_search_results(callback.message, data, saved["token"])
    await state.update_data(search=data)


@dp.callback_query(F.data.startswith("movie:"))
async def movie_selected_handler(
    callback: CallbackQuery, state: FSMContext, movie_api: MovieAPI
):
    # Убираем индикатор ожидания до сетевого запроса.
    await callback.answer()
    if not isinstance(callback.message, Message):
        return
    
    data = callback.data
    if data is None:
        return
    
    parts = data.split(":")
    
    saved = await state.get_data()
    if len(parts) != 3 or not saved.get("token") or parts[1] != saved["token"]:
        await callback.message.answer(
            "Этот поиск устарел. Начни новый поиск.", reply_markup=navigation_keyboard()
        )
        return
    raw_id = parts[2]
    if (
        not raw_id.isascii()
        or not raw_id.isdigit()
        or len(raw_id) > 12
        or int(raw_id) <= 0
    ):
        await callback.message.answer("Некорректный выбор. Выполни поиск заново.")
        return
    try:
        movie = await movie_api.movie_details(int(raw_id))
    except BackendError as exc:
        await callback.message.answer(str(exc))
        return

    if (await state.get_data()).get("token") != saved["token"]:
        return
    # Текст отправляем отдельно: длинное описание не поместится в подпись к фото.
    card_text = format_movie_card(movie)

    keyboard = movie_actions_keyboard(
        movie.id,
        saved["token"],
    )

    if movie.poster_url and movie.poster_url.startswith("https://"):
        try:
            await callback.message.answer_photo(photo=movie.poster_url)
        except TelegramBadRequest:
            pass
    await callback.message.answer(card_text, reply_markup=keyboard)


@dp.message(SearchStates.waiting_for_title)
async def invalid_title_handler(message: Message):
    await message.answer("Пожалуйста, отправь название фильма текстом.")

def positive_number(value: str) -> int | None:
    if value.isascii() and value.isdigit() and len(value) <= 12 and int(value) > 0:
        return int(value)
    return None


async def review_movie_id(callback: CallbackQuery, state: FSMContext) -> int | None:
    parts = (callback.data or "").split(":")
    saved = await state.get_data()
    if len(parts) == 4 and saved.get("token") and parts[2] == saved["token"]:
        movie_id = positive_number(parts[3])
        if movie_id:
            return movie_id
    await callback.message.answer("Кнопка устарела. Открой карточку через поиск заново.")
    return None


async def review_session_valid(callback: CallbackQuery, state: FSMContext) -> bool:
    saved = await state.get_data()
    parts = (callback.data or "").split(":")
    token = parts[1] if parts[0] == "rating" and len(parts) == 3 else parts[-1]
    valid = bool(saved.get("review_token") and token == saved["review_token"])
    if not valid:
        await callback.message.answer("Это оценивание уже завершено или устарело.")
    return valid


async def finish_review(state: FSMContext):
    data = await state.get_data()
    for key in ("review_token", "review_movie_id", "rating"):
        data.pop(key, None)
    await state.set_state(None)
    await state.set_data(data)


@dp.callback_query(F.data.startswith("review:start:"))
async def start_review_handler(callback: CallbackQuery, state: FSMContext):
    await callback.answer()
    if not isinstance(callback.message, Message):
        return
    movie_id = await review_movie_id(callback, state)
    if movie_id is None:
        return
    token = uuid4().hex[:12]
    await state.update_data(review_movie_id=movie_id, review_token=token, rating=None)
    await state.set_state(ReviewStates.waiting_for_rating)
    await callback.message.answer("⭐ Выбери оценку от 1 до 10:", reply_markup=rating_keyboard(token))


@dp.callback_query(ReviewStates.waiting_for_rating, F.data.startswith("rating:"))
async def rating_handler(callback: CallbackQuery, state: FSMContext):
    await callback.answer()
    if not isinstance(callback.message, Message) or not await review_session_valid(callback, state):
        return
    rating = positive_number((callback.data or "").split(":")[-1])
    if rating is None or rating > 10:
        await callback.message.answer("Выбери оценку от 1 до 10 кнопкой.")
        return
    data = await state.get_data()
    await state.update_data(rating=rating)
    await state.set_state(ReviewStates.waiting_for_review)
    await callback.message.answer(
        f"Оценка {rating}/10. Напиши отзыв или пропусти этот шаг.",
        reply_markup=review_text_keyboard(data["review_token"]),
    )


async def submit_review(message: Message, state: FSMContext, movie_api: MovieAPI,
                        telegram_id: int, username: str | None, review_text: str | None):
    data = await state.get_data()
    if not data.get("review_movie_id") or not data.get("rating"):
        await message.answer("Начни оценивание заново из карточки фильма.")
        return
    try:
        result = await movie_api.save_review(data["review_movie_id"], telegram_id,
                                             username, data["rating"], review_text)
    except BackendError as exc:
        await message.answer(str(exc))
        return
    if (await state.get_data()).get("review_token") != data.get("review_token"):
        return
    await finish_review(state)
    await message.answer(f"✅ Оценка {result['rating']}/10 сохранена!",
                         reply_markup=navigation_keyboard(data.get("token", ""), back=bool(data.get("token"))))


@dp.message(ReviewStates.waiting_for_review, F.text)
async def review_text_handler(message: Message, state: FSMContext, movie_api: MovieAPI):
    if message.from_user is None:
        return
    text = (message.text or "").strip()
    if not text or len(text) > 2000:
        await message.answer("Напиши отзыв от 1 до 2000 символов или нажми «Пропустить отзыв».")
        return
    await submit_review(message, state, movie_api, message.from_user.id, message.from_user.username, text)


@dp.callback_query(ReviewStates.waiting_for_review, F.data.startswith("review:skip:"))
async def skip_review_handler(callback: CallbackQuery, state: FSMContext, movie_api: MovieAPI):
    await callback.answer()
    if isinstance(callback.message, Message) and await review_session_valid(callback, state):
        await submit_review(callback.message, state, movie_api, callback.from_user.id, callback.from_user.username, None)


@dp.callback_query(F.data.startswith("review:cancel:"))
async def cancel_review_handler(callback: CallbackQuery, state: FSMContext):
    await callback.answer()
    if not isinstance(callback.message, Message) or not await review_session_valid(callback, state):
        return
    await finish_review(state)
    data = await state.get_data()
    await callback.message.answer("Оценивание отменено.",
        reply_markup=navigation_keyboard(data.get("token", ""), back=bool(data.get("token"))))


@dp.callback_query(F.data.startswith("review:list:"))
async def movie_reviews_handler(callback: CallbackQuery, state: FSMContext, movie_api: MovieAPI):
    await callback.answer()
    if not isinstance(callback.message, Message):
        return
    movie_id = await review_movie_id(callback, state)
    if movie_id is None:
        return
    try:
        reviews = await movie_api.get_movie_reviews(movie_id)
    except BackendError as exc:
        await callback.message.answer(str(exc))
        return
    if not reviews:
        await callback.message.answer("У этого фильма пока нет отзывов.")
        return
    await callback.message.answer(f"💬 Всего оценок: {len(reviews)}")
    for review in reviews[:10]:
        username = (review["username"] or "Пользователь")[:255]
        text = review["review_text"] or "Без текста"
        await callback.message.answer(f"👤 {username}\n⭐ {review['rating']}/10\n\n{text[:1500]}")
    if len(reviews) > 10:
        await callback.message.answer("Показаны только 10 последних оценок.")


@dp.callback_query(F.data.startswith("review:delete:"))
async def delete_review_handler(callback: CallbackQuery, state: FSMContext, movie_api: MovieAPI):
    await callback.answer()
    if not isinstance(callback.message, Message):
        return
    movie_id = await review_movie_id(callback, state)
    if movie_id is None:
        return
    try:
        await movie_api.delete_review(movie_id, callback.from_user.id)
    except BackendError as exc:
        await callback.message.answer(str(exc))
        return
    await callback.message.answer("✅ Твоя оценка и отзыв удалены.")


@dp.message(ReviewStates.waiting_for_rating)
async def invalid_rating_handler(message: Message):
    await message.answer("Выбери оценку кнопкой от 1 до 10 или отправь /cancel.")


@dp.message(ReviewStates.waiting_for_review)
async def invalid_review_handler(message: Message):
    await message.answer("Отправь отзыв текстом, нажми «Пропустить отзыв» или отправь /cancel.")


@dp.callback_query(F.data.startswith("rating:") | F.data.startswith("review:"))
async def stale_review_handler(callback: CallbackQuery):
    await callback.answer("Кнопка устарела. Открой карточку и начни заново.", show_alert=True)


async def main():
    if not TOKEN:
        raise RuntimeError("BOT_TOKEN не найден в файле .env")

    proxy = os.getenv("TELEGRAM_PROXY", "").strip()

    if proxy:
        session = AiohttpSession(proxy=proxy)
        bot = Bot(token=TOKEN, session=session)
        print("Telegram proxy enabled")
    else:
        bot = Bot(token=TOKEN)

    try:
        backend_url = os.getenv(
            "BACKEND_URL",
            "http://127.0.0.1:8000"
        ).strip()

        api_key = os.getenv("BOT_API_KEY", "").strip()

        if not api_key:
            raise RuntimeError("BOT_API_KEY is not configured")

        async with httpx.AsyncClient(
            base_url=backend_url,
            timeout=15.0,
            headers={"X-API-Key": api_key},
        ) as client:

            print("Starting Telegram bot...")

            await dp.start_polling(
                bot,
                movie_api=MovieAPI(client),
            )

    finally:
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
