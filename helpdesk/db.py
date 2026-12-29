"""SQLite data layer for tickets.

All persistence goes through this module so the HTTP handlers stay thin
and the CRUD / stats logic can be unit-tested against a temporary
database file (or ``:memory:``) without starting a server.
"""

from __future__ import annotations

import sqlite3

from . import sla
from .sla import PRIORITIES, format_ts, parse_ts, utcnow
from .workflow import CATEGORIES, STATUSES, validate_transition

SCHEMA = """
CREATE TABLE IF NOT EXISTS tickets (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    title       TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    requester   TEXT NOT NULL,
    assignee    TEXT NOT NULL DEFAULT 'Unassigned',
    category    TEXT NOT NULL DEFAULT 'Other',
    priority    TEXT NOT NULL DEFAULT 'Medium',
    status      TEXT NOT NULL DEFAULT 'New',
    created_at  TEXT NOT NULL,
    updated_at  TEXT NOT NULL,
    due_at      TEXT NOT NULL,
    resolved_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_tickets_status   ON tickets(status);
CREATE INDEX IF NOT EXISTS idx_tickets_priority ON tickets(priority);
CREATE INDEX IF NOT EXISTS idx_tickets_category ON tickets(category);
"""

EDITABLE_FIELDS = (
    "title",
    "description",
    "requester",
    "assignee",
    "category",
    "priority",
    "status",
)


def connect(db_path: str = "helpdesk.db") -> sqlite3.Connection:
    """Open a SQLite connection with row access by column name."""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(conn: sqlite3.Connection) -> None:
    """Create tables/indexes if they do not already exist."""
    conn.executescript(SCHEMA)
    conn.commit()


def _validate_fields(data: dict, *, partial: bool = False) -> dict:
    """Validate and normalise ticket fields, raising ValueError on bad input."""
    cleaned = {}
    for field in EDITABLE_FIELDS:
        if field not in data or data[field] is None:
            if not partial and field in ("title", "requester"):
                raise ValueError(f"{field} is required")
            continue
        value = str(data[field]).strip()
        cleaned[field] = value

    if not partial or "title" in cleaned:
        if not cleaned.get("title"):
            raise ValueError("title is required")
    if not partial or "requester" in cleaned:
        if not cleaned.get("requester"):
            raise ValueError("requester is required")
    if "category" in cleaned and cleaned["category"] not in CATEGORIES:
        raise ValueError(
            f"category must be one of: {', '.join(CATEGORIES)}"
        )
    if "priority" in cleaned and cleaned["priority"] not in PRIORITIES:
        raise ValueError(f"priority must be one of: {', '.join(PRIORITIES)}")
    if "status" in cleaned and cleaned["status"] not in STATUSES:
        raise ValueError(f"status must be one of: {', '.join(STATUSES)}")
    if "assignee" in cleaned and not cleaned["assignee"]:
        cleaned["assignee"] = "Unassigned"
    return cleaned


def row_to_dict(row) -> dict:
    """Convert a sqlite3.Row to a plain dict with an SLA state attached."""
    ticket = dict(row)
    ticket["sla_state"] = sla.sla_state(
        ticket["due_at"], ticket["status"], ticket["priority"]
    )
    return ticket


def create_ticket(conn, data: dict, now=None) -> int:
    """Create a ticket and return its new id.

    New tickets always start in ``New`` status unless a valid initial
    status is supplied (used by the demo seed data). The SLA due time is
    calculated from the creation time and priority.
    """
    cleaned = _validate_fields(data)
    created = parse_ts(now) or utcnow()
    priority = cleaned.get("priority", "Medium")
    status = cleaned.get("status", "New")
    resolved_at = format_ts(created) if status in ("Resolved", "Closed") else None
    cursor = conn.execute(
        """
        INSERT INTO tickets
            (title, description, requester, assignee, category, priority,
             status, created_at, updated_at, due_at, resolved_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            cleaned["title"],
            cleaned.get("description", ""),
            cleaned["requester"],
            cleaned.get("assignee") or "Unassigned",
            cleaned.get("category", "Other"),
            priority,
            status,
            format_ts(created),
            format_ts(created),
            format_ts(sla.due_at(priority, created)),
            resolved_at,
        ),
    )
    conn.commit()
    return cursor.lastrowid


def get_ticket(conn, ticket_id: int):
    """Return one ticket as a dict, or ``None`` if it does not exist."""
    row = conn.execute(
        "SELECT * FROM tickets WHERE id = ?", (ticket_id,)
    ).fetchone()
    return row_to_dict(row) if row else None


def list_tickets(conn, q="", status="", priority="", category="") -> list:
    """List tickets, newest first, with optional search and filters.

    ``q`` matches title, description, requester, and assignee
    (case-insensitive substring). Empty filters match everything.
    """
    clauses, params = [], []
    if q:
        like = f"%{q.strip()}%"
        clauses.append(
            "(title LIKE ? OR description LIKE ? "
            "OR requester LIKE ? OR assignee LIKE ?)"
        )
        params.extend([like, like, like, like])
    for column, value in (
        ("status", status),
        ("priority", priority),
        ("category", category),
    ):
        if value:
            clauses.append(f"{column} = ?")
            params.append(value)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    rows = conn.execute(
        f"SELECT * FROM tickets {where} ORDER BY created_at DESC, id DESC",
        params,
    ).fetchall()
    return [row_to_dict(row) for row in rows]


def update_ticket(conn, ticket_id: int, data: dict, now=None) -> dict:
    """Update editable fields on a ticket and return the updated ticket.

    Status changes must obey the workflow. Changing priority recalculates
    the SLA due time from the original creation time. Moving to
    Resolved/Closed stamps ``resolved_at``; reopening clears it.
    """
    existing = get_ticket(conn, ticket_id)
    if existing is None:
        raise LookupError(f"Ticket {ticket_id} not found")
    cleaned = _validate_fields(data, partial=True)
    if not cleaned:
        return existing

    current = parse_ts(now) or utcnow()
    new_status = cleaned.get("status", existing["status"])
    if new_status != existing["status"]:
        validate_transition(existing["status"], new_status)

    merged = {**existing, **cleaned}
    due = existing["due_at"]
    if cleaned.get("priority") and cleaned["priority"] != existing["priority"]:
        due = format_ts(
            sla.due_at(cleaned["priority"], parse_ts(existing["created_at"]))
        )

    resolved_at = existing["resolved_at"]
    if new_status in ("Resolved", "Closed") and existing["status"] not in (
        "Resolved",
        "Closed",
    ):
        resolved_at = format_ts(current)
    elif new_status not in ("Resolved", "Closed"):
        resolved_at = None

    conn.execute(
        """
        UPDATE tickets SET title = ?, description = ?, requester = ?,
            assignee = ?, category = ?, priority = ?, status = ?,
            updated_at = ?, due_at = ?, resolved_at = ?
        WHERE id = ?
        """,
        (
            merged["title"],
            merged["description"],
            merged["requester"],
            merged["assignee"] or "Unassigned",
            merged["category"],
            merged["priority"],
            new_status,
            format_ts(current),
            due,
            resolved_at,
            ticket_id,
        ),
    )
    conn.commit()
    return get_ticket(conn, ticket_id)


def change_status(conn, ticket_id: int, target: str, now=None) -> dict:
    """Move a ticket to ``target`` status, enforcing valid transitions."""
    return update_ticket(conn, ticket_id, {"status": target}, now=now)


def delete_ticket(conn, ticket_id: int) -> bool:
    """Delete a ticket; returns True if a row was removed.

    (Not exposed in the UI — service desks keep ticket history — but
    useful for tests and local cleanup.)
    """
    cursor = conn.execute("DELETE FROM tickets WHERE id = ?", (ticket_id,))
    conn.commit()
    return cursor.rowcount > 0


def dashboard_stats(conn, now=None) -> dict:
    """Aggregate counts for the dashboard.

    Returns total, counts by status and priority (every bucket present,
    zero-filled), open/breached/at-risk counts, and the average
    resolution time in hours across resolved/closed tickets
    (``None`` when nothing has been resolved yet).
    """
    current = parse_ts(now) or utcnow()
    rows = conn.execute("SELECT * FROM tickets").fetchall()
    tickets = [dict(row) for row in rows]

    by_status = {status: 0 for status in STATUSES}
    by_priority = {priority: 0 for priority in PRIORITIES}
    breached = at_risk = open_count = 0
    resolution_hours = []

    for ticket in tickets:
        by_status[ticket["status"]] = by_status.get(ticket["status"], 0) + 1
        by_priority[ticket["priority"]] = (
            by_priority.get(ticket["priority"], 0) + 1
        )
        state = sla.sla_state(
            ticket["due_at"], ticket["status"], ticket["priority"], now=current
        )
        if ticket["status"] not in sla.CLOSED_STATUSES:
            open_count += 1
            if state == "breached":
                breached += 1
            elif state == "at-risk":
                at_risk += 1
        if ticket["resolved_at"]:
            created = parse_ts(ticket["created_at"])
            resolved = parse_ts(ticket["resolved_at"])
            if created and resolved and resolved >= created:
                resolution_hours.append(
                    (resolved - created).total_seconds() / 3600.0
                )

    avg_resolution = (
        round(sum(resolution_hours) / len(resolution_hours), 2)
        if resolution_hours
        else None
    )
    return {
        "total": len(tickets),
        "open": open_count,
        "by_status": by_status,
        "by_priority": by_priority,
        "sla_breached": breached,
        "sla_at_risk": at_risk,
        "avg_resolution_hours": avg_resolution,
        "resolved_count": len(resolution_hours),
    }
