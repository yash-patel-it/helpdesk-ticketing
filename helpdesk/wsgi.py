"""WSGI adapter for serverless hosting (Vercel) — same routes as handlers.py.

The local app uses http.server; Vercel's Python runtime needs a WSGI
callable named ``app``. This module reuses the exact same db/views/workflow
code, so behaviour matches the local version.

Demo note: on Vercel the SQLite file lives in /tmp and is ephemeral —
it is seeded with [Demo] tickets on cold start and resets whenever the
serverless instance recycles. That is intentional for a public demo.
"""

from __future__ import annotations

import json
import re
from http import HTTPStatus
from urllib.parse import parse_qs

from . import db, seed, views
from .workflow import InvalidTransition

_TICKET_RE = re.compile(r"^/tickets/(\d+)(?:/(edit|status))?$")
_API_TICKET_RE = re.compile(r"^/api/tickets/(\d+)$")


def make_wsgi_app(db_path: str):
    """Build a WSGI app bound to a database path (seeded if empty)."""
    conn = db.connect(db_path)
    try:
        db.init_db(conn)
        seed.seed_if_empty(conn)
    finally:
        conn.close()

    def app(environ, start_response):
        method = environ.get("REQUEST_METHOD", "GET")
        path = (environ.get("PATH_INFO") or "/").rstrip("/") or "/"
        query = parse_qs(environ.get("QUERY_STRING", ""))

        def respond(body: bytes, status: int, content_type: str,
                    extra: list | None = None):
            headers = [("Content-Type", content_type),
                       ("Content-Length", str(len(body)))] + (extra or [])
            start_response(f"{status} {HTTPStatus(status).phrase}", headers)
            return [body]

        def html_out(body: str, status: int = 200):
            return respond(body.encode("utf-8"), status,
                           "text/html; charset=utf-8")

        def json_out(data, status: int = 200):
            return respond(json.dumps(data, indent=2).encode("utf-8"), status,
                           "application/json")

        def redirect(location: str):
            return respond(b"", 303, "text/plain", [("Location", location)])

        def read_body() -> bytes:
            try:
                length = int(environ.get("CONTENT_LENGTH") or 0)
            except ValueError:
                length = 0
            return environ["wsgi.input"].read(length) if length else b""

        def form_data() -> dict:
            parsed = parse_qs(read_body().decode("utf-8"))
            return {k: v[0] for k, v in parsed.items()}

        def filters() -> dict:
            return {k: (query.get(k, [""])[0] or "").strip()
                    for k in ("q", "status", "priority", "category")}

        conn = db.connect(db_path)
        db.init_db(conn)
        try:
            if method == "GET":
                if path == "/":
                    return html_out(views.dashboard(
                        db.dashboard_stats(conn), db.list_tickets(conn)[:5]))
                if path == "/tickets":
                    f = filters()
                    return html_out(views.ticket_list(
                        db.list_tickets(conn, **f), f))
                if path == "/tickets/new":
                    return html_out(views.ticket_form())
                if path == "/api/tickets":
                    return json_out({"tickets": db.list_tickets(conn, **filters())})
                if path == "/api/stats":
                    return json_out(db.dashboard_stats(conn))
                if path == "/healthz":
                    return respond(b"ok\n", 200, "text/plain; charset=utf-8")
                if m := _API_TICKET_RE.match(path):
                    ticket = db.get_ticket(conn, int(m.group(1)))
                    return json_out(ticket) if ticket else json_out(
                        {"error": "ticket not found"}, 404)
                if m := _TICKET_RE.match(path):
                    ticket = db.get_ticket(conn, int(m.group(1)))
                    if ticket is None:
                        return html_out(views.not_found(
                            "That ticket does not exist."), 404)
                    if m.group(2) == "edit":
                        return html_out(views.ticket_form(ticket))
                    if m.group(2) is None:
                        return html_out(views.ticket_detail(ticket))
                    return html_out(views.not_found(), 404)
                return html_out(views.not_found(), 404)

            if method == "POST":
                if path == "/tickets":
                    data = form_data()
                    try:
                        ticket_id = db.create_ticket(conn, data)
                    except ValueError as exc:
                        return html_out(views.ticket_form(data, error=str(exc)), 400)
                    return redirect(f"/tickets/{ticket_id}")
                if path == "/api/tickets":
                    try:
                        data = json.loads(read_body() or b"{}")
                        if not isinstance(data, dict):
                            raise ValueError("JSON body must be an object")
                        ticket_id = db.create_ticket(conn, data)
                    except (ValueError, json.JSONDecodeError) as exc:
                        return json_out({"error": str(exc)}, 400)
                    return json_out(db.get_ticket(conn, ticket_id), 201)
                if m := _TICKET_RE.match(path):
                    ticket_id, action = int(m.group(1)), m.group(2)
                    if db.get_ticket(conn, ticket_id) is None:
                        return html_out(views.not_found(
                            "That ticket does not exist."), 404)
                    data = form_data()
                    try:
                        if action == "edit":
                            db.update_ticket(conn, ticket_id, data)
                        elif action == "status":
                            db.change_status(conn, ticket_id,
                                             data.get("status", ""))
                        else:
                            return html_out(views.not_found(), 404)
                    except (ValueError, InvalidTransition) as exc:
                        fresh = db.get_ticket(conn, ticket_id)
                        if action == "edit":
                            return html_out(views.ticket_form(
                                {**fresh, **data}, error=str(exc)), 400)
                        return html_out(views.ticket_detail(
                            fresh, error=str(exc)), 400)
                    return redirect(f"/tickets/{ticket_id}")
                return html_out(views.not_found(), 404)

            return json_out({"error": "method not allowed"}, 405)
        finally:
            conn.close()

    return app
