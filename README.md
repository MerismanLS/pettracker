# ПитомецТрекер

Веб-приложение для записи ухода за питомцем: кормления, прогулки и визиты
к ветеринару. События автоматически показываются в **Расписании** или
**Истории** по дате и времени. Приложение однопользовательское; авторизация
намеренно не входит в объём проекта.

## Архитектура

Клиент React + TypeScript (`frontend/`) вызывает REST API FastAPI. Python-код
сгруппирован в `backend/pet_tracker/`: HTTP-приложение находится в `api/`,
репозиторий и настройка PostgreSQL — в `storage/`, схема и seed-скрипт — рядом
с пакетом. В `ARCHITECTURE.md` описаны слои, схема данных, API и диаграмма
потока запроса.

```text
backend/pet_tracker/
├── api/       # FastAPI и REST endpoints
├── storage/   # подключение к PostgreSQL и репозитории
├── schema.sql
└── seed.py
frontend/src/  # страницы, компоненты, API-клиент и хуки React
tests/         # API и тесты слоя хранения
```

## Запуск локально

Требуются Python 3.11+, Node.js 18+ и запущенный Docker Desktop с Docker
Compose. В PowerShell перейдите в корень проекта (папку с `docker-compose.yml`)
и выполните команды ниже. PostgreSQL опубликован на порту **5433**, чтобы не
конфликтовать с локальным PostgreSQL на порту 5432.

Создайте виртуальное окружение (только при первом запуске) и установите
зависимости Python:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Запустите базу и заполните её демонстрационными событиями:

```powershell
docker compose up -d --wait db
.\.venv\Scripts\python.exe -m backend.pet_tracker.seed
```

Seed создаёт 41 событие и безопасен для повторного запуска: он обновляет
только записи с ID `seed-*`, не удаляя события пользователя.

Установите зависимости фронтенда и соберите приложение:

```powershell
Push-Location frontend
npm.cmd install
npm.cmd run build
Pop-Location
```

Запустите сервер из корня проекта:

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.pet_tracker.api.app:app --host 127.0.0.1 --port 8000
```

Откройте `http://127.0.0.1:8000`; документация API доступна по
`http://127.0.0.1:8000/docs`. Окно PowerShell с сервером оставьте открытым;
для остановки нажмите `Ctrl+C`. PostgreSQL можно остановить отдельно командой
`docker compose stop db` — данные в Docker volume сохранятся.

Сборка фронтенда необязательна для разработки: из корня проекта в одном
терминале запустите
`.\.venv\Scripts\python.exe -m uvicorn backend.pet_tracker.api.app:app --reload --port 8000`,
в другом из `frontend/` — `npm.cmd run dev`.
Vite проксирует `/api` на локальный FastAPI-сервер. `npm run dev:mock`
запускает клиент с демонстрационным API в памяти; это только режим разработки,
а не основное хранилище приложения.

## Проверки

```bash
python -m unittest discover -s tests -v
cd frontend
npm run typecheck
```
