# Backend — «Кино и точка»

Основной способ запуска — [Docker Compose](../README.md). Для локальной разработки из корня проекта используйте Python 3.12 и PostgreSQL. Установите зависимости в виртуальном окружении:

```powershell
python -m pip install -r backend/requirements.txt
```

В корневом `.env` задайте `DATABASE_URL` (например, `postgresql+psycopg://USER:PASSWORD@127.0.0.1:5432/kino_db`), `TMDB_READ_ACCESS_TOKEN`, `BOT_API_KEY`. База должна существовать. Не добавляйте `.env` в Git. Переменные окружения также можно задать напрямую.

```powershell
python -m alembic -c backend/alembic.ini upgrade head
python -m uvicorn backend.app.main:app --reload
```

Проверка: http://127.0.0.1:8000/health и http://127.0.0.1:8000/docs. Для пользовательских операций укажите API-ключ в Swagger. Подробнее: [контракты API](API.md), [тестирование](../README.md#локальный-запуск-и-тестирование).
