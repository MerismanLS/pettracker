"""Verify that PostgreSQL filtering stays parameterized and in SQL."""

import unittest
from datetime import datetime, timezone
from unittest.mock import patch

from backend.pet_tracker.storage.repository import PostgresEventRepository


class PostgresEventRepositoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.connect_patcher = patch("backend.pet_tracker.storage.repository.connect")
        self.connect = self.connect_patcher.start()
        self.addCleanup(self.connect_patcher.stop)

        connection = self.connect.return_value.__enter__.return_value
        self.cursor = connection.cursor.return_value.__enter__.return_value
        self.cursor.fetchall.return_value = []

    def test_upcoming_filters_are_sql_predicates_with_bound_values(self) -> None:
        date_from = datetime(2026, 12, 1, tzinfo=timezone.utc)
        date_to = datetime(2026, 12, 31, tzinfo=timezone.utc)
        supplied_type = "walk' OR TRUE --"

        events = PostgresEventRepository().list_events(
            mode="upcoming",
            event_type=supplied_type,
            date_from=date_from,
            date_to=date_to,
        )

        query, params = self.cursor.execute.call_args.args
        self.assertIn("event_at >= NOW()", query)
        self.assertIn("type = %s", query)
        self.assertIn("event_at >= %s", query)
        self.assertIn("event_at <= %s", query)
        self.assertTrue(query.endswith("ORDER BY event_at ASC"))
        self.assertNotIn(supplied_type, query)
        self.assertEqual(params, [supplied_type, date_from, date_to])
        self.assertEqual(events, [])

    def test_past_events_sort_newest_first_in_sql(self) -> None:
        PostgresEventRepository().list_events(mode="past")

        query, params = self.cursor.execute.call_args.args
        self.assertIn("event_at < NOW()", query)
        self.assertTrue(query.endswith("ORDER BY event_at DESC"))
        self.assertEqual(params, [])

    def test_get_current_time_queries_postgres_now(self) -> None:
        expected = datetime(2026, 12, 24, 13, 0, tzinfo=timezone.utc)
        self.cursor.fetchone.return_value = (expected,)

        actual = PostgresEventRepository().get_current_time()

        self.cursor.execute.assert_called_once_with("SELECT NOW()")
        self.assertEqual(actual, expected)


if __name__ == "__main__":
    unittest.main()
