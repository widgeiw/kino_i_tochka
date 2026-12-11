# Кино и точка

Telegram-бот для поиска фильмов, учёта просмотренного, списка «Хочу посмотреть», пользовательских оценок, отзывов и личной статистики.

**Команда:** Воронина Надежда Викторовна, Климова Арина Дмитриевна, Орлова Алёна Алексеевна, Панченко Мария Андреевна; группа 5130904/40104.

**Стек:** Python, aiogram, FastAPI, httpx, PostgreSQL, SQLAlchemy, Alembic, Docker Compose, pytest, Locust. Каталог фильмов — TMDB API.

## Запуск через Docker Compose

Требуется Docker Desktop / Docker Engine с Docker Compose. Из корня проекта в Git Bash:

```bash
cp .env.example .env
```

В `.env` заполнить `BOT_TOKEN` (от BotFather), `TMDB_READ_ACCESS_TOKEN` (TMDB API Read Access Token), `BOT_API_KEY` (собственный случайный секрет) и `POSTGRES_PASSWORD`. Для пароля PostgreSQL в данной конфигурации использовать безопасные для URL символы, например случайную шестнадцатеричную строку. Не коммитить `.env`. При необходимости заполнить `TELEGRAM_PROXY`.

```bash
docker compose config -q
docker compose up --build -d
docker compose ps
docker compose logs -f backend bot
```

Миграции выполняются автоматически перед запуском Backend. Backend доступен локально: [health](http://127.0.0.1:8000/health), [Swagger](http://127.0.0.1:8000/docs). Для защищённых запросов в Swagger указать `BOT_API_KEY` через Authorize. `/health` проверяет доступность процесса. В Telegram отправить `/start` своему боту.

Остановка: `docker compose down` (данные сохраняются в volume). Не применять `down -v`, если необходимо сохранить данные.

## Локальный запуск и тестирование

[Backend](backend/README.md) · [Telegram-бот](bot/README.md) · [Нагрузочные тесты](tests/load/README.md)

Для локального запуска нужен Python 3.12 (как в Docker) и отдельный доступный PostgreSQL. Из корня проекта (PowerShell):

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend/requirements.txt -r bot/requirements.txt
```

Модульные тесты используют заглушки; URL требуется для создания SQLAlchemy Engine, но подключение для этих тестов не выполняется:

```powershell
$env:DATABASE_URL = "sqlite://"
Remove-Item Env:RUN_DB_TESTS,Env:TEST_DATABASE_URL -ErrorAction SilentlyContinue
python -m pytest -q
```

Интеграционные тесты: создать отдельную пустую PostgreSQL БД `kino_test_db` (тесты очищают её таблицы), затем:

```powershell
$env:DATABASE_URL = "postgresql+psycopg://USER:PASSWORD@127.0.0.1:5432/kino_test_db"
$env:TEST_DATABASE_URL = $env:DATABASE_URL
$env:RUN_DB_TESTS = "1"
python -m alembic -c backend/alembic.ini upgrade head
python -m pytest -q
```

Заменить USER/PASSWORD на локальные учётные данные. Не использовать производственную БД. Перед нагрузочными тестами сбросить тестовые переменные либо открыть новый терминал.

## Документация проекта

| Требование | Файл |
|---|---|
| C4 System Context и Container | [Архитектура](docs/architecture/README.md) |
| Контракты API | [REST API](backend/API.md) |
| Нефункциональные требования | [NFR](docs/architecture/NFR.md) |
| ER-диаграмма, схема БД и обоснование NFR | [Схема БД](docs/architecture/db_scheme.md) |
| R/W, трафик, дисковое пространство и индексы | [Анализ БД](docs/architecture/db_analysis.md) |
| Схема масштабирования ×10 | [Масштабирование](docs/architecture/scaling.md) |
| Нагрузочное тестирование | [Отчёт](docs/architecture/load_testing.md) |

## Ручная проверка

1. `/start`: регистрация, повторный запуск без дубликата.
2. Поиск фильма, переход между страницами, открытие карточки и возврат.
3. Добавление в «Хочу посмотреть», переход в «Просмотрено», удаление из списка.
4. Выставление оценки 1–10, сохранение/редактирование текста отзыва, просмотр и удаление отзыва.
5. Проверка личной статистики и независимости списков двух пользователей.
6. Перезапуск контейнеров и проверка сохранённых данных.

Результаты нагрузочных тестов сохранены в репозитории. Известные ограничения и необходимые повторные замеры описаны в отчёте; результаты реального Telegram/TMDB отдельно не подтверждены.
