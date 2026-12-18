"""HTTP/API-слой (веб-слой бэкенда) приложения «ПитомецТрекер».

Отвечает за:
- REST API (/api/types, /api/events) и контракт JSON с фронтендом;
- валидацию входных данных (Pydantic) и структурированные ответы 400 / 404;
- раздачу собранной статики фронтенда (frontend/dist).

Работа с БД изолирована в `storage/repository.py` за протоколом
`EventRepository`.
"""

import csv
import io
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal, Optional

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator

from ..storage.repository import EventRecord, EventRepository, ListMode, create_repository

EVENT_TYPES: list[dict[str, str]] = [
    {"code": "feeding", "label": "Кормление"},
    {"code": "walk", "label": "Прогулка"},
    {"code": "vet", "label": "Визит к ветеринару"},
]
TYPE_LABELS: dict[str, str] = {item["code"]: item["label"] for item in EVENT_TYPES}
EventTypeCode = Literal["feeding", "walk", "vet"]
COMMENT_LIMIT = 500


def to_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def format_utc_iso(dt: datetime) -> str:
    return to_utc(dt).isoformat(timespec="milliseconds").replace("+00:00", "Z")


class EventTypeOut(BaseModel):
    code: str
    label: str


class EventIn(BaseModel):
    type: EventTypeCode
    eventAt: datetime
    comment: str = Field(default="", max_length=COMMENT_LIMIT)

    @field_validator("eventAt", mode="before")
    @classmethod
    def require_datetime_string(cls, value: Any) -> Any:
        if not isinstance(value, str) or not value.strip():
            raise ValueError("Укажите корректные дату и время")
        return value

    @field_validator("eventAt", mode="after")
    @classmethod
    def normalize_event_at_utc(cls, value: datetime) -> datetime:
        return to_utc(value)

    @field_validator("comment", mode="before")
    @classmethod
    def normalize_comment(cls, value: Any) -> Any:
        return "" if value is None else value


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
)

# Репозиторий PostgreSQL открывает соединение только во время запроса.
_repository: EventRepository = create_repository()


def get_repository() -> EventRepository:
    return _repository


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


@app.exception_handler(HTTPException)
async def http_exception_handler(_: Request, exc: HTTPException) -> JSONResponse:
    error_code = "not_found" if exc.status_code == 404 else "http_error"
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": error_code, "message": str(exc.detail)},
    )


@app.get("/api/types", response_model=list[EventTypeOut])
def get_types() -> list[dict[str, str]]:
    return EVENT_TYPES


@app.get("/api/events", response_model=list[EventOut])
def list_events(
    mode: Optional[ListMode] = None,
    event_type: Optional[EventTypeCode] = Query(default=None, alias="type"),
    date_from: Optional[datetime] = Query(default=None, alias="from"),
    date_to: Optional[datetime] = Query(default=None, alias="to"),
    repo: EventRepository = Depends(get_repository),
) -> list[EventOut]:
    records = repo.list_events(
        mode=mode,
        event_type=event_type,
        date_from=to_utc(date_from) if date_from is not None else None,
        date_to=to_utc(date_to) if date_to is not None else None,
    )
    return [EventOut.from_record(r) for r in records]


@app.get("/api/events/export")
def export_events_csv(
    mode: Optional[ListMode] = None,
    event_type: Optional[EventTypeCode] = Query(default=None, alias="type"),
    date_from: Optional[datetime] = Query(default=None, alias="from"),
    date_to: Optional[datetime] = Query(default=None, alias="to"),
    repo: EventRepository = Depends(get_repository),
) -> Response:
    records = repo.list_events(
        mode=mode,
        event_type=event_type,
        date_from=to_utc(date_from) if date_from is not None else None,
        date_to=to_utc(date_to) if date_to is not None else None,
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
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.get("/api/events/{event_id}", response_model=EventOut)
def get_event(event_id: str, repo: EventRepository = Depends(get_repository)) -> EventOut:
    record = repo.get_by_id(event_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Событие не найдено")
    return EventOut.from_record(record)


@app.post("/api/events", response_model=EventOut, status_code=201)
def create_event(body: EventIn, repo: EventRepository = Depends(get_repository)) -> EventOut:
    record = repo.create(type=body.type, event_at=body.eventAt, comment=body.comment)
    return EventOut.from_record(record)


@app.put("/api/events/{event_id}", response_model=EventOut)
def update_event(
    event_id: str,
    body: EventIn,
    repo: EventRepository = Depends(get_repository),
) -> EventOut:
    record = repo.update(event_id, type=body.type, event_at=body.eventAt, comment=body.comment)
    if record is None:
        raise HTTPException(status_code=404, detail="Событие не найдено")
    return EventOut.from_record(record)


@app.delete("/api/events/{event_id}", status_code=204)
def delete_event(event_id: str, repo: EventRepository = Depends(get_repository)) -> Response:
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
