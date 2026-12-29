"""SLA (service-level agreement) rules for tickets.

SLA targets are deliberately simple and *business-naive*: they are plain
wall-clock hours from ticket creation, with no business-hours calendar,
weekends, or holidays taken into account. That keeps the lab project easy
to reason about and test; a production service desk would layer a
business-hours calendar on top of the same due-date calculation.

Targets:
    Critical ->  4 hours
    High     ->  8 hours
    Medium   -> 24 hours
    Low      -> 72 hours
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

PRIORITIES = ("Low", "Medium", "High", "Critical")

PRIORITY_SLA_HOURS = {
    "Critical": 4,
    "High": 8,
    "Medium": 24,
    "Low": 72,
}

# Statuses in which the SLA clock is considered stopped / met.
CLOSED_STATUSES = ("Resolved", "Closed")


def utcnow() -> datetime:
    """Return the current time as a timezone-aware UTC datetime."""
    return datetime.now(timezone.utc)


def parse_ts(value):
    """Parse an ISO-8601 timestamp string (or pass a datetime through).

    Returns ``None`` for empty input. Naive timestamps are assumed UTC.
    """
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        dt = value
    else:
        dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def format_ts(dt) -> str:
    """Format a datetime as an ISO-8601 UTC string for storage."""
    dt = parse_ts(dt)
    return dt.astimezone(timezone.utc).isoformat(timespec="seconds")


def sla_hours(priority: str) -> int:
    """Return the SLA target in hours for ``priority`` (raises ValueError)."""
    try:
        return PRIORITY_SLA_HOURS[priority]
    except KeyError:
        raise ValueError(f"Unknown priority: {priority!r}") from None


def due_at(priority: str, created_at) -> datetime:
    """Calculate the SLA due datetime for a ticket.

    ``due = created_at + SLA hours for the priority`` (wall-clock hours).
    """
    created = parse_ts(created_at)
    if created is None:
        raise ValueError("created_at is required")
    return created + timedelta(hours=sla_hours(priority))


def is_breached(due, status: str, now=None) -> bool:
    """True if an open ticket is past its SLA due time."""
    if status in CLOSED_STATUSES:
        return False
    due_dt = parse_ts(due)
    if due_dt is None:
        return False
    return (parse_ts(now) or utcnow()) > due_dt


def is_at_risk(due, status: str, priority: str, now=None) -> bool:
    """True if an open, not-yet-breached ticket is close to its deadline.

    A ticket is at risk when the remaining time is at most 25% of its SLA
    window (with a one-hour floor, so Low tickets warn within 18 hours and
    Critical tickets within 1 hour of breaching).
    """
    if status in CLOSED_STATUSES:
        return False
    due_dt = parse_ts(due)
    if due_dt is None:
        return False
    current = parse_ts(now) or utcnow()
    if current > due_dt:
        return False  # already breached, not merely at risk
    remaining = due_dt - current
    threshold = timedelta(hours=max(1.0, sla_hours(priority) * 0.25))
    return remaining <= threshold


def sla_state(due, status: str, priority: str, now=None) -> str:
    """Classify a ticket's SLA state.

    Returns one of ``"met"`` (resolved/closed), ``"breached"``,
    ``"at-risk"``, or ``"on-track"``.
    """
    if status in CLOSED_STATUSES:
        return "met"
    if is_breached(due, status, now=now):
        return "breached"
    if is_at_risk(due, status, priority, now=now):
        return "at-risk"
    return "on-track"
