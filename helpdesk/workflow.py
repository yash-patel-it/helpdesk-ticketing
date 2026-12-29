"""Ticket status workflow and shared vocabularies.

The workflow mirrors a typical Tier 1 service desk:

    New -> In Progress -> Waiting -> Resolved -> Closed
              ^    |          |           |
              +----+----------+           +-> In Progress (reopened)

``Closed`` tickets may be reopened to ``In Progress`` (for example when a
requester reports the issue came back). Direct jumps that skip triage —
such as ``New -> Resolved`` — are rejected so work is always picked up
before it is marked done.
"""

from __future__ import annotations

STATUSES = ("New", "In Progress", "Waiting", "Resolved", "Closed")

CATEGORIES = ("Network", "Hardware", "Software", "Account", "Printer", "Other")

# Allowed next statuses for each current status.
TRANSITIONS = {
    "New": ("In Progress", "Waiting", "Closed"),
    "In Progress": ("Waiting", "Resolved", "Closed"),
    "Waiting": ("In Progress", "Resolved", "Closed"),
    "Resolved": ("Closed", "In Progress"),
    "Closed": ("In Progress",),
}


class InvalidTransition(ValueError):
    """Raised when a status change is not allowed by the workflow."""


def allowed_transitions(status: str) -> tuple:
    """Return the statuses reachable from ``status``."""
    if status not in TRANSITIONS:
        raise ValueError(f"Unknown status: {status!r}")
    return TRANSITIONS[status]


def can_transition(current: str, target: str) -> bool:
    """True if moving ``current -> target`` is allowed.

    Staying in the same status is always allowed (it is a no-op, e.g.
    saving an edit form without changing the status).
    """
    if current == target:
        return current in TRANSITIONS
    return target in TRANSITIONS.get(current, ())


def validate_transition(current: str, target: str) -> None:
    """Raise :class:`InvalidTransition` if the move is not allowed."""
    if target not in STATUSES:
        raise ValueError(f"Unknown status: {target!r}")
    if not can_transition(current, target):
        allowed = ", ".join(allowed_transitions(current)) or "none"
        raise InvalidTransition(
            f"Cannot move ticket from {current!r} to {target!r}. "
            f"Allowed next statuses: {allowed}."
        )
