## Структура базы данных

База данных проекта состоит из 4 основных таблиц:

- `users` — информация о пользователях Telegram;
- `movies` — информация о фильмах, полученная из TMDB API;
- `user_movies` — связь пользователей с фильмами и статус просмотра;
- `reviews` — пользовательские оценки и отзывы о фильмах.

Для управления миграциями используется служебная таблица `alembic_version`, создаваемая Alembic.

### ER-диаграмма

```mermaid
erDiagram
    users {
        bigint id PK "IDENTITY"
        bigint telegram_id UK
        varchar(255) username
        timestamptz created_at
    }

    movies {
        bigint id PK "IDENTITY"
        bigint tmdb_id UK
        varchar(500) title
        text overview
        date release_date
        numeric(3,1) vote_average
        varchar(500) poster_path
        integer runtime
        timestamptz created_at
    }

    user_movies {
        bigint id PK "IDENTITY"
        bigint user_id FK
        bigint movie_id FK
        varchar(20) status
        timestamptz added_at
    }

    reviews {
        bigint id PK "IDENTITY"
        bigint user_id FK
        bigint movie_id FK
        smallint rating
        text review_text
        timestamptz created_at
        timestamptz updated_at
    }

    users ||--o{ user_movies : "user_id"
    movies ||--o{ user_movies : "movie_id"
    users ||--o{ reviews : "user_id"
    movies ||--o{ reviews : "movie_id"
```

### Описание таблиц

#### 1. Таблица `users`

Хранит информацию о пользователях Telegram.

| Столбец | Тип данных | Ограничения | Описание |
|---|---|---|---|
| `id` | BIGINT | PK, IDENTITY | Уникальный идентификатор пользователя |
| `telegram_id` | BIGINT | UNIQUE, NOT NULL | Уникальный ID пользователя в Telegram |
| `username` | VARCHAR(255) | NULL | Имя пользователя Telegram |
| `created_at` | TIMESTAMPTZ | NOT NULL, DEFAULT NOW() | Дата и время регистрации |

#### 2. Таблица `movies`

Хранит информацию о фильмах, полученную из TMDB API.

| Столбец | Тип данных | Ограничения | Описание |
|---|---|---|---|
| `id` | BIGINT | PK, IDENTITY | Уникальный идентификатор фильма в БД |
| `tmdb_id` | BIGINT | UNIQUE, NOT NULL | Идентификатор фильма в TMDB |
| `title` | VARCHAR(500) | NOT NULL | Название фильма |
| `overview` | TEXT | NULL | Описание фильма |
| `release_date` | DATE | NULL | Дата выхода |
| `vote_average` | NUMERIC(3,1) | NULL | Средняя оценка TMDB (от 0 до 10) |
| `poster_path` | VARCHAR(500) | NULL | Путь к постеру |
| `runtime` | INTEGER | NULL | Продолжительность фильма в минутах |
| `created_at` | TIMESTAMPTZ | NOT NULL, DEFAULT NOW() | Дата добавления в БД |

**Ограничения:**
- `tmdb_id` — уникальный идентификатор фильма.
- `runtime` должен быть больше 0, если значение указано.
- `vote_average` должен находиться в диапазоне от 0 до 10.

#### 3. Таблица `user_movies`

Связывает пользователей с фильмами и хранит статус просмотра.

| Столбец | Тип данных | Ограничения | Описание |
|---|---|---|---|
| `id` | BIGINT | PK, IDENTITY | Уникальный идентификатор записи |
| `user_id` | BIGINT | FK, NOT NULL | Ссылка на пользователя |
| `movie_id` | BIGINT | FK, NOT NULL | Ссылка на фильм |
| `status` | VARCHAR(20) | NOT NULL | Статус просмотра |
| `added_at` | TIMESTAMPTZ | NOT NULL, DEFAULT NOW() | Дата добавления фильма |

**Ограничения:**
- `user_id` ссылается на `users.id`.
- `movie_id` ссылается на `movies.id`.
- Пара (`user_id`, `movie_id`) уникальна.
- `status` может принимать значения `watched` или `want_to_watch`.
- При удалении пользователя или фильма связанные записи удаляются каскадно (`ON DELETE CASCADE`).

#### 4. Таблица `reviews`

Хранит оценки и текстовые отзывы пользователей о фильмах.

| Столбец | Тип данных | Ограничения | Описание |
|---|---|---|---|
| `id` | BIGINT | PK, IDENTITY | Уникальный идентификатор отзыва |
| `user_id` | BIGINT | FK, NOT NULL | Ссылка на пользователя |
| `movie_id` | BIGINT | FK, NOT NULL | Ссылка на фильм |
| `rating` | SMALLINT | NOT NULL | Оценка фильма от 1 до 10 |
| `review_text` | TEXT | NULL | Текстовый отзыв |
| `created_at` | TIMESTAMPTZ | NOT NULL, DEFAULT NOW() | Дата создания отзыва |
| `updated_at` | TIMESTAMPTZ | NOT NULL, DEFAULT NOW() | Дата последнего обновления |

**Ограничения:**
- `user_id` ссылается на `users.id`.
- `movie_id` ссылается на `movies.id`.
- Пара (`user_id`, `movie_id`) уникальна: один пользователь может оставить один отзыв на один фильм.
- `rating` должен находиться в диапазоне от 1 до 10.
- При удалении пользователя или фильма связанные отзывы удаляются каскадно (`ON DELETE CASCADE`).

### Индексы

В базе данных созданы дополнительные индексы для ускорения поиска и фильтрации:

| Индекс | Таблица | Столбец | Назначение |
|---|---|---|---|
| `idx_movies_title` | movies | title | Поиск фильмов по названию |
| `idx_reviews_movie_id` | reviews | movie_id | Получение отзывов по фильму |
| `idx_reviews_user_id` | reviews | user_id | Получение отзывов пользователя |
| `idx_user_movies_movie_id` | user_movies | movie_id | Поиск пользователей, связанных с фильмом |
| `idx_user_movies_status` | user_movies | status | Фильтрация по статусу просмотра |
| `idx_user_movies_user_id` | user_movies | user_id | Получение списка фильмов пользователя |

Дополнительно PostgreSQL автоматически создаёт индексы для первичных ключей и UNIQUE-ограничений.

### Управление миграциями

Для управления структурой базы данных используется Alembic. Служебная таблица `alembic_version` хранит текущую версию схемы базы данных и не относится к основным таблицам приложения.