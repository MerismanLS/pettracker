"""HTTP/API-слой (веб-слой бэкенда) приложения «ПитомецТрекер».

Отвечает за:
- REST API (/api/types, /api/events) и контракт JSON с фронтендом;
- валидацию входных данных (Pydantic) и структурированные ответы 400 / 404;
- синхронизацию времени фронта с часами БД (заголовок X-Server-Time);
- раздачу собранной статики фронтенда (frontend/dist).

Работа с БД изолирована в `storage/repository.py` за протоколом
`EventRepository`.
"""

import csv
import io
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Annotated, Any, Literal, Optional

import psycopg
from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, BeforeValidator, Field, field_validator

from ..storage.repository import EventRecord, EventRepository, ListMode, create_repository

EVENT_TYPES: list[dict[str, str]] = [
    {"code": "feeding", "label": "Кормление"},
    {"code": "walk", "label": "Прогулка"},
    {"code": "vet", "label": "Визит к ветеринару"},
]
TYPE_LABELS: dict[str, str] = {item["code"]: item["label"] for item in EVENT_TYPES}
EventTypeCode = Literal["feeding", "walk", "vet"]
COMMENT_LIMIT = 500
SERVER_TIME_HEADER = "X-Server-Time"

# Строгий ISO 8601 дата+время: отклоняет Unix timestamp вроде "1700000000" и голые даты
_ISO_DATETIME_RE = re.compile(
    r"^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}(?::\d{2}(?:\.\d{1,9})?)?(?:[Zz]|[+-]\d{2}:\d{2})?$"
)


def to_utc(dt: datetime) -> datetime:
    try:
        if dt.tzinfo is None:
            return dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except (OverflowError, ValueError) as exc:
        raise ValueError("Дата выходит за допустимый диапазон") from exc


def parse_iso_datetime(value: Any) -> datetime:
    """Строго разобрать ISO 8601 строку даты-времени и перевести в UTC."""
    if not isinstance(value, str):
        raise ValueError("Укажите корректные дату и время")
    raw = value.strip()
    if not raw or not _ISO_DATETIME_RE.match(raw):
        raise ValueError("Укажите дату и время в формате ISO 8601")
    # Python fromisoformat поддерживает максимум 6 знаков долей секунды (микросекунды)
    normalized = re.sub(r"(\.\d{6})\d+", r"\1", raw)
    try:
        dt = datetime.fromisoformat(normalized)
    except ValueError as exc:
        raise ValueError("Укажите корректные дату и время") from exc
    return to_utc(dt)


IsoDateTime = Annotated[datetime, BeforeValidator(parse_iso_datetime)]


def format_utc_iso(dt: datetime) -> str:
    return to_utc(dt).isoformat(timespec="milliseconds").replace("+00:00", "Z")


class EventTypeOut(BaseModel):
    code: str
    label: str


class EventIn(BaseModel):
    type: EventTypeCode
    eventAt: IsoDateTime
    comment: str = Field(default="", max_length=COMMENT_LIMIT)

    @field_validator("comment", mode="before")
    @classmethod
    def normalize_comment(cls, value: Any) -> Any:
        if value is None:
            return ""
        if isinstance(value, str) and "\x00" in value:
            raise ValueError("Комментарий содержит недопустимый символ")
        return value


class EventOut(BaseModel):
    id: str
    type: str
    eventAt: str
    comment: str
    createdAt: str

    @classmethod
    def from_record(cls, record: EventRecord) -> "EventOut":
        return cls(
            id=record.id,
            type=record.type,
            eventAt=format_utc_iso(record.event_at),
            comment=record.comment,
            createdAt=format_utc_iso(record.created_at),
        )


app = FastAPI(title="ПитомецТрекер API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # На этапе разработки; при раздаче единым сервером CORS не требуется
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=[SERVER_TIME_HEADER],
)

# Репозиторий PostgreSQL открывает соединение только во время запроса.
_repository: EventRepository = create_repository()


def get_repository() -> EventRepository:
    return _repository


def _set_server_time_header(response: Response, repo: EventRepository) -> None:
    response.headers[SERVER_TIME_HEADER] = format_utc_iso(repo.get_current_time())


def _reject_nul_event_id(event_id: str) -> None:
    if "\x00" in event_id:
        raise HTTPException(status_code=400, detail="Некорректный идентификатор события")


def _format_validation_message(field: str, err: dict[str, Any]) -> str:
    err_type = err.get("type", "")
    if field == "type":
        return "Выберите тип из списка"
    if field == "eventAt":
        return "Укажите корректные дату и время"
    if field == "comment":
        if err_type == "string_too_long":
            raw = err.get("input")
            suffix = f" (сейчас {len(raw)})" if isinstance(raw, str) else ""
            return f"Не более {COMMENT_LIMIT} символов{suffix}"
        if err_type == "value_error":
            return "Комментарий содержит недопустимый символ"
        return "Комментарий должен быть строкой"
    if field in ("from", "to"):
        return "Некорректный формат даты фильтра"
    if field == "mode":
        return "Некорректный режим списка"
    if field == "body":
        return "Ожидался корректный JSON-объект"
    return str(err.get("msg", "Некорректное значение"))


@app.exception_handler(RequestValidationError)
async def request_validation_handler(_: Request, exc: RequestValidationError) -> JSONResponse:
    fields = []
    for err in exc.errors():
        loc = [str(part) for part in err.get("loc", ()) if part not in ("body", "query", "path")]
        field_name = loc[-1] if loc else "body"
        fields.append({"field": field_name, "message": _format_validation_message(field_name, err)})
    return JSONResponse(
        status_code=400,
        content={
            "error": "validation_error",
            "message": "Проверьте поля формы",
            "fields": fields,
        },
    )


@app.exception_handler(psycopg.DataError)
async def db_data_error_handler(_: Request, __: psycopg.DataError) -> JSONResponse:
    return JSONResponse(
        status_code=400,
        content={
            "error": "validation_error",
            "message": "Переданы некорректные данные",
            "fields": [],
        },
    )


@app.exception_handler(psycopg.IntegrityError)
async def db_integrity_error_handler(_: Request, __: psycopg.IntegrityError) -> JSONResponse:
    return JSONResponse(
        status_code=400,
        content={
            "error": "validation_error",
            "message": "Нарушены ограничения данных",
            "fields": [],
        },
    )


@app.exception_handler(HTTPException)
async def http_exception_handler(_: Request, exc: HTTPException) -> JSONResponse:
    code_map = {
        400: "validation_error",
        404: "not_found",
    }
    error_code = code_map.get(exc.status_code, "http_error")
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": error_code, "message": str(exc.detail)},
    )


@app.get("/api/types", response_model=list[EventTypeOut])
def get_types() -> list[dict[str, str]]:
    return EVENT_TYPES


@app.get("/api/events", response_model=list[EventOut])
def list_events(
    response: Response,
    mode: Optional[ListMode] = None,
    event_type: Optional[EventTypeCode] = Query(default=None, alias="type"),
    date_from: Optional[IsoDateTime] = Query(default=None, alias="from"),
    date_to: Optional[IsoDateTime] = Query(default=None, alias="to"),
    repo: EventRepository = Depends(get_repository),
) -> list[EventOut]:
    records = repo.list_events(
        mode=mode,
        event_type=event_type,
        date_from=date_from,
        date_to=date_to,
    )
    _set_server_time_header(response, repo)
    return [EventOut.from_record(r) for r in records]


@app.get("/api/events/export")
def export_events_csv(
    mode: Optional[ListMode] = None,
    event_type: Optional[EventTypeCode] = Query(default=None, alias="type"),
    date_from: Optional[IsoDateTime] = Query(default=None, alias="from"),
    date_to: Optional[IsoDateTime] = Query(default=None, alias="to"),
    repo: EventRepository = Depends(get_repository),
) -> Response:
    records = repo.list_events(
        mode=mode,
        event_type=event_type,
        date_from=date_from,
        date_to=date_to,
    )
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["ID", "Тип", "Дата и время (UTC)", "Комментарий", "Создано (UTC)"])
    for r in records:
        writer.writerow([
            r.id,
            TYPE_LABELS.get(r.type, r.type),
            format_utc_iso(r.event_at),
            r.comment,
            format_utc_iso(r.created_at),
        ])

    filename = f"pettracker-{mode or 'events'}.csv"
    return Response(
        content="\ufeff" + buf.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            SERVER_TIME_HEADER: format_utc_iso(repo.get_current_time()),
        },
    )


@app.get("/api/events/{event_id}", response_model=EventOut)
def get_event(
    event_id: str,
    response: Response,
    repo: EventRepository = Depends(get_repository),
) -> EventOut:
    _reject_nul_event_id(event_id)
    record = repo.get_by_id(event_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Событие не найдено")
    _set_server_time_header(response, repo)
    return EventOut.from_record(record)


@app.post("/api/events", response_model=EventOut, status_code=201)
def create_event(
    body: EventIn,
    response: Response,
    repo: EventRepository = Depends(get_repository),
) -> EventOut:
    record = repo.create(type=body.type, event_at=body.eventAt, comment=body.comment)
    _set_server_time_header(response, repo)
    return EventOut.from_record(record)


@app.put("/api/events/{event_id}", response_model=EventOut)
def update_event(
    event_id: str,
    body: EventIn,
    response: Response,
    repo: EventRepository = Depends(get_repository),
) -> EventOut:
    _reject_nul_event_id(event_id)
    record = repo.update(event_id, type=body.type, event_at=body.eventAt, comment=body.comment)
    if record is None:
        raise HTTPException(status_code=404, detail="Событие не найдено")
    _set_server_time_header(response, repo)
    return EventOut.from_record(record)


@app.delete("/api/events/{event_id}", status_code=204)
def delete_event(event_id: str, repo: EventRepository = Depends(get_repository)) -> Response:
    _reject_nul_event_id(event_id)
    if not repo.delete(event_id):
        raise HTTPException(status_code=404, detail="Событие не найдено")
    return Response(status_code=204)


# Раздача собранного фронтенда (frontend/dist) единым сервером
PROJECT_ROOT = Path(__file__).resolve().parents[3]
FRONTEND_DIST = (PROJECT_ROOT / "frontend" / "dist").resolve()

if FRONTEND_DIST.is_dir():
    assets_dir = FRONTEND_DIST / "assets"
    if assets_dir.is_dir():
        app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_spa(full_path: str) -> FileResponse:
        if full_path == "api" or full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="Маршрут API не найден")
        if full_path:
            candidate = (FRONTEND_DIST / full_path).resolve()
            if candidate.is_relative_to(FRONTEND_DIST) and candidate.is_file():
                return FileResponse(candidate)
        return FileResponse(FRONTEND_DIST / "index.html")
