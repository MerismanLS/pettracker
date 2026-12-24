"""Контрактные тесты REST API и EventRepository (проверки №1–№6 из раздела 9 ТЗ).

Запуск без дополнительных зависимостей:
    python -m unittest discover -s tests -v

Команда БД может прогнать этот же набор тестов со своим репозиторием,
подменив `InMemoryEventRepository(seed=False)` в `setUp`.
"""

import asyncio
import csv
import io
import json
import unittest
from datetime import datetime, timedelta, timezone
from typing import Any
from urllib.parse import urlencode

from backend.pet_tracker.api.app import app, format_utc_iso, get_repository
from backend.pet_tracker.storage.repository import InMemoryEventRepository


def call_asgi_with_headers(
    method: str,
    path: str,
    *,
    query: dict[str, str] | None = None,
    json_body: Any = None,
    raw_body: bytes | None = None,
) -> tuple[int, Any, dict[str, str]]:
    """Минимальный вызов ASGI-приложения без httpx/внешних зависимостей."""
    body = raw_body if raw_body is not None else (
        json.dumps(json_body).encode("utf-8") if json_body is not None else b""
    )
    headers = [(b"accept", b"application/json")]
    if json_body is not None or raw_body is not None:
        headers.append((b"content-type", b"application/json"))

    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": method.upper(),
        "scheme": "http",
        "path": path,
        "raw_path": path.encode("utf-8"),
        "query_string": urlencode(query or {}).encode("utf-8"),
        "headers": headers,
        "client": ("127.0.0.1", 12345),
        "server": ("testserver", 80),
    }

    sent = False
    status_code = 500
    response_headers: dict[str, str] = {}
    chunks: list[bytes] = []

    async def receive() -> dict[str, Any]:
        nonlocal sent
        if not sent:
            sent = True
            return {"type": "http.request", "body": body, "more_body": False}
        return {"type": "http.disconnect"}

    async def send(message: dict[str, Any]) -> None:
        nonlocal status_code
        if message["type"] == "http.response.start":
            status_code = message["status"]
            for k, v in message.get("headers", []):
                response_headers[k.decode("latin-1").lower()] = v.decode("latin-1")
        elif message["type"] == "http.response.body":
            chunks.append(message.get("body", b""))

    asyncio.run(app(scope, receive, send))
    raw_resp = b"".join(chunks)
    if not raw_resp:
        return status_code, None, response_headers
    try:
        return status_code, json.loads(raw_resp.decode("utf-8")), response_headers
    except json.JSONDecodeError:
        return status_code, raw_resp.decode("utf-8"), response_headers


def call_asgi(
    method: str,
    path: str,
    *,
    query: dict[str, str] | None = None,
    json_body: Any = None,
    raw_body: bytes | None = None,
) -> tuple[int, Any]:
    status, data, _ = call_asgi_with_headers(
        method,
        path,
        query=query,
        json_body=json_body,
        raw_body=raw_body,
    )
    return status, data


class PetTrackerApiTests(unittest.TestCase):
    def setUp(self) -> None:
        self.repo = InMemoryEventRepository(seed=False)
        app.dependency_overrides[get_repository] = lambda: self.repo
        self.now = datetime.now(timezone.utc).replace(microsecond=0)

    def tearDown(self) -> None:
        app.dependency_overrides.clear()

    def _create(self, event_type: str, dt: datetime, comment: str = "") -> dict[str, Any]:
        status, data = call_asgi(
            "POST",
            "/api/events",
            json_body={"type": event_type, "eventAt": format_utc_iso(dt), "comment": comment},
        )
        self.assertEqual(status, 201, data)
        return data

    def test_types_endpoint(self) -> None:
        status, data = call_asgi("GET", "/api/types")
        self.assertEqual(status, 200)
        self.assertEqual([t["code"] for t in data], ["feeding", "walk", "vet"])

    def test_empty_lists_return_200(self) -> None:
        for mode in ("upcoming", "past"):
            status, data = call_asgi("GET", "/api/events", query={"mode": mode})
            self.assertEqual(status, 200)
            self.assertEqual(data, [])

    def test_check_1_and_2_schedule_history_split_and_move(self) -> None:
        future_ev = self._create("feeding", self.now + timedelta(hours=2), "Будущее")
        past_ev = self._create("walk", self.now - timedelta(hours=2), "Прошлое")

        _, upcoming = call_asgi("GET", "/api/events", query={"mode": "upcoming"})
        _, past = call_asgi("GET", "/api/events", query={"mode": "past"})
        self.assertEqual([e["id"] for e in upcoming], [future_ev["id"]])
        self.assertEqual([e["id"] for e in past], [past_ev["id"]])

        # Переносим будущее событие в прошлое через PUT
        status, updated = call_asgi(
            "PUT",
            f"/api/events/{future_ev['id']}",
            json_body={
                "type": "feeding",
                "eventAt": format_utc_iso(self.now - timedelta(hours=1)),
                "comment": "Перенесено в прошлое",
            },
        )
        self.assertEqual(status, 200)
        self.assertEqual(updated["comment"], "Перенесено в прошлое")

        _, upcoming_after = call_asgi("GET", "/api/events", query={"mode": "upcoming"})
        _, past_after = call_asgi("GET", "/api/events", query={"mode": "past"})
        self.assertEqual(upcoming_after, [])
        self.assertEqual([e["id"] for e in past_after], [future_ev["id"], past_ev["id"]])

    def test_check_3_sorting_upcoming_asc_past_desc(self) -> None:
        far_future = self._create("vet", self.now + timedelta(days=3))
        near_future = self._create("feeding", self.now + timedelta(hours=1))
        old_past = self._create("walk", self.now - timedelta(days=3))
        recent_past = self._create("feeding", self.now - timedelta(hours=1))

        _, upcoming = call_asgi("GET", "/api/events", query={"mode": "upcoming"})
        _, past = call_asgi("GET", "/api/events", query={"mode": "past"})
        self.assertEqual([e["id"] for e in upcoming], [near_future["id"], far_future["id"]])
        self.assertEqual([e["id"] for e in past], [recent_past["id"], old_past["id"]])

    def test_check_4_filter_by_type_and_inclusive_period(self) -> None:
        t1 = self.now - timedelta(days=5)
        t2 = self.now - timedelta(days=3)
        t3 = self.now - timedelta(days=1)

        self._create("walk", t1, "Слишком рано")
        in_range_walk = self._create("walk", t2, "Нужная прогулка")
        self._create("feeding", t2, "Не тот тип")
        edge_walk = self._create("walk", t3, "Ровно на верхней границе")

        status, filtered = call_asgi(
            "GET",
            "/api/events",
            query={
                "mode": "past",
                "type": "walk",
                "from": format_utc_iso(t2),
                "to": format_utc_iso(t3),
            },
        )
        self.assertEqual(status, 200)
        self.assertEqual([e["id"] for e in filtered], [edge_walk["id"], in_range_walk["id"]])

    def test_check_5_comment_validation_and_empty_allowed(self) -> None:
        created = self._create("feeding", self.now + timedelta(hours=1), "")
        self.assertEqual(created["comment"], "")

        status, err = call_asgi(
            "POST",
            "/api/events",
            json_body={
                "type": "feeding",
                "eventAt": format_utc_iso(self.now + timedelta(hours=1)),
                "comment": "а" * 501,
            },
        )
        self.assertEqual(status, 400)
        self.assertEqual(err["error"], "validation_error")
        self.assertEqual([f["field"] for f in err["fields"]], ["comment"])

    def test_check_6_delete_and_404(self) -> None:
        ev = self._create("vet", self.now + timedelta(days=1), "Прививка")

        status, body = call_asgi("DELETE", f"/api/events/{ev['id']}")
        self.assertEqual(status, 204)
        self.assertIsNone(body)

        for method in ("GET", "DELETE"):
            st, err = call_asgi(method, f"/api/events/{ev['id']}")
            self.assertEqual(st, 404)
            self.assertEqual(err["error"], "not_found")

    def test_invalid_payloads_never_return_500(self) -> None:
        # Не-объект JSON
        status, err = call_asgi("POST", "/api/events", json_body=["not", "an", "object"])
        self.assertEqual(status, 400)
        self.assertEqual(err["error"], "validation_error")

        # Битый JSON
        status, err = call_asgi("POST", "/api/events", raw_body=b"{broken json")
        self.assertEqual(status, 400)
        self.assertEqual(err["error"], "validation_error")

        # Невалидный тип, дата и тип комментария
        status, err = call_asgi(
            "POST",
            "/api/events",
            json_body={"type": "sleep", "eventAt": "not-a-date", "comment": 123},
        )
        self.assertEqual(status, 400)
        fields = {f["field"] for f in err["fields"]}
        self.assertEqual(fields, {"type", "eventAt", "comment"})

        # Число вместо строки даты отклоняется
        status, err = call_asgi(
            "POST",
            "/api/events",
            json_body={"type": "walk", "eventAt": 1700000000, "comment": ""},
        )
        self.assertEqual(status, 400)
        self.assertEqual([f["field"] for f in err["fields"]], ["eventAt"])

        # Ошибка параметра to указывает именно поле to
        status, err = call_asgi("GET", "/api/events", query={"to": "bad-date"})
        self.assertEqual(status, 400)
        self.assertEqual([f["field"] for f in err["fields"]], ["to"])

    def test_unknown_type_filter_is_rejected(self) -> None:
        status, err = call_asgi("GET", "/api/events", query={"type": "sleep"})
        self.assertEqual(status, 400)
        self.assertEqual(err["error"], "validation_error")
        self.assertEqual([field["field"] for field in err["fields"]], ["type"])

    def test_timezone_offset_normalized_to_utc(self) -> None:
        status, data = call_asgi(
            "POST",
            "/api/events",
            json_body={"type": "walk", "eventAt": "2027-01-10T15:30:00+03:00", "comment": "МСК"},
        )
        self.assertEqual(status, 201)
        self.assertEqual(data["eventAt"], "2027-01-10T12:30:00.000Z")
        self.assertTrue(data["createdAt"].endswith("Z"))

    def test_export_csv_with_filters_and_escaping(self) -> None:
        ev = self._create("walk", self.now - timedelta(hours=2), 'Парк, "центральный" вход')
        self._create("feeding", self.now - timedelta(hours=1), "Не должно попасть в фильтр")
        self._create("walk", self.now + timedelta(hours=2), "Будущее")

        status, text = call_asgi("GET", "/api/events/export", query={"mode": "past", "type": "walk"})
        self.assertEqual(status, 200)
        self.assertTrue(text.startswith("\ufeff"))

        rows = list(csv.reader(io.StringIO(text.lstrip("\ufeff"))))
        self.assertEqual(rows[0], ["ID", "Тип", "Дата и время (UTC)", "Комментарий", "Создано (UTC)"])
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[1][0], ev["id"])
        self.assertEqual(rows[1][1], "Прогулка")
        self.assertEqual(rows[1][3], 'Парк, "центральный" вход')

    def test_numeric_timestamp_strings_and_date_only_are_rejected(self) -> None:
        for bad_date in ("1700000000", "1700000000.5", "2026-12-24", "2026-02-30T12:00:00Z"):
            status, err = call_asgi(
                "POST",
                "/api/events",
                json_body={"type": "walk", "eventAt": bad_date, "comment": ""},
            )
            self.assertEqual(status, 400, bad_date)
            self.assertEqual(err["error"], "validation_error")
            self.assertEqual([f["field"] for f in err["fields"]], ["eventAt"])

        status, err = call_asgi("GET", "/api/events", query={"from": "1700000000"})
        self.assertEqual(status, 400)
        self.assertEqual([f["field"] for f in err["fields"]], ["from"])

        status, err = call_asgi("GET", "/api/events/export", query={"to": "1700000000"})
        self.assertEqual(status, 400)
        self.assertEqual([f["field"] for f in err["fields"]], ["to"])

    def test_extreme_dates_and_nul_bytes_return_400_not_500(self) -> None:
        for edge_date in ("9999-12-31T23:00:00-05:00", "0001-01-01T00:00:00+05:00"):
            status, err = call_asgi(
                "POST",
                "/api/events",
                json_body={"type": "walk", "eventAt": edge_date, "comment": ""},
            )
            self.assertEqual(status, 400, edge_date)
            self.assertEqual(err["error"], "validation_error")
            self.assertEqual([f["field"] for f in err["fields"]], ["eventAt"])

        status, err = call_asgi("GET", "/api/events", query={"from": "9999-12-31T23:00:00-05:00"})
        self.assertEqual(status, 400)
        self.assertEqual([f["field"] for f in err["fields"]], ["from"])

        status, err = call_asgi(
            "POST",
            "/api/events",
            json_body={"type": "walk", "eventAt": "2027-01-10T12:30:00Z", "comment": "bad\x00comment"},
        )
        self.assertEqual(status, 400)
        self.assertEqual([f["field"] for f in err["fields"]], ["comment"])

        status, err = call_asgi("GET", "/api/events/bad\x00id")
        self.assertEqual(status, 400)
        self.assertEqual(err["error"], "validation_error")

    def test_server_time_header_returned_for_clock_sync(self) -> None:
        status, _, headers = call_asgi_with_headers("GET", "/api/events", query={"mode": "upcoming"})
        self.assertEqual(status, 200)
        self.assertIn("x-server-time", headers)
        self.assertTrue(headers["x-server-time"].endswith("Z"))

        status, ev, headers = call_asgi_with_headers(
            "POST",
            "/api/events",
            json_body={"type": "feeding", "eventAt": "2027-01-10T12:30:45.123Z", "comment": "До правки"},
        )
        self.assertEqual(status, 201)
        self.assertIn("x-server-time", headers)

        # Редактирование комментария с сохранением исходного eventAt не меняет секунды/миллисекунды
        status, updated, headers = call_asgi_with_headers(
            "PUT",
            f"/api/events/{ev['id']}",
            json_body={"type": ev["type"], "eventAt": ev["eventAt"], "comment": "После правки"},
        )
        self.assertEqual(status, 200)
        self.assertEqual(updated["eventAt"], "2027-01-10T12:30:45.123Z")
        self.assertEqual(updated["comment"], "После правки")
        self.assertIn("x-server-time", headers)


if __name__ == "__main__":
    unittest.main()
