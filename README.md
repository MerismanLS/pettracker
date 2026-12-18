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

Требуются Python 3.11+, Node.js 18+ и Docker с Docker Compose.

1. Создайте и активируйте виртуальное окружение Python, затем установите
   зависимости:
   ```bash
   python -m venv .venv
   # Windows PowerShell:
   .venv\Scripts\Activate.ps1
   # Linux/macOS:
   source .venv/bin/activate
   pip install -r requirements.txt
   ```
2. Запустите PostgreSQL и дождитесь его готовности:
   ```bash
   docker compose up -d --wait db
   ```
   По умолчанию используется `postgresql://postgres:postgres@localhost:5433/pet_tracker`.
   Для другой базы задайте переменную окружения `DATABASE_URL`.
3. Создайте таблицу и загрузите примеры (41 событие):
   ```bash
   python -m backend.pet_tracker.seed
   ```
   Скрипт обновляет только записи с ID `seed-*`; пользовательские записи
   не удаляются. Его можно безопасно запускать повторно.
4. Установите зависимости и соберите фронтенд:
   ```bash
   cd frontend
   npm install
   npm run build
   cd ..
   ```
5. Запустите единый сервер приложения:
   ```bash
   uvicorn backend.pet_tracker.api.app:app --host 127.0.0.1 --port 8000
   ```
   Откройте `http://127.0.0.1:8000`; документация API доступна по
   `http://127.0.0.1:8000/docs`.

Сборка фронтенда необязательна для разработки: из корня проекта в одном
терминале запустите `uvicorn backend.pet_tracker.api.app:app --reload --port 8000`,
в другом из `frontend/` — `npm run dev`.
Vite проксирует `/api` на локальный FastAPI-сервер. `npm run dev:mock`
запускает клиент с демонстрационным API в памяти; это только режим разработки,
а не основное хранилище приложения.

## Проверки

```bash
python -m unittest discover -s tests -v
cd frontend
npm run typecheck
```
