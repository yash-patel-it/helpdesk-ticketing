# Helpdesk Ticketing System

![Python](https://img.shields.io/badge/Python-3.10%2B-blue)
![Dependencies](https://img.shields.io/badge/dependencies-none%20(stdlib%20only)-brightgreen)
![Database](https://img.shields.io/badge/database-SQLite-lightgrey)
![Tests](https://img.shields.io/badge/tests-unittest-informational)
![License](https://img.shields.io/badge/license-MIT-green)

A small IT helpdesk ticketing system built with **only the Python standard
library** (`http.server` + `sqlite3`) — no pip installs, no CDN assets, works
fully offline.

> **Honest labelling:** this is a **personal/lab project** by
> **Yash Patel** (Computer Systems Technician – Networking diploma,
> St. Clair College 2025; CCNA 2025), built while targeting entry-level
> IT support / service desk Tier 1 roles. It has not been deployed in a
> production workplace. The tickets you see on first run are clearly
> labelled `[Demo]` seed data invented for the lab.
>
> Contact: yashh.patell03@gmail.com · GitHub: https://github.com/yash-patel-it

## Overview

The app models the day-to-day loop of a Tier 1 service desk: a requester
raises a ticket, it gets categorised and prioritised, an SLA due time is
calculated automatically, a technician works it through a status workflow,
and a dashboard summarises workload and SLA health. It was built to practise
the concepts behind real ITSM tools (ticket lifecycle, triage, SLA targets,
queue reporting) in code I can explain line by line.

## Features

- **Ticket CRUD** — create, list, view, and edit tickets (title, description,
  requester, assignee, category, priority, status).
- **Status workflow** with enforced transitions:
  `New → In Progress → Waiting → Resolved → Closed`, plus reopening
  (`Resolved/Closed → In Progress`). Invalid jumps such as
  `New → Resolved` are rejected with a clear error.
- **Priority-based SLA targets**, calculated automatically at creation
  (and recalculated if priority changes):
  | Priority | SLA target |
  |----------|------------|
  | Critical | 4 hours |
  | High     | 8 hours |
  | Medium   | 24 hours |
  | Low      | 72 hours |
- **SLA health** on every ticket: `on-track`, `at-risk` (last 25% of the
  SLA window), `breached`, or `met` once resolved/closed.
- **Categories** — Network, Hardware, Software, Account, Printer, Other.
- **Search + filters** — free-text search across title, description,
  requester, and assignee; filter by status, priority, and category.
- **Dashboard** — total/open tickets, SLA breached and at-risk counts,
  average resolution time, breakdowns by status and priority, and the most
  recent tickets.
- **JSON API** — list/filter/create tickets and read dashboard stats.
- **Demo seed data** — 12 realistic, clearly labelled demo tickets are
  inserted on first run (empty database) so every view, filter, and SLA
  state can be explored immediately.
- **Clean, responsive UI** — self-contained CSS embedded in each page;
  no external assets, so it renders identically offline.

> **SLA simplification (documented on purpose):** targets are
> *business-naive* wall-clock hours from creation. Weekends, holidays, and
> business-hours calendars are not modelled. A production service desk
> would layer a business-hours calendar onto the same due-date calculation.

## Quickstart

Requires Python 3.10+ (standard library only — nothing to install).

```bash
git clone https://github.com/yash-patel-it/helpdesk-ticketing.git
cd helpdesk-ticketing
python3 app.py
# → Helpdesk Ticketing running at http://127.0.0.1:8000/
```

Then open <http://127.0.0.1:8000/> in your browser.

Options:

```bash
python3 app.py --port 8080     # use a different port
python3 app.py --db my.db      # use a different SQLite file
python3 app.py --no-seed       # start empty, without demo tickets
```

The database (`helpdesk.db`) is created automatically and is git-ignored.
Delete it and restart to reset back to the demo seed data.

## Screenshots

<!-- Add real screenshots here once captured, e.g.:
![Dashboard](docs/dashboard.png)
![Ticket list](docs/tickets.png)
![Ticket detail](docs/ticket-detail.png)
-->

What each screen shows:

- **Dashboard (`/`)** — headline cards (total, open, SLA breached, SLA
  at-risk, average resolution time), bar breakdowns by status and
  priority, and the five most recent tickets.
- **Ticket list (`/tickets`)** — search box plus status/priority/category
  filter dropdowns over a table with priority and SLA-state badges.
- **Ticket detail (`/tickets/<id>`)** — full ticket fields, SLA due time
  and state, description, and one-click workflow buttons for every status
  the ticket is allowed to move to next.
- **New / edit ticket (`/tickets/new`, `/tickets/<id>/edit`)** — validated
  form; on edit, the status dropdown only offers transitions the workflow
  allows.

## Architecture

```
helpdesk-ticketing/
├── app.py                  # Entry point: argparse, DB init, HTTP server
├── helpdesk/
│   ├── __init__.py
│   ├── sla.py              # SLA targets, due-date calc, breach/at-risk logic
│   ├── workflow.py         # Statuses, categories, allowed transitions
│   ├── db.py               # SQLite data layer: CRUD, search, dashboard stats
│   ├── seed.py             # Clearly labelled demo tickets (first run only)
│   ├── views.py            # Server-side HTML + embedded CSS (no CDN)
│   └── handlers.py         # http.server routing: pages + JSON API
├── tests/
│   ├── test_sla.py         # Due calculation, breach/at-risk detection
│   ├── test_transitions.py # Status workflow rules
│   └── test_crud.py        # CRUD/search/stats/seed vs. a temp SQLite DB
├── README.md
├── LICENSE                 # MIT
└── .gitignore              # Ignores *.db and Python caches
```

Design choices:

- **Layered on purpose** — SLA rules and workflow rules are pure,
  framework-free modules, so they unit-test without a server or database.
- **One data layer** — every SQL query lives in `db.py`; handlers stay thin
  (parse request → call data layer → render/redirect).
- **Parameterised queries everywhere** — no string-built SQL with user
  input; all rendered values are HTML-escaped.
- **Timestamps in UTC (ISO-8601)** — stored unambiguously, displayed as UTC.

## Routes / API

| Method | Route | Description |
|--------|-------|-------------|
| GET | `/` | Dashboard: stats, breakdowns, recent tickets |
| GET | `/tickets?q=&status=&priority=&category=` | Ticket list with search + filters |
| GET | `/tickets/new` | Create-ticket form |
| POST | `/tickets` | Create ticket (form), redirects to detail |
| GET | `/tickets/<id>` | Ticket detail with workflow actions |
| GET | `/tickets/<id>/edit` | Edit form |
| POST | `/tickets/<id>/edit` | Update ticket (form) |
| POST | `/tickets/<id>/status` | Move ticket to a new status (form field `status`) |
| GET | `/api/tickets?q=&status=&priority=&category=` | JSON ticket list |
| POST | `/api/tickets` | Create ticket from a JSON body → `201` |
| GET | `/api/tickets/<id>` | JSON ticket detail |
| GET | `/api/stats` | JSON dashboard statistics |

Example:

```bash
curl http://127.0.0.1:8000/api/stats

curl -X POST http://127.0.0.1:8000/api/tickets \
  -H 'Content-Type: application/json' \
  -d '{"title":"VPN will not connect","requester":"Demo User",
       "category":"Network","priority":"High"}'
```

## Running the tests

```bash
python3 -m unittest discover -s tests -v
```

Tests run fully offline against temporary SQLite files and cover SLA due
calculation, breach/at-risk detection, every workflow transition rule, and
ticket CRUD/search/stats/seed behaviour.

## Skills demonstrated

- **IT service-desk concepts** — ticket lifecycle and status workflow,
  triage by category/priority, SLA targets and breach reporting, queue
  dashboard metrics (open load, average resolution time).
- **Python (standard library)** — `http.server` routing, `sqlite3` with
  parameterised queries, `argparse` CLI, dataclass-free plain modules with
  docstrings, `unittest` test suites.
- **Web fundamentals** — server-side rendering, HTML escaping, form
  handling and validation, redirects-after-POST, a small JSON API,
  responsive CSS with no framework or CDN.
- **Networking/IT background applied to realistic ticket scenarios** —
  Wi-Fi, VPN, account/MFA, printer, and hardware tickets reflecting
  Computer Systems Technician – Networking coursework and CCNA study.

## What I learned

- Modelling the status workflow as an explicit transition table made
  invalid states impossible to reach, instead of scattering `if` checks
  through the handlers.
- SLA logic is easy to get subtly wrong (breached vs. at-risk vs. met,
  reopening a ticket, priority changes) — writing it as pure functions
  with an injectable clock made those cases testable.
- Keeping all SQL in one module and all HTML in another kept the HTTP
  handlers short enough to read at a glance.
- Seed data matters for demos: realistic tickets at different ages make
  breached/at-risk states visible immediately instead of after days of use.

## Roadmap

- [ ] Business-hours SLA calendar (skip nights/weekends/holidays)
- [ ] Comments/activity timeline on each ticket
- [ ] Assignee accounts with simple login and role checks
- [ ] Email notifications on assignment and SLA breach
- [ ] CSV export of ticket list and SLA report
- [ ] Pagination for large ticket lists

## Limitations

- Single-user lab app: no authentication, no permissions, no CSRF tokens.
- SLA targets are wall-clock hours (see the note under Features).
- SQLite + `http.server` are chosen for zero-dependency local use, not
  production load.

## License

MIT — see [LICENSE](LICENSE). Copyright © 2026 Yash Patel.

## Live demo (Vercel)

Deployed as a Python serverless function: `api/index.py` exposes the app
as a WSGI callable (`helpdesk/wsgi.py`, same routes/db/views as local),
and `vercel.json` rewrites all paths to it. No dependencies
(`requirements.txt` is intentionally empty of packages).

**Demo limitation:** SQLite lives in `/tmp` on Vercel and is ephemeral —
[Demo] tickets are seeded on cold start and any changes reset when the
instance recycles. Local runs (`python3 app.py`) keep a persistent
`helpdesk.db` as before.
