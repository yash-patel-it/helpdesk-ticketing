"""CRUD, search/filter, stats, and seed tests against a temp SQLite DB."""

import os
import tempfile
import unittest
from datetime import datetime, timedelta, timezone

from helpdesk import db, seed
from helpdesk.workflow import InvalidTransition

NOW = datetime(2026, 1, 5, 9, 0, tzinfo=timezone.utc)


def sample(**overrides):
    data = {
        "title": "Laptop will not connect to Wi-Fi",
        "description": "Drops every few minutes; wired works.",
        "requester": "Demo User",
        "assignee": "Yash Patel",
        "category": "Network",
        "priority": "High",
    }
    data.update(overrides)
    return data


class TicketDbTestCase(unittest.TestCase):
    def setUp(self):
        fd, self.db_path = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.conn = db.connect(self.db_path)
        db.init_db(self.conn)

    def tearDown(self):
        self.conn.close()
        os.unlink(self.db_path)


class TestCrud(TicketDbTestCase):
    def test_create_sets_defaults_and_sla_due(self):
        ticket_id = db.create_ticket(self.conn, sample(), now=NOW)
        ticket = db.get_ticket(self.conn, ticket_id)
        self.assertEqual(ticket["status"], "New")
        self.assertEqual(ticket["priority"], "High")
        # High priority -> due 8 wall-clock hours after creation.
        self.assertEqual(
            ticket["due_at"], "2026-01-05T17:00:00+00:00"
        )
        self.assertIsNone(ticket["resolved_at"])

    def test_create_requires_title_and_requester(self):
        with self.assertRaises(ValueError):
            db.create_ticket(self.conn, sample(title="  "))
        with self.assertRaises(ValueError):
            db.create_ticket(self.conn, sample(requester=""))

    def test_create_rejects_bad_enums(self):
        for field, value in (("priority", "Urgent"),
                             ("category", "Email"),
                             ("status", "Pending")):
            with self.subTest(field=field):
                with self.assertRaises(ValueError):
                    db.create_ticket(self.conn, sample(**{field: value}))

    def test_get_missing_ticket_returns_none(self):
        self.assertIsNone(db.get_ticket(self.conn, 9999))

    def test_update_fields_and_priority_recalculates_due(self):
        ticket_id = db.create_ticket(self.conn, sample(), now=NOW)
        updated = db.update_ticket(
            self.conn, ticket_id,
            {"title": "Wi-Fi drops on 2nd floor", "priority": "Critical"},
            now=NOW + timedelta(hours=1),
        )
        self.assertEqual(updated["title"], "Wi-Fi drops on 2nd floor")
        # Critical = 4h from original creation, not from the edit.
        self.assertEqual(updated["due_at"], "2026-01-05T13:00:00+00:00")

    def test_status_workflow_and_resolved_stamp(self):
        ticket_id = db.create_ticket(self.conn, sample(), now=NOW)
        with self.assertRaises(InvalidTransition):
            db.change_status(self.conn, ticket_id, "Resolved", now=NOW)
        db.change_status(self.conn, ticket_id, "In Progress", now=NOW)
        resolved = db.change_status(
            self.conn, ticket_id, "Resolved", now=NOW + timedelta(hours=3)
        )
        self.assertEqual(resolved["resolved_at"], "2026-01-05T12:00:00+00:00")
        reopened = db.change_status(
            self.conn, ticket_id, "In Progress", now=NOW + timedelta(hours=4)
        )
        self.assertIsNone(reopened["resolved_at"])

    def test_delete(self):
        ticket_id = db.create_ticket(self.conn, sample(), now=NOW)
        self.assertTrue(db.delete_ticket(self.conn, ticket_id))
        self.assertIsNone(db.get_ticket(self.conn, ticket_id))
        self.assertFalse(db.delete_ticket(self.conn, ticket_id))


class TestSearchFilterStats(TicketDbTestCase):
    def setUp(self):
        super().setUp()
        db.create_ticket(self.conn, sample(), now=NOW)
        db.create_ticket(
            self.conn,
            sample(title="Printer jam", category="Printer",
                   priority="Low", requester="Reception"),
            now=NOW,
        )
        old_id = db.create_ticket(
            self.conn,
            sample(title="Old VPN issue", priority="Critical"),
            now=NOW - timedelta(hours=10),  # Critical 4h SLA -> breached
        )
        db.change_status(self.conn, old_id, "In Progress", now=NOW)

    def test_search_matches_title_and_requester(self):
        self.assertEqual(
            len(db.list_tickets(self.conn, q="printer")), 1)
        self.assertEqual(
            len(db.list_tickets(self.conn, q="Reception")), 1)
        self.assertEqual(len(db.list_tickets(self.conn, q="nope")), 0)

    def test_filters(self):
        self.assertEqual(
            len(db.list_tickets(self.conn, priority="Critical")), 1)
        self.assertEqual(
            len(db.list_tickets(self.conn, category="Network")), 2)
        self.assertEqual(
            len(db.list_tickets(self.conn, status="New")), 2)
        self.assertEqual(
            len(db.list_tickets(self.conn, status="New",
                                category="Printer")), 1)

    def test_dashboard_stats(self):
        stats = db.dashboard_stats(self.conn, now=NOW)
        self.assertEqual(stats["total"], 3)
        self.assertEqual(stats["open"], 3)
        self.assertEqual(stats["by_status"]["New"], 2)
        self.assertEqual(stats["by_priority"]["Critical"], 1)
        self.assertEqual(stats["sla_breached"], 1)
        self.assertIsNone(stats["avg_resolution_hours"])

    def test_avg_resolution(self):
        ticket_id = db.create_ticket(self.conn, sample(), now=NOW)
        db.change_status(self.conn, ticket_id, "In Progress", now=NOW)
        db.change_status(self.conn, ticket_id, "Resolved",
                         now=NOW + timedelta(hours=6))
        stats = db.dashboard_stats(self.conn, now=NOW)
        self.assertEqual(stats["avg_resolution_hours"], 6.0)
        self.assertEqual(stats["resolved_count"], 1)


class TestSeed(TicketDbTestCase):
    def test_seed_inserts_demo_once(self):
        inserted = seed.seed_if_empty(self.conn, now=NOW)
        self.assertGreaterEqual(inserted, 10)
        self.assertEqual(seed.seed_if_empty(self.conn, now=NOW), 0)
        tickets = db.list_tickets(self.conn)
        self.assertTrue(all("[Demo]" in t["title"] for t in tickets))
        stats = db.dashboard_stats(self.conn, now=NOW)
        self.assertEqual(stats["total"], inserted)
        self.assertGreater(stats["sla_breached"], 0)  # demo shows breaches


if __name__ == "__main__":
    unittest.main()
