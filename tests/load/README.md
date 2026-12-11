# Повторное нагрузочное тестирование

Команды ниже выполняются в PowerShell из корня проекта после установки зависимостей. Использовать **только отдельную тестовую БД `kino_test_db`**, не рабочую БД. Генератор и интеграционные тесты могут удалять данные тестовой БД.

1. Создать пустую базу `kino_test_db` в PostgreSQL, установить зависимости и задать адрес:

```powershell
python -m pip install -r backend/requirements.txt -r tests/load/requirements.txt
$env:DATABASE_URL = "postgresql+psycopg://USER:PASSWORD@127.0.0.1:5432/kino_test_db"
python -m alembic -c backend/alembic.ini upgrade head
python tests/load/seed.py --scale 1 --reset
```

Вместо USER/PASSWORD указать реальные локальные учётные данные. Генератор формирует 36 000 строк при `--scale 1`, 360 000 при `--scale 10` и выводит фактические размеры таблиц. `--reset` удаляет данные только в специально выделенной тестовой БД. Данные синтетические и отличаются от исходного набора Маши; старые измерения не заменяются автоматически.

2. В первом терминале запустить тестовый Backend:

```powershell
python -m uvicorn tests.load.load_app:app --host 127.0.0.1 --port 8000
```

TMDB для отзывов заменён заглушкой, тестовый ключ задаётся в `load_app.py`. Не запускать одновременно обычный Backend на том же порту.

3. Во втором терминале (активировать то же виртуальное окружение) запустить сценарий на 10 и 100 пользователей:

```powershell
New-Item -ItemType Directory -Force tests/load/recheck | Out-Null
python -m locust -f tests/load/locustfile.py --headless -u 10 -r 10 -t 60s --host http://127.0.0.1:8000 --csv tests/load/recheck/users_10
```

После каждого прогона остановить Backend, восстановить исходный набор командой `python tests/load/seed.py --scale 1 --reset` (с заданным DATABASE_URL), снова запустить Backend. Затем:

```powershell
python -m locust -f tests/load/locustfile.py --headless -u 100 -r 10 -t 60s --host http://127.0.0.1:8000 --csv tests/load/recheck/users_100
```

Для проверки роста объёма данных остановить сервер, использовать `--scale 10 --reset`, снова запустить сервер и повторить оба прогона с другим префиксом CSV. Сценарий по умолчанию создаёт новые записи; чтобы обращаться к предварительно заполненным пользователям и фильмам, включить `LOAD_SEED_SCALE` в терминале Locust:

```powershell
$env:LOAD_SEED_SCALE = "10"
python -m locust -f tests/load/locustfile.py --headless -u 100 -r 10 -t 60s --host http://127.0.0.1:8000 --csv tests/load/recheck/seeded_360k_users_100
Remove-Item Env:LOAD_SEED_SCALE
```

Для набора 36 000 строк использовать значение `1`. Для сопоставления двух объёмов применять одинаковый режим seeded. Старые CSV в `results/` не перезаписывать. Для стресс-теста можно повторить с `-u 500`, отслеживая ошибки и логи. Не запускать тест против публичного сервиса или реального TMDB.

Зафиксировать параметры оборудования и версии, сравнить p95 каждой операции, RPS и процент ошибок с [NFR](../../docs/architecture/NFR.md), приложить новые CSV и обновить [отчёт](../../docs/architecture/load_testing.md). Тест охватывает три операции, не все API. Проверка реальных внешних сервисов выполняется отдельно.
