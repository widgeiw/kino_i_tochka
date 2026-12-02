from aiogram.types import (ReplyKeyboardMarkup, KeyboardButton,
                           InlineKeyboardMarkup, InlineKeyboardButton)


main_keyboard = ReplyKeyboardMarkup(
    keyboard=[
        [
            KeyboardButton(text="🔎 Поиск фильма"),
            KeyboardButton(text="✅ Просмотрено")
        ],
        [
            KeyboardButton(text="❤️ Хочу посмотреть"),
            KeyboardButton(text="👤 Мой профиль")
        ]
    ],
    resize_keyboard=True
)


def navigation_keyboard(token: str = "", back: bool = False) -> InlineKeyboardMarkup:
    rows = []
    if back:
        rows.append([InlineKeyboardButton(text="⬅️ К результатам", callback_data=f"results:{token}")])
    rows.append([
        InlineKeyboardButton(text="🔎 Новый поиск", callback_data="search:new"),
        InlineKeyboardButton(text="🏠 В меню", callback_data="nav:menu"),
    ])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def movie_selection_keyboard(movies: list[dict], page: int = 1,
                             total_pages: int = 1, token: str = "") -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(
            text=f"{index}. {movie['title'][:60]}",
            callback_data=f"movie:{token}:{movie['id']}",
        )]
        for index, movie in enumerate(movies[:20], start=1)
    ]
    paging = []
    if page > 1:
        paging.append(InlineKeyboardButton(text="⬅️ Назад", callback_data=f"page:{token}:{page - 1}"))
    if page < min(total_pages, 500):
        paging.append(InlineKeyboardButton(text="Вперёд ➡️", callback_data=f"page:{token}:{page + 1}"))
    if paging:
        rows.append(paging)
    rows.extend(navigation_keyboard().inline_keyboard)
    return InlineKeyboardMarkup(inline_keyboard=rows)

def movie_actions_keyboard(
    movie_id: int,
    token: str,
) -> InlineKeyboardMarkup:

    rows = [
        [InlineKeyboardButton(text="✅ Просмотрено", callback_data=f"save:{token}:watched:{movie_id}")],
        [InlineKeyboardButton(text="❤️ Хочу посмотреть", callback_data=f"save:{token}:want_to_watch:{movie_id}")],
        [
            InlineKeyboardButton(
                text="⭐ Оценить/изменить отзыв",
                callback_data=f"review:start:{token}:{movie_id}",
            )
        ],
        [
            InlineKeyboardButton(
                text="💬 Читать отзывы",
                callback_data=f"review:list:{token}:{movie_id}",
            )
        ],
        [
            InlineKeyboardButton(
                text="🗑 Удалить мой отзыв",
                callback_data=f"review:delete:{token}:{movie_id}",
            )
        ],
    ]

    rows.extend(
        navigation_keyboard(token, back=True).inline_keyboard
    )

    return InlineKeyboardMarkup(inline_keyboard=rows)


def rating_keyboard(token: str = "") -> InlineKeyboardMarkup:

    rows = []

    for start in (1, 6):
        rows.append([
            InlineKeyboardButton(
                text=str(rating),
                callback_data=f"rating:{token}:{rating}",
            )
            for rating in range(start, start + 5)
        ])

    rows.append([
        InlineKeyboardButton(
            text="❌ Отмена",
            callback_data=f"review:cancel:{token}",
        )
    ])

    return InlineKeyboardMarkup(inline_keyboard=rows)


def review_text_keyboard(token: str = "") -> InlineKeyboardMarkup:

    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="Пропустить отзыв",
                    callback_data=f"review:skip:{token}",
                )
            ],
            [
                InlineKeyboardButton(
                    text="❌ Отмена",
                    callback_data=f"review:cancel:{token}",
                )
            ],
        ]
    )

def user_list_keyboard(movies: list[dict], token: str, page: int,
                       pages: int, status: str) -> InlineKeyboardMarkup:
    rows = []
    target = "watched" if status == "want_to_watch" else "want_to_watch"
    label = "✅ В просмотренное" if target == "watched" else "❤️ В желаемое"
    for index, movie in enumerate(movies, start=1):
        rows.append([
            InlineKeyboardButton(text=f"{index}. {label}",
                                 callback_data=f"listmove:{token}:{target}:{movie['tmdb_id']}"),
            InlineKeyboardButton(text=f"{index}. 🗑 Удалить",
                                 callback_data=f"listdelete:{token}:{movie['tmdb_id']}"),
        ])
    paging = []
    if page > 1:
        paging.append(InlineKeyboardButton(text="⬅️ Назад", callback_data=f"listpage:{token}:{page - 1}"))
    if page < pages:
        paging.append(InlineKeyboardButton(text="Вперёд ➡️", callback_data=f"listpage:{token}:{page + 1}"))
    if paging:
        rows.append(paging)
    rows.extend(navigation_keyboard().inline_keyboard)
    return InlineKeyboardMarkup(inline_keyboard=rows)
