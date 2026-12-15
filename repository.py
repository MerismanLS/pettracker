"""Слой доступа к данным (Repository / DAL) для ПитомецТрекер.

Этот файл задаёт контракт между HTTP/API-слоем (`main.py`) и базой данных.

Как подключить Postgres или MongoDB:
1. Создайте класс (например, `PostgresEventRepository` или `MongoEventRepository`),
   реализующий 5 методов протокола `EventRepository`.
2. Верните экземпляр этого класса из функции `create_repository()` ниже.
3. Все фильтрации (`mode`, `event_type`, `date_from`, `date_to`) и сортировка
   должны выполняться запросом в БД (параметризованные WHERE + ORDER BY),
   а не в Python-коде.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Literal, Optional, Protocol

ListMode = Literal["upcoming", "past"]


@dataclass
class EventRecord:
    """Доменная запись события (внутренний формат между API-слоем и БД)."""

    id: str
    type: str
    event_at: datetime  # UTC
    comment: str
    created_at: datetime  # UTC


class EventRepository(Protocol):
    """Контракт репозитория событий для подключения любой БД (Postgres / MongoDB)."""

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


class InMemoryEventRepository:
    """Временная заглушка в памяти для разработки фронтенда и API без поднятой БД."""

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


def create_repository() -> EventRepository:
    """Точка подключения БД: замените реализацию здесь при интеграции с Postgres/MongoDB."""
    return InMemoryEventRepository()
