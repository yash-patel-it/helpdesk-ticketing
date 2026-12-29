"""Vercel serverless entry point.

Vercel's Python runtime imports this file and serves the WSGI ``app``.
All routes are rewritten here by vercel.json. SQLite lives in /tmp
(ephemeral): demo data is seeded on cold start and resets when the
instance recycles — expected for a public demo.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from helpdesk.wsgi import make_wsgi_app  # noqa: E402

app = make_wsgi_app(os.environ.get("HELPDESK_DB", "/tmp/helpdesk.db"))
