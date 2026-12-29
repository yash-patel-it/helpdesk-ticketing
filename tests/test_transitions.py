"""Tests for the ticket status workflow."""

import unittest

from helpdesk.workflow import (
    InvalidTransition,
    allowed_transitions,
    can_transition,
    validate_transition,
)


class TestTransitions(unittest.TestCase):
    def test_happy_path_lifecycle(self):
        path = ["New", "In Progress", "Waiting", "In Progress",
                "Resolved", "Closed"]
        for current, target in zip(path, path[1:]):
            with self.subTest(move=f"{current} -> {target}"):
                self.assertTrue(can_transition(current, target))
                validate_transition(current, target)  # must not raise

    def test_new_cannot_skip_straight_to_resolved(self):
        self.assertFalse(can_transition("New", "Resolved"))
        with self.assertRaises(InvalidTransition):
            validate_transition("New", "Resolved")

    def test_closed_can_only_reopen(self):
        self.assertEqual(allowed_transitions("Closed"), ("In Progress",))
        for target in ("New", "Waiting", "Resolved"):
            with self.subTest(target=target):
                self.assertFalse(can_transition("Closed", target))

    def test_resolved_can_close_or_reopen(self):
        self.assertTrue(can_transition("Resolved", "Closed"))
        self.assertTrue(can_transition("Resolved", "In Progress"))
        self.assertFalse(can_transition("Resolved", "Waiting"))

    def test_same_status_is_a_noop(self):
        for status in ("New", "In Progress", "Waiting", "Resolved", "Closed"):
            with self.subTest(status=status):
                self.assertTrue(can_transition(status, status))

    def test_unknown_status_rejected(self):
        with self.assertRaises(ValueError):
            validate_transition("New", "Pending")
        with self.assertRaises(ValueError):
            allowed_transitions("Pending")


if __name__ == "__main__":
    unittest.main()
