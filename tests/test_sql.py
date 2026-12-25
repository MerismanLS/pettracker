import unittest
from datetime import datetime, timezone
from unittest.mock import patch

from backend.pet_tracker.storage.repository import PostgresEventRepository

class PostgresEventRepositoryMockedTests(unittest.TestCase):
    def setUp(self):
        self.repo = PostgresEventRepository()
        self.connect_patcher = patch("backend.pet_tracker.storage.repository.connect")
        self.mock_connect = self.connect_patcher.start()
        self.addCleanup(self.connect_patcher.stop)
        
        self.mock_conn = self.mock_connect.return_value.__enter__.return_value
        self.mock_cursor = self.mock_conn.cursor.return_value.__enter__.return_value

    def test_create_returns_record(self):
        now = datetime.now(timezone.utc)
        self.mock_cursor.fetchone.return_value = ("1", "feeding", now, "comment", now)
        
        record = self.repo.create(type="feeding", event_at=now, comment="comment")
        self.assertEqual(record.id, "1")
        query = self.mock_cursor.execute.call_args[0][0]
        self.assertIn("INSERT INTO events", query)
        self.assertIn("RETURNING", query)

    def test_update_returns_none_if_not_found(self):
        now = datetime.now(timezone.utc)
        self.mock_cursor.fetchone.return_value = None
        record = self.repo.update("non-existent", type="feeding", event_at=now, comment="comment")
        self.assertIsNone(record)

    def test_delete_returns_false_if_not_found(self):
        self.mock_cursor.fetchone.return_value = None
        result = self.repo.delete("non-existent")
        self.assertFalse(result)

    def test_get_current_time_returns_datetime(self):
        now = datetime.now(timezone.utc)
        self.mock_cursor.fetchone.return_value = (now,)
        result = self.repo.get_current_time()
        self.assertEqual(result, now)
        self.mock_cursor.execute.assert_called_once_with("SELECT NOW()")

    def test_list_events_sql_injection_protection(self):
        self.mock_cursor.fetchall.return_value = []
        malicious_type = "walk'; DROP TABLE events; --"
        
        self.repo.list_events(event_type=malicious_type)
        
        query, params = self.mock_cursor.execute.call_args.args
        self.assertIn("type = %s", query)
        self.assertNotIn(malicious_type, query) # Значение не должно попасть в сам SQL-текст
        self.assertEqual(params, [malicious_type]) # Оно должно быть только в параметрах