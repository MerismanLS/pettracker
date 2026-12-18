"""Create/update 41 representative events without deleting user-created rows."""

import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .storage.database import connect

EVENT_TYPES = ("feeding", "walk", "vet")
COMMENTS = {
    "feeding": ("Сухой корм, 120 г", "Влажный корм и витамины", "Поел с аппетитом", ""),
    "walk": ("Прогулка в парке, 40 минут", "Короткий выгул во дворе", "Играли с мячом", ""),
    "vet": ("Плановая вакцинация", "Осмотр у терапевта", "Взять ветпаспорт", ""),
}


def run_seed() -> int:
    schema_sql = (Path(__file__).resolve().parent / "schema.sql").read_text(encoding="utf-8")
    now = datetime.now(timezone.utc).replace(microsecond=0)
    randomizer = random.Random(42)
    records: list[tuple[str, str, datetime, str]] = [
        ("seed-boundary", "feeding", now + timedelta(seconds=30), "Событие около границы «сейчас»")
    ]

    for i in range(20):
        event_type = EVENT_TYPES[i % len(EVENT_TYPES)]
        if i == 0:
            event_at = now - timedelta(hours=2)
        else:
            event_at = now - timedelta(
                days=randomizer.randint(0, 14),
                hours=randomizer.randint(0, 23),
                minutes=randomizer.randint(0, 59),
                seconds=60,
            )
        comment = randomizer.choice(COMMENTS[event_type])
        records.append((f"seed-past-{i + 1:02d}", event_type, event_at, comment))

    for i in range(20):
        event_type = EVENT_TYPES[i % len(EVENT_TYPES)]
        if i == 0:
            event_at = now + timedelta(hours=2)
        else:
            event_at = now + timedelta(
                days=randomizer.randint(0, 14),
                hours=randomizer.randint(0, 23),
                minutes=randomizer.randint(0, 59),
                seconds=60,
            )
        comment = randomizer.choice(COMMENTS[event_type])
        records.append((f"seed-future-{i + 1:02d}", event_type, event_at, comment))

    with connect() as conn:
        with conn.cursor() as cursor:
            cursor.execute(schema_sql)
            cursor.executemany(
                """
                INSERT INTO events (id, type, event_at, comment)
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (id) DO UPDATE
                SET type = EXCLUDED.type,
                    event_at = EXCLUDED.event_at,
                    comment = EXCLUDED.comment
                """,
                records,
            )

    return len(records)


if __name__ == "__main__":
    print(f"Добавлено или обновлено событий: {run_seed()}.")
