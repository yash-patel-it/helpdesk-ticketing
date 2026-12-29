"""Tests for SLA due-date calculation and breach/at-risk detection."""

import unittest
from datetime import datetime, timedelta, timezone

from helpdesk import sla

CREATED = datetime(2026, 1, 5, 9, 0, tzinfo=timezone.utc)  # a Monday 09:00


class TestDueCalculation(unittest.TestCase):
    def test_each_priority_target(self):
        expected = {"Critical": 4, "High": 8, "Medium": 24, "Low": 72}
        for priority, hours in expected.items():
            with self.subTest(priority=priority):
                self.assertEqual(
                    sla.due_at(priority, CREATED),
                    CREATED + timedelta(hours=hours),
                )

    def test_due_crosses_midnight_and_weekend_naively(self):
        # Business-naive: Friday 22:00 + 24h = Saturday 22:00.
        friday = datetime(2026, 1, 9, 22, 0, tzinfo=timezone.utc)
        self.assertEqual(
            sla.due_at("Medium", friday),
            datetime(2026, 1, 10, 22, 0, tzinfo=timezone.utc),
        )

    def test_unknown_priority_raises(self):
        with self.assertRaises(ValueError):
            sla.due_at("Urgent", CREATED)


class TestBreachDetection(unittest.TestCase):
    def setUp(self):
        self.due = sla.due_at("High", CREATED)  # CREATED + 8h

    def test_not_breached_before_due(self):
        self.assertFalse(
            sla.is_breached(self.due, "In Progress",
                            now=CREATED + timedelta(hours=7))
        )

    def test_breached_after_due(self):
        self.assertTrue(
            sla.is_breached(self.due, "In Progress",
                            now=CREATED + timedelta(hours=8, minutes=1))
        )

    def test_resolved_and_closed_never_breach(self):
        late = CREATED + timedelta(days=30)
        for status in ("Resolved", "Closed"):
            with self.subTest(status=status):
                self.assertFalse(sla.is_breached(self.due, status, now=late))
                self.assertEqual(
                    sla.sla_state(self.due, status, "High", now=late), "met"
                )

    def test_at_risk_within_last_quarter_of_window(self):
        # High = 8h window; at-risk threshold is 2h remaining.
        self.assertTrue(
            sla.is_at_risk(self.due, "New", "High",
                           now=CREATED + timedelta(hours=6, minutes=30))
        )
        self.assertFalse(
            sla.is_at_risk(self.due, "New", "High",
                           now=CREATED + timedelta(hours=2))
        )

    def test_breached_is_not_also_at_risk(self):
        late = CREATED + timedelta(hours=9)
        self.assertFalse(sla.is_at_risk(self.due, "New", "High", now=late))
        self.assertEqual(
            sla.sla_state(self.due, "New", "High", now=late), "breached"
        )

    def test_on_track_state(self):
        self.assertEqual(
            sla.sla_state(self.due, "New", "High",
                          now=CREATED + timedelta(hours=1)),
            "on-track",
        )


if __name__ == "__main__":
    unittest.main()
