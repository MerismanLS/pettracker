# Архитектура проекта «ПитомецТрекер»

## 1. Выбор технологий

| Слой | Технология | Обоснование |
| --- | --- | --- |
| Фронтенд | React 18 + TypeScript + Vite | Требование ТЗ; строгая типизация контракта API, быстрая сборка в статику `frontend/dist/`. |
| HTTP/API-слой (веб-слой бэкенда) | Python + FastAPI + Pydantic v2 + Uvicorn | Декларативная валидация входных данных (Pydantic), автодокументация `/docs`, встроенная раздача статики SPA, минимальный объём кода. |
| Слой доступа к данным (DAL / Repository) | Протокол `EventRepository` (`repository.py`) | Изолирует HTTP-слой от конкретной СУБД. Для разработки используется `InMemoryEventRepository`; команда БД подключает Postgres или MongoDB, реализуя 5 методов протокола. |
| База данных | Postgres / MongoDB *(зона команды БД)* | Одна таблица/коллекция событий; фильтрация, сортировка и разделение расписание/история выполняются параметризованными запросами в БД. |

---

## 2. Поток данных

```mermaid
flowchart LR
    User["Пользователь (браузер)"] --> UI["React + TypeScript SPA"]
    UI -->|"HTTP/JSON (fetch /api/*)"| API["FastAPI HTTP/API-слой (main.py)"]
    API -->|"Валидация Pydantic + DI"| Repo["EventRepository (repository.py)"]
    Repo -->|"Параметризованные WHERE / ORDER BY"| DB[("БД: Postgres / MongoDB")]
    DB -->|"Строки / документы"| Repo
    Repo -->|"EventRecord (UTC)"| API
    API -->|"JSON (200 / 201 / 204 / 400 / 404)"| UI
    API -.->|"Статика frontend/dist"| User
```

### Путь запроса (пример: «Добавить событие»)
1. Пользователь заполняет форму `EventForm` (тип, дата-время в местном времени, комментарий) и нажимает «Добавить».
2. Фронтенд переводит локальную дату в UTC ISO 8601 (`utils/datetime.ts`) и отправляет `POST /api/events`.
3. `main.py` валидирует тело запроса моделью `EventIn` (Pydantic): при ошибке возвращает `400` со списком `fields`, которые отображаются рядом с полями формы.
4. При валидных данных `main.py` вызывает `repo.create(type, event_at, comment)` — репозиторий сохраняет запись в БД с автоматическим `created_at` (UTC) и возвращает `EventRecord`.
5. `main.py` сериализует `EventRecord` в JSON (`201 Created`).
6. Фронтенд переходит на `/schedule` (если `eventAt >= now`) или `/history` (если `eventAt < now`) и запрашивает `GET /api/events?mode=...`, где БД вычисляет попадание и сортировку.

---

## 3. Схема сущности «Событие»

Все три типа событий (`feeding`, `walk`, `vet`) хранятся в одной таблице/коллекции; отдельной таблицы типов и флага «будущее/прошедшее» нет.

| Поле (БД / `EventRecord`) | Поле (JSON API) | Тип | Ограничения |
| --- | --- | --- | --- |
| `id` | `id` | `string` | Первичный ключ |
| `type` | `type` | `string` | Одно из: `feeding`, `walk`, `vet` |
| `event_at` | `eventAt` | `datetime` (UTC) / ISO 8601 `Z` | Обязательно, валидная дата-время |
| `comment` | `comment` | `string` | По умолчанию `""`, не более 500 символов |
| `created_at` | `createdAt` | `datetime` (UTC) / ISO 8601 `Z` | Проставляется автоматически на сервере/в БД |

---

## 4. Контракт REST API

| Метод | Путь | Параметры / тело | Ответ |
| --- | --- | --- | --- |
| `GET` | `/api/types` | — | `200` `EventType[]` (`[{ code, label }]`) |
| `GET` | `/api/events` | `?mode=upcoming\|past&type=...&from=ISO&to=ISO` | `200` `EventOut[]` |
| `GET` | `/api/events/export` | `?mode=upcoming\|past&type=...&from=ISO&to=ISO` | `200` `text/csv` (UTF-8 BOM) |
| `GET` | `/api/events/{id}` | — | `200` `EventOut` / `404` |
| `POST` | `/api/events` | `{ type, eventAt, comment }` | `201` `EventOut` / `400` |
| `PUT` | `/api/events/{id}` | `{ type, eventAt, comment }` | `200` `EventOut` / `400` / `404` |
| `DELETE` | `/api/events/{id}` | — | `204` / `404` |

Формат ошибок:
- `400 Bad Request`: `{ "error": "validation_error", "message": "Проверьте поля формы", "fields": [{ "field": "...", "message": "..." }] }`
- `404 Not Found`: `{ "error": "not_found", "message": "Событие не найдено" }`

---

## 5. Подключение базы данных (инструкция для команды БД)

HTTP-слой не зависит от конкретной СУБД и общается с данными исключительно через протокол `EventRepository` в `repository.py`:

1. Реализуйте класс с 5 методами: `list_events`, `get_by_id`, `create`, `update`, `delete`, возвращающими `EventRecord` (даты в UTC).
2. В `list_events` выполните разделение и сортировку **на стороне БД** параметризованным запросом:
   - `mode == "upcoming"`: `event_at >= NOW()` (граница «сейчас» относится к расписанию), `ORDER BY event_at ASC`
   - `mode == "past"`: `event_at < NOW()`, `ORDER BY event_at DESC`
   - `event_type`: `type = :event_type`
   - `date_from` / `date_to`: `event_at >= :date_from` и `event_at <= :date_to` (обе границы включительно)
3. Подключите ваш класс в `create_repository()` в `repository.py`.
4. Прогоните контрактные тесты `python -m unittest discover -s tests -v`, подменив репозиторий в `tests/test_api.py`.

---

## 6. Безопасность и упрощения

- **Без авторизации**: приложение однопользовательское (по ТЗ).
- **Валидация на бэкенде**: выполняется Pydantic-моделями в `main.py`; невалидный JSON или поля не приводят к `500`.
- **Защита от XSS**: React экранирует текст комментариев; `dangerouslySetInnerHTML` не используется.
- **Защита от SQL/NoSQL-инъекций**: все параметры фильтрации передаются отдельно в `EventRepository` и должны биндиться параметризованными запросами.
