"""Demo seed data.

On first run (empty tickets table) the app inserts a set of clearly
labelled *demo* tickets so the dashboard, filters, and SLA states have
something realistic to show. These are invented lab examples — they do
not come from any real workplace or deployment. Delete ``helpdesk.db``
to re-seed, or start with ``--no-seed`` for an empty system.
"""

from __future__ import annotations

from datetime import timedelta

from . import db, sla
from .sla import format_ts, utcnow

# (hours_ago_created, status, priority, category, title, requester,
#  assignee, description, hours_to_resolve_or_None)
_DEMO_TICKETS = [
    (2, "In Progress", "Critical", "Network",
     "[Demo] Office Wi-Fi dropping for whole floor",
     "Demo User — Front Desk", "Yash Patel",
     "Multiple staff report Wi-Fi disconnects every few minutes on the "
     "second floor. Wired connections are stable. Checking AP logs and "
     "channel utilisation.", None),
    (10, "In Progress", "High", "Account",
     "[Demo] New starter cannot sign in to email",
     "Demo User — HR", "Yash Patel",
     "Account created yesterday but sign-in fails with a password error. "
     "Verified the account is enabled; checking licence assignment and "
     "password sync.", None),
    (30, "Waiting", "Medium", "Printer",
     "[Demo] Colour printer jamming on A3 jobs",
     "Demo User — Marketing", "Unassigned",
     "Printer jams only on A3 stock. Waiting on a replacement roller kit "
     "to arrive before the next visit.", None),
    (5, "New", "Medium", "Software",
     "[Demo] Spreadsheet app crashes when opening shared file",
     "Demo User — Finance", "Unassigned",
     "App closes immediately when opening the shared budget file. Other "
     "files open normally. Needs triage: test with a local copy and check "
     "for add-in conflicts.", None),
    (1, "New", "Low", "Hardware",
     "[Demo] Request for a second monitor",
     "Demo User — Sales", "Unassigned",
     "Requesting a second monitor and a DisplayPort cable for a "
     "dual-screen setup. Desk has space; needs manager approval.", None),
    (6.5, "In Progress", "High", "Network",
     "[Demo] VPN disconnects when working from home",
     "Demo User — Remote Staff", "Yash Patel",
     "VPN drops after roughly 20 minutes. Home broadband is stable. "
     "Checking client version, idle timeout, and MTU settings.", None),
    (50, "Resolved", "Medium", "Software",
     "[Demo] Browser update broke internal portal layout",
     "Demo User — Operations", "Yash Patel",
     "Portal rendered incorrectly after a browser update. Cleared cache, "
     "confirmed compatibility settings, and verified the fix with the "
     "requester.", 6),
    (90, "Closed", "Low", "Account",
     "[Demo] Password reset and MFA re-enrolment",
     "Demo User — Warehouse", "Yash Patel",
     "Reset the account password, re-enrolled the authenticator app, and "
     "confirmed a successful sign-in with the requester.", 2),
    (26, "Resolved", "High", "Hardware",
     "[Demo] Laptop will not charge",
     "Demo User — Manager", "Yash Patel",
     "Tested with a known-good charger; fault followed the original "
     "adapter. Issued a replacement and confirmed charging.", 5),
    (8, "Waiting", "Low", "Other",
     "[Demo] Desk phone voicemail PIN reset",
     "Demo User — Reception", "Unassigned",
     "Waiting for the requester to confirm a convenient time to reset "
     "the voicemail PIN together.", None),
    (70, "Closed", "Medium", "Network",
     "[Demo] Slow file-share access in branch office",
     "Demo User — Branch Office", "Yash Patel",
     "Traced slowness to a duplex mismatch on a switch port. Corrected "
     "the port settings and confirmed transfer speeds recovered.", 20),
    (0.5, "New", "Critical", "Software",
     "[Demo] Point-of-sale terminal not syncing",
     "Demo User — Retail Desk", "Unassigned",
     "Terminal shows a sync error and transactions are queuing locally. "
     "Needs immediate triage: check network link, service status, and "
     "last successful sync time.", None),
]


def seed_if_empty(conn, now=None) -> int:
    """Insert demo tickets if the table is empty. Returns rows inserted."""
    count = conn.execute("SELECT COUNT(*) FROM tickets").fetchone()[0]
    if count:
        return 0
    current = now or utcnow()
    inserted = 0
    for (hours_ago, status, priority, category, title, requester,
         assignee, description, resolve_hours) in _DEMO_TICKETS:
        created = current - timedelta(hours=hours_ago)
        ticket_id = db.create_ticket(
            conn,
            {
                "title": title,
                "description": description,
                "requester": requester,
                "assignee": assignee,
                "category": category,
                "priority": priority,
                "status": "New",
            },
            now=created,
        )
        resolved_at = None
        if status in ("Resolved", "Closed") and resolve_hours is not None:
            resolved_at = format_ts(created + timedelta(hours=resolve_hours))
        # Set the demo status/timestamps directly: seed data represents
        # tickets already part-way through their lifecycle, so it does
        # not walk the normal transition path.
        conn.execute(
            "UPDATE tickets SET status = ?, updated_at = ?, "
            "due_at = ?, resolved_at = ? WHERE id = ?",
            (
                status,
                format_ts(current),
                format_ts(sla.due_at(priority, created)),
                resolved_at,
                ticket_id,
            ),
        )
        inserted += 1
    conn.commit()
    return inserted
