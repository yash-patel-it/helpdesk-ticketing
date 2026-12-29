#!/usr/bin/env python3
"""Helpdesk Ticketing System — entry point.

A personal/lab project by Yash Patel (Computer Systems Technician –
Networking diploma, St. Clair College 2025; CCNA 2025), built to practise
Tier 1 service-desk workflows: ticket intake, triage, status workflow,
priority-based SLA targets, and dashboard reporting.

Standard library only — no pip installs needed:

    python3 app.py                  # http://127.0.0.1:8000
    python3 app.py --port 8080      # custom port
    python3 app.py --no-seed        # start with an empty database

Demo tickets are seeded on first run (empty database) and are clearly
labelled "[Demo]". Delete helpdesk.db to reset.
"""

from __future__ import annotations

import argparse
from http.server import ThreadingHTTPServer

from helpdesk import db, seed
from helpdesk.handlers import make_handler


def main() -> None:
    """Parse arguments, initialise the database, and serve forever."""
    parser = argparse.ArgumentParser(
        description="Helpdesk Ticketing System (Python stdlib only)"
    )
    parser.add_argument("--host", default="127.0.0.1",
                        help="interface to bind (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8000,
                        help="port to listen on (default: 8000)")
    parser.add_argument("--db", default="helpdesk.db",
                        help="SQLite database file (default: helpdesk.db)")
    parser.add_argument("--no-seed", action="store_true",
                        help="do not insert demo tickets into an empty database")
    args = parser.parse_args()

    conn = db.connect(args.db)
    db.init_db(conn)
    if not args.no_seed:
        inserted = seed.seed_if_empty(conn)
        if inserted:
            print(f"Seeded {inserted} demo tickets into {args.db}", flush=True)
    conn.close()

    server = ThreadingHTTPServer((args.host, args.port), make_handler(args.db))
    print(f"Helpdesk Ticketing running at http://{args.host}:{args.port}/", flush=True)
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
