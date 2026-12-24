"""Repository layer: PostgreSQL implementation and in-memory test repository."""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Literal, Optional, Protocol, cast

from .database import connect

ListMode = Literal["upcoming", "past"]
_SELECT_COLUMNS = "id, type, event_at, comment, created_at"


@dataclass
class EventRecord:
    """Доменная запись события (внутренний формат между API-слоем и БД)."""

    id: str
    type: str
    event_at: datetime  # UTC
    comment: str
    created_at: datetime  # UTC


class EventRepository(Protocol):
    """Contract between the HTTP layer and event storage."""

    def list_events(
        self,
        *,
        mode: Optional[ListMode] = None,
        event_type: Optional[str] = None,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
    ) -> list[EventRecord]:
        """Вернуть события с фильтрацией и сортировкой на стороне БД.

        Требования к реализации в БД (по ТЗ):
        - mode == "upcoming": event_at >= NOW(), ORDER BY event_at ASC (ближайшие сверху)
        - mode == "past":     event_at <  NOW(), ORDER BY event_at DESC (свежие сверху)
        - event_type:         type = :event_type (если передан)
        - date_from:          event_at >= :date_from (включительно, UTC)
        - date_to:            event_at <= :date_to (включительно, UTC)
        - Все параметры передаются параметризованно (без конкатенации строк).
        """
        ...

    def get_by_id(self, event_id: str) -> Optional[EventRecord]:
        """Вернуть одно событие по id или None, если оно не найдено."""
        ...

    def create(self, *, type: str, event_at: datetime, comment: str) -> EventRecord:
        """Создать событие; created_at выставляется автоматически в UTC."""
        ...

    def update(
        self,
        event_id: str,
        *,
        type: str,
        event_at: datetime,
        comment: str,
    ) -> Optional[EventRecord]:
        """Обновить событие по id. Вернуть обновлённую запись или None, если не найдено."""
        ...

    def delete(self, event_id: str) -> bool:
        """Удалить событие по id. Вернуть True при успехе, False если записи нет."""
        ...

    def get_current_time(self) -> datetime:
        """Вернуть текущее время хранилища (PostgreSQL NOW() в UTC)."""
        ...


class PostgresEventRepository:
    """PostgreSQL repository; filtering and ordering stay inside SQL."""

    @staticmethod
    def _record(row: tuple[object, ...]) -> EventRecord:
        event_id, event_type, event_at, comment, created_at = row
        return EventRecord(
            id=str(event_id),
            type=str(event_type),
            event_at=cast(datetime, event_at),
            comment=str(comment),
            created_at=cast(datetime, created_at),
        )

    def list_events(
        self,
        *,
        mode: Optional[ListMode] = None,
        event_type: Optional[str] = None,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
    ) -> list[EventRecord]:
        conditions: list[str] = []
        params: list[object] = []

        if mode == "upcoming":
            conditions.append("event_at >= NOW()")
        elif mode == "past":
            conditions.append("event_at < NOW()")
        if event_type is not None:
            conditions.append("type = %s")
            params.append(event_type)
        if date_from is not None:
            conditions.append("event_at >= %s")
            params.append(date_from)
        if date_to is not None:
            conditions.append("event_at <= %s")
            params.append(date_to)

        where_clause = f" WHERE {' AND '.join(conditions)}" if conditions else ""
        order = "DESC" if mode == "past" else "ASC"
        query = f"SELECT {_SELECT_COLUMNS} FROM events{where_clause} ORDER BY event_at {order}"

        with connect() as conn:
            with conn.cursor() as cursor:
                cursor.execute(query, params)
                return [self._record(row) for row in cursor.fetchall()]

    def get_by_id(self, event_id: str) -> Optional[EventRecord]:
        with connect() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    f"SELECT {_SELECT_COLUMNS} FROM events WHERE id = %s",
                    (event_id,),
                )
                row = cursor.fetchone()
        return self._record(row) if row is not None else None

    def create(self, *, type: str, event_at: datetime, comment: str) -> EventRecord:
        with connect() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO events (type, event_at, comment)
                    VALUES (%s, %s, %s)
                    RETURNING id, type, event_at, comment, created_at
                    """,
                    (type, event_at, comment),
                )
                row = cursor.fetchone()
        return self._record(row)

    def update(
        self,
        event_id: str,
        *,
        type: str,
        event_at: datetime,
        comment: str,
    ) -> Optional[EventRecord]:
        with connect() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    UPDATE events
                    SET type = %s, event_at = %s, comment = %s
                    WHERE id = %s
                    RETURNING id, type, event_at, comment, created_at
                    """,
                    (type, event_at, comment, event_id),
                )
                row = cursor.fetchone()
        return self._record(row) if row is not None else None

    def delete(self, event_id: str) -> bool:
        with connect() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    "DELETE FROM events WHERE id = %s RETURNING id",
                    (event_id,),
                )
                return cursor.fetchone() is not None

    def get_current_time(self) -> datetime:
        with connect() as conn:
            with conn.cursor() as cursor:
                cursor.execute("SELECT NOW()")
                row = cursor.fetchone()
        return cast(datetime, row[0])


class InMemoryEventRepository:
    """In-memory repository for API tests that do not need a database."""

    def __init__(self, *, seed: bool = True) -> None:
        self._events: list[EventRecord] = []
        self._next_id = 1
        if seed:
            self._seed()

    def _seed(self) -> None:
        now = datetime.now(timezone.utc).replace(second=0, microsecond=0)
        initial = [
            ("feeding", now - timedelta(hours=5), "Утренний корм, 80 г", now - timedelta(days=2)),
            ("walk", now - timedelta(hours=2), "Прогулка в парке, 40 минут", now - timedelta(days=1)),
            ("feeding", now + timedelta(hours=3), "Вечерний корм", now - timedelta(hours=6)),
            ("vet", now + timedelta(days=2, hours=1), "Плановый осмотр, взять ветпаспорт", now - timedelta(hours=4)),
        ]
        for event_type, event_at, comment, created_at in initial:
            self._events.append(
                EventRecord(
                    id=str(self._next_id),
                    type=event_type,
                    event_at=event_at,
                    comment=comment,
                    created_at=created_at,
                )
            )
            self._next_id += 1

    def list_events(
        self,
        *,
        mode: Optional[ListMode] = None,
        event_type: Optional[str] = None,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
    ) -> list[EventRecord]:
        now = datetime.now(timezone.utc)
        result = self._events

        if mode == "upcoming":
            result = [e for e in result if e.event_at >= now]
        elif mode == "past":
            result = [e for e in result if e.event_at < now]

        if event_type:
            result = [e for e in result if e.type == event_type]
        if date_from is not None:
            result = [e for e in result if e.event_at >= date_from]
        if date_to is not None:
            result = [e for e in result if e.event_at <= date_to]

        return sorted(result, key=lambda e: e.event_at, reverse=(mode == "past"))

    def get_by_id(self, event_id: str) -> Optional[EventRecord]:
        return next((e for e in self._events if e.id == event_id), None)

    def create(self, *, type: str, event_at: datetime, comment: str) -> EventRecord:
        record = EventRecord(
            id=str(self._next_id),
            type=type,
            event_at=event_at,
            comment=comment,
            created_at=datetime.now(timezone.utc),
        )
        self._next_id += 1
        self._events.append(record)
        return record

    def update(
        self,
        event_id: str,
        *,
        type: str,
        event_at: datetime,
        comment: str,
    ) -> Optional[EventRecord]:
        record = self.get_by_id(event_id)
        if record is None:
            return None
        record.type = type
        record.event_at = event_at
        record.comment = comment
        return record

    def delete(self, event_id: str) -> bool:
        for i, item in enumerate(self._events):
            if item.id == event_id:
                self._events.pop(i)
                return True
        return False

    def get_current_time(self) -> datetime:
        return datetime.now(timezone.utc)


def create_repository() -> EventRepository:
    """Create the production repository; tests can inject the in-memory version."""
    return PostgresEventRepository()
