"""HTTP routing and request handling (standard library ``http.server``).

Routes
------
GET  /                        dashboard
GET  /tickets                 list + search/filter
GET  /tickets/new             create form
POST /tickets                 create ticket (form)
GET  /tickets/<id>            ticket detail
GET  /tickets/<id>/edit       edit form
POST /tickets/<id>/edit       update ticket (form)
POST /tickets/<id>/status     workflow transition (form)
GET  /api/tickets             JSON list (same filters as /tickets)
POST /api/tickets             create ticket (JSON body)
GET  /api/tickets/<id>        JSON detail
GET  /api/stats               JSON dashboard stats
"""

from __future__ import annotations

import json
import re
from http.server import BaseHTTPRequestHandler
from urllib.parse import parse_qs, urlparse

from . import db, views
from .workflow import InvalidTransition

_TICKET_RE = re.compile(r"^/tickets/(\d+)(?:/(edit|status))?$")
_API_TICKET_RE = re.compile(r"^/api/tickets/(\d+)$")


def make_handler(db_path: str):
    """Build a request-handler class bound to a database path."""

    class HelpdeskHandler(BaseHTTPRequestHandler):
        server_version = "HelpdeskTicketing/1.0"

        # -- plumbing -------------------------------------------------
        def log_message(self, format, *args):  # noqa: A002 - stdlib name
            """Keep console output to one line per request."""
            print(f"{self.address_string()} - {format % args}")

        def _conn(self):
            conn = db.connect(db_path)
            db.init_db(conn)
            return conn

        def _send_html(self, body: str, status: int = 200):
            payload = body.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def _send_json(self, data, status: int = 200):
            payload = json.dumps(data, indent=2).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def _redirect(self, location: str):
            self.send_response(303)
            self.send_header("Location", location)
            self.send_header("Content-Length", "0")
            self.end_headers()

        def _read_body(self) -> bytes:
            length = int(self.headers.get("Content-Length") or 0)
            return self.rfile.read(length) if length else b""

        def _form_data(self) -> dict:
            parsed = parse_qs(self._read_body().decode("utf-8"))
            return {key: values[0] for key, values in parsed.items()}

        def _filters(self, query: dict) -> dict:
            return {
                key: (query.get(key, [""])[0] or "").strip()
                for key in ("q", "status", "priority", "category")
            }

        # -- GET ------------------------------------------------------
        def do_GET(self):
            parsed = urlparse(self.path)
            path = parsed.path.rstrip("/") or "/"
            query = parse_qs(parsed.query)
            conn = self._conn()
            try:
                if path == "/":
                    stats = db.dashboard_stats(conn)
                    recent = db.list_tickets(conn)[:5]
                    self._send_html(views.dashboard(stats, recent))
                elif path == "/tickets":
                    filters = self._filters(query)
                    tickets = db.list_tickets(conn, **filters)
                    self._send_html(views.ticket_list(tickets, filters))
                elif path == "/tickets/new":
                    self._send_html(views.ticket_form())
                elif path == "/api/tickets":
                    filters = self._filters(query)
                    self._send_json({"tickets": db.list_tickets(conn, **filters)})
                elif path == "/api/stats":
                    self._send_json(db.dashboard_stats(conn))
                elif match := _API_TICKET_RE.match(path):
                    ticket = db.get_ticket(conn, int(match.group(1)))
                    if ticket is None:
                        self._send_json({"error": "ticket not found"}, 404)
                    else:
                        self._send_json(ticket)
                elif match := _TICKET_RE.match(path):
                    ticket_id, action = int(match.group(1)), match.group(2)
                    ticket = db.get_ticket(conn, ticket_id)
                    if ticket is None:
                        self._send_html(
                            views.not_found("That ticket does not exist."), 404
                        )
                    elif action == "edit":
                        self._send_html(views.ticket_form(ticket))
                    elif action is None:
                        self._send_html(views.ticket_detail(ticket))
                    else:
                        self._send_html(views.not_found(), 404)
                else:
                    self._send_html(views.not_found(), 404)
            finally:
                conn.close()

        # -- POST -----------------------------------------------------
        def do_POST(self):
            path = urlparse(self.path).path.rstrip("/") or "/"
            conn = self._conn()
            try:
                if path == "/tickets":
                    data = self._form_data()
                    try:
                        ticket_id = db.create_ticket(conn, data)
                    except ValueError as exc:
                        self._send_html(
                            views.ticket_form(data, error=str(exc)), 400
                        )
                        return
                    self._redirect(f"/tickets/{ticket_id}")
                elif path == "/api/tickets":
                    try:
                        data = json.loads(self._read_body() or b"{}")
                        if not isinstance(data, dict):
                            raise ValueError("JSON body must be an object")
                        ticket_id = db.create_ticket(conn, data)
                    except (ValueError, json.JSONDecodeError) as exc:
                        self._send_json({"error": str(exc)}, 400)
                        return
                    self._send_json(db.get_ticket(conn, ticket_id), 201)
                elif match := _TICKET_RE.match(path):
                    ticket_id, action = int(match.group(1)), match.group(2)
                    ticket = db.get_ticket(conn, ticket_id)
                    if ticket is None:
                        self._send_html(
                            views.not_found("That ticket does not exist."), 404
                        )
                        return
                    data = self._form_data()
                    try:
                        if action == "edit":
                            db.update_ticket(conn, ticket_id, data)
                        elif action == "status":
                            db.change_status(
                                conn, ticket_id, data.get("status", "")
                            )
                        else:
                            self._send_html(views.not_found(), 404)
                            return
                    except (ValueError, InvalidTransition) as exc:
                        fresh = db.get_ticket(conn, ticket_id)
                        if action == "edit":
                            merged = {**fresh, **data}
                            self._send_html(
                                views.ticket_form(merged, error=str(exc)), 400
                            )
                        else:
                            self._send_html(
                                views.ticket_detail(fresh, error=str(exc)), 400
                            )
                        return
                    self._redirect(f"/tickets/{ticket_id}")
                else:
                    self._send_html(views.not_found(), 404)
            finally:
                conn.close()

    return HelpdeskHandler
