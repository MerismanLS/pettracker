import unittest
from datetime import datetime, timezone
from pydantic import ValidationError

from backend.pet_tracker.api.app import (
    parse_iso_datetime,
    format_utc_iso,
    EventIn,
    COMMENT_LIMIT,
)

class ValidationUtilsTests(unittest.TestCase):
    def test_parse_iso_datetime_valid_formats(self):
        dt = parse_iso_datetime("2026-12-25T10:00:00Z")
        self.assertEqual(dt.tzinfo, timezone.utc)
        self.assertEqual(dt.hour, 10)

        dt = parse_iso_datetime("2026-12-25T13:00:00+03:00")
        self.assertEqual(dt.tzinfo, timezone.utc)
        self.assertEqual(dt.hour, 10)

        dt = parse_iso_datetime("2026-12-25T10:00:00.123Z")
        self.assertEqual(dt.microsecond, 123000)

    def test_parse_iso_datetime_invalid_formats(self):
        invalid_dates = [
            "1700000000", "2026-12-25", "not-a-date", "2026-13-01T10:00:00Z", 12345, None
        ]
        for date_val in invalid_dates:
            with self.subTest(date=date_val):
                with self.assertRaises(ValueError):
                    parse_iso_datetime(date_val)

    def test_format_utc_iso(self):
        dt = datetime(2026, 12, 25, 10, 30, 15, 123456, tzinfo=timezone.utc)
        self.assertEqual(format_utc_iso(dt), "2026-12-25T10:30:15.123Z")

class EventInModelTests(unittest.TestCase):
    def test_valid_event_in(self):
        event = EventIn(type="feeding", eventAt="2026-12-25T10:00:00Z", comment="Test")
        self.assertEqual(event.type, "feeding")
        self.assertIsInstance(event.eventAt, datetime)

    def test_default_comment(self):
        event = EventIn(type="walk", eventAt="2026-12-25T10:00:00Z")
        self.assertEqual(event.comment, "")

    def test_comment_too_long(self):
        with self.assertRaises(ValidationError) as cm:
            EventIn(type="vet", eventAt="2026-12-25T10:00:00Z", comment="a" * (COMMENT_LIMIT + 1))
        self.assertIn("comment", str(cm.exception))

    def test_comment_with_null_byte(self):
        with self.assertRaises(ValidationError) as cm:
            EventIn(type="vet", eventAt="2026-12-25T10:00:00Z", comment="bad\x00comment")
        self.assertIn("comment", str(cm.exception))

    def test_invalid_event_type(self):
        with self.assertRaises(ValidationError) as cm:
            EventIn(type="sleep", eventAt="2026-12-25T10:00:00Z")
        self.assertIn("type", str(cm.exception))