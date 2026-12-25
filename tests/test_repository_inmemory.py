import unittest
from datetime import datetime, timezone, timedelta

from backend.pet_tracker.storage.repository import InMemoryEventRepository

class InMemoryEventRepositoryTests(unittest.TestCase):
    def setUp(self):
        self.repo = InMemoryEventRepository(seed=False)
        self.now = datetime.now(timezone.utc).replace(microsecond=0)

    def test_create_and_get_by_id(self):
        record = self.repo.create(type="feeding", event_at=self.now, comment="Test")
        self.assertIsNotNone(record.id)
        fetched = self.repo.get_by_id(record.id)
        self.assertEqual(fetched.id, record.id)
        self.assertEqual(fetched.comment, "Test")

    def test_get_by_id_not_found(self):
        self.assertIsNone(self.repo.get_by_id("non-existent-id"))

    def test_update_existing_and_non_existing(self):
        record = self.repo.create(type="walk", event_at=self.now, comment="Old")
        updated = self.repo.update(record.id, type="vet", event_at=self.now + timedelta(hours=1), comment="New")
        self.assertIsNotNone(updated)
        self.assertEqual(updated.type, "vet")
        
        self.assertIsNone(self.repo.update("non-existent", type="feeding", event_at=self.now, comment=""))

    def test_delete_existing_and_non_existing(self):
        record = self.repo.create(type="walk", event_at=self.now, comment="To delete")
        self.assertTrue(self.repo.delete(record.id))
        self.assertIsNone(self.repo.get_by_id(record.id))
        self.assertFalse(self.repo.delete("non-existent-id"))

    def test_list_events_mode_past_and_upcoming(self):
        self.repo.create(type="feeding", event_at=self.now - timedelta(hours=2), comment="past1")
        self.repo.create(type="walk", event_at=self.now - timedelta(hours=1), comment="past2")
        future1 = self.repo.create(type="vet", event_at=self.now + timedelta(hours=1), comment="future1")
        future2 = self.repo.create(type="feeding", event_at=self.now + timedelta(hours=2), comment="future2")
        
        past_events = self.repo.list_events(mode="past")
        self.assertEqual(len(past_events), 2)
        self.assertEqual(past_events[0].comment, "past2") # DESC order

        upcoming_events = self.repo.list_events(mode="upcoming")
        self.assertEqual(len(upcoming_events), 2)
        self.assertEqual(upcoming_events[0].id, future1.id) # ASC order

    def test_list_events_filters(self):
        self.repo.create(type="feeding", event_at=self.now, comment="f1")
        self.repo.create(type="walk", event_at=self.now, comment="w1")
        self.repo.create(type="feeding", event_at=self.now + timedelta(days=2), comment="f2")
        
        events = self.repo.list_events(event_type="feeding")
        self.assertEqual(len(events), 2)
        
        date_from = self.now - timedelta(hours=1)
        date_to = self.now + timedelta(hours=1)
        events = self.repo.list_events(event_type="feeding", date_from=date_from, date_to=date_to)
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0].comment, "f1")