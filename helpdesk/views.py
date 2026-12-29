"""Server-side HTML rendering.

All CSS is embedded in the page (no CDN, no external assets) so the app
works fully offline. User-supplied values are always HTML-escaped.
"""

from __future__ import annotations

import html
from urllib.parse import quote_plus

from .sla import PRIORITIES, parse_ts
from .workflow import CATEGORIES, STATUSES, allowed_transitions

CSS = """
:root{--bg:#f4f6fb;--surface:#fff;--text:#17203a;--muted:#5b6b8c;
--border:#dde3f0;--accent:#2456d6;--accent-dark:#1a41a6;--ok:#137a4a;
--warn:#b45309;--bad:#b42318;--radius:14px}
*{box-sizing:border-box}body{margin:0;font-family:system-ui,-apple-system,
"Segoe UI",Roboto,Helvetica,Arial,sans-serif;background:var(--bg);
color:var(--text);line-height:1.5}
a{color:var(--accent);text-decoration:none}a:hover{text-decoration:underline}
header{background:#101c3d;color:#fff}header .wrap{display:flex;flex-wrap:wrap;
gap:1rem;align-items:center;justify-content:space-between;padding:1rem 1.25rem}
.brand{font-weight:700;font-size:1.15rem;color:#fff}.brand small{display:block;
font-weight:400;font-size:.8rem;color:#b9c6e8}
nav{display:flex;gap:.5rem;flex-wrap:wrap}nav a{color:#dbe4ff;padding:.45rem .8rem;
border:1px solid #33477f;border-radius:999px}nav a:hover{background:#1c2f63;
text-decoration:none}
.wrap{max-width:1100px;margin:0 auto;padding:1.25rem}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));
gap:1rem;margin:1rem 0}.card{background:var(--surface);border:1px solid
var(--border);border-radius:var(--radius);padding:1rem}
.card .num{font-size:2rem;font-weight:750;line-height:1.1}
.card .label{color:var(--muted);font-size:.9rem}
.card.bad .num{color:var(--bad)}.card.warn .num{color:var(--warn)}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));
gap:1rem}.panel{background:var(--surface);border:1px solid var(--border);
border-radius:var(--radius);padding:1rem 1.25rem;margin:1rem 0}
h1{font-size:1.6rem;margin:.2rem 0 .4rem}h2{font-size:1.1rem;margin:.2rem 0 .8rem}
.muted{color:var(--muted)}.bar-row{display:grid;grid-template-columns:110px 1fr 2rem;
gap:.6rem;align-items:center;margin:.35rem 0;font-size:.92rem}
.bar{height:10px;background:#e8edf8;border-radius:999px;overflow:hidden}
.bar i{display:block;height:100%;background:var(--accent)}
.table-wrap{overflow-x:auto;background:var(--surface);border:1px solid
var(--border);border-radius:var(--radius)}
table{border-collapse:collapse;width:100%;min-width:760px}
th,td{text-align:left;padding:.7rem .8rem;border-bottom:1px solid var(--border);
vertical-align:top}th{font-size:.8rem;text-transform:uppercase;
letter-spacing:.04em;color:var(--muted)}tr:last-child td{border-bottom:0}
.badge{display:inline-block;padding:.12rem .55rem;border-radius:999px;
font-size:.78rem;font-weight:650;white-space:nowrap;background:#e8edf8}
.b-Critical{background:#fde3e0;color:var(--bad)}.b-High{background:#fdeeda;
color:var(--warn)}.b-Medium{background:#e3ebfd;color:var(--accent-dark)}
.b-Low{background:#e6f4ec;color:var(--ok)}
.s-breached{background:#fde3e0;color:var(--bad)}.s-at-risk{background:#fdeeda;
color:var(--warn)}.s-on-track{background:#e6f4ec;color:var(--ok)}
.s-met{background:#e8edf8;color:var(--muted)}
form.filters{display:flex;flex-wrap:wrap;gap:.6rem;margin:1rem 0}
input,select,textarea{font:inherit;padding:.55rem .7rem;border:1px solid
var(--border);border-radius:10px;background:#fff;color:var(--text);width:100%}
form.filters input,form.filters select{width:auto;flex:1 1 160px}
.btn{display:inline-block;background:var(--accent);color:#fff;border:0;
padding:.55rem 1rem;border-radius:10px;font:inherit;font-weight:650;
cursor:pointer}.btn:hover{background:var(--accent-dark);text-decoration:none}
.btn.secondary{background:#fff;color:var(--accent);border:1px solid var(--border)}
.field{margin:.9rem 0}.field label{display:block;font-weight:650;margin-bottom:.3rem}
.form-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));
gap:0 1rem}.error{background:#fde3e0;color:var(--bad);border-radius:10px;
padding:.8rem 1rem;margin:1rem 0}.notice{background:#e3ebfd;color:var(--accent-dark);
border-radius:10px;padding:.8rem 1rem;margin:1rem 0}
dl{display:grid;grid-template-columns:150px 1fr;gap:.45rem 1rem}
dt{font-weight:650;color:var(--muted)}dd{margin:0}
.actions{display:flex;flex-wrap:wrap;gap:.6rem;margin:1rem 0}
footer{color:var(--muted);font-size:.88rem;padding:1.5rem 1.25rem;text-align:center}
@media(max-width:640px){dl{grid-template-columns:1fr}dt{margin-top:.4rem}
.card .num{font-size:1.6rem}}
"""


def esc(value) -> str:
    """HTML-escape any value for safe interpolation."""
    return html.escape("" if value is None else str(value), quote=True)


def fmt_time(value) -> str:
    """Format a stored timestamp for display (UTC)."""
    dt = parse_ts(value)
    return dt.strftime("%Y-%m-%d %H:%M UTC") if dt else "—"


def layout(title: str, body: str) -> str:
    """Wrap page body in the shared HTML shell."""
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)} · Helpdesk Ticketing</title>
<style>{CSS}</style>
</head>
<body>
<header><div class="wrap">
  <a class="brand" href="/">Helpdesk Ticketing
    <small>Personal/lab project by Yash Patel · demo data</small></a>
  <nav>
    <a href="/">Dashboard</a>
    <a href="/tickets">Tickets</a>
    <a href="/tickets/new">New ticket</a>
    <a href="/api/stats">API</a>
  </nav>
</div></header>
<main class="wrap">{body}</main>
<footer>Built with Python standard library only (http.server + sqlite3).
SLA targets are wall-clock hours — see the README for details.</footer>
</body>
</html>"""


def _bars(counts: dict, total: int) -> str:
    rows = []
    for label, count in counts.items():
        pct = round(100 * count / total) if total else 0
        rows.append(
            f'<div class="bar-row"><span>{esc(label)}</span>'
            f'<span class="bar"><i style="width:{pct}%"></i></span>'
            f"<strong>{count}</strong></div>"
        )
    return "".join(rows)


def dashboard(stats: dict, recent: list) -> str:
    """Render the dashboard: headline stats, breakdowns, recent tickets."""
    avg = stats["avg_resolution_hours"]
    avg_text = f"{avg:g} h" if avg is not None else "—"
    body = f"""
<h1>Service desk dashboard</h1>
<p class="muted">Demo data is seeded on first run so every view has
something realistic to show. Create a ticket to try the workflow.</p>
<section class="cards">
  <div class="card"><div class="num">{stats['total']}</div>
    <div class="label">Total tickets</div></div>
  <div class="card"><div class="num">{stats['open']}</div>
    <div class="label">Open tickets</div></div>
  <div class="card bad"><div class="num">{stats['sla_breached']}</div>
    <div class="label">SLA breached</div></div>
  <div class="card warn"><div class="num">{stats['sla_at_risk']}</div>
    <div class="label">SLA at risk</div></div>
  <div class="card"><div class="num">{avg_text}</div>
    <div class="label">Avg. resolution ({stats['resolved_count']} resolved)</div></div>
</section>
<section class="grid">
  <div class="panel"><h2>Tickets by status</h2>
    {_bars(stats['by_status'], stats['total'])}</div>
  <div class="panel"><h2>Tickets by priority</h2>
    {_bars(stats['by_priority'], stats['total'])}</div>
</section>
<section class="panel"><h2>Most recent tickets</h2>
{ticket_table(recent)}
<p><a href="/tickets">View all tickets →</a></p></section>
"""
    return layout("Dashboard", body)


def _badge(value: str, prefix: str = "b") -> str:
    return f'<span class="badge {prefix}-{esc(value)}">{esc(value)}</span>'


def ticket_table(tickets: list) -> str:
    """Render tickets as a responsive table (or an empty-state message)."""
    if not tickets:
        return '<p class="muted">No tickets match. Try clearing the filters.</p>'
    rows = []
    for t in tickets:
        rows.append(
            "<tr>"
            f'<td><a href="/tickets/{t["id"]}">#{t["id"]} {esc(t["title"])}</a>'
            f'<div class="muted">{esc(t["requester"])} · {esc(t["category"])}</div></td>'
            f"<td>{_badge(t['priority'])}</td>"
            f"<td>{esc(t['status'])}</td>"
            f"<td>{esc(t['assignee'])}</td>"
            f"<td>{fmt_time(t['due_at'])}<div>{_badge(t['sla_state'], 's')}</div></td>"
            "</tr>"
        )
    return (
        '<div class="table-wrap"><table><thead><tr><th>Ticket</th>'
        "<th>Priority</th><th>Status</th><th>Assignee</th><th>SLA due</th>"
        f"</tr></thead><tbody>{''.join(rows)}</tbody></table></div>"
    )


def _options(values, selected="") -> str:
    opts = []
    for value in values:
        sel = " selected" if value == selected else ""
        opts.append(f'<option value="{esc(value)}"{sel}>{esc(value)}</option>')
    return "".join(opts)


def ticket_list(tickets: list, filters: dict) -> str:
    """Render the searchable/filterable ticket list."""
    body = f"""
<h1>Tickets</h1>
<form class="filters" method="get" action="/tickets">
  <input type="search" name="q" placeholder="Search title, requester, assignee…"
         value="{esc(filters.get('q', ''))}">
  <select name="status"><option value="">All statuses</option>
    {_options(STATUSES, filters.get('status', ''))}</select>
  <select name="priority"><option value="">All priorities</option>
    {_options(PRIORITIES, filters.get('priority', ''))}</select>
  <select name="category"><option value="">All categories</option>
    {_options(CATEGORIES, filters.get('category', ''))}</select>
  <button class="btn" type="submit">Filter</button>
  <a class="btn secondary" href="/tickets">Clear</a>
  <a class="btn" href="/tickets/new">+ New ticket</a>
</form>
<p class="muted">{len(tickets)} ticket(s) shown.</p>
{ticket_table(tickets)}
"""
    return layout("Tickets", body)


def ticket_detail(ticket: dict, error: str = "") -> str:
    """Render one ticket with workflow action buttons."""
    error_html = f'<div class="error">{esc(error)}</div>' if error else ""
    actions = []
    for target in allowed_transitions(ticket["status"]):
        actions.append(
            f'<form method="post" action="/tickets/{ticket["id"]}/status">'
            f'<input type="hidden" name="status" value="{esc(target)}">'
            f'<button class="btn secondary" type="submit">'
            f"Move to {esc(target)}</button></form>"
        )
    body = f"""
<p><a href="/tickets">← All tickets</a></p>
<h1>#{ticket['id']} {esc(ticket['title'])}</h1>
{error_html}
<div class="actions">
  <a class="btn" href="/tickets/{ticket['id']}/edit">Edit ticket</a>
  {''.join(actions)}
</div>
<section class="panel"><dl>
  <dt>Status</dt><dd>{esc(ticket['status'])}</dd>
  <dt>Priority</dt><dd>{_badge(ticket['priority'])}</dd>
  <dt>Category</dt><dd>{esc(ticket['category'])}</dd>
  <dt>Requester</dt><dd>{esc(ticket['requester'])}</dd>
  <dt>Assignee</dt><dd>{esc(ticket['assignee'])}</dd>
  <dt>Created</dt><dd>{fmt_time(ticket['created_at'])}</dd>
  <dt>Updated</dt><dd>{fmt_time(ticket['updated_at'])}</dd>
  <dt>SLA due</dt><dd>{fmt_time(ticket['due_at'])} {_badge(ticket['sla_state'], 's')}</dd>
  <dt>Resolved</dt><dd>{fmt_time(ticket['resolved_at'])}</dd>
</dl></section>
<section class="panel"><h2>Description</h2>
<p>{esc(ticket['description']) or '<span class="muted">No description.</span>'}</p>
</section>
"""
    return layout(f"Ticket #{ticket['id']}", body)


def ticket_form(ticket=None, error: str = "") -> str:
    """Render the create/edit form. ``ticket=None`` means create mode."""
    ticket = ticket or {}
    editing = bool(ticket.get("id"))
    action = f"/tickets/{ticket['id']}/edit" if editing else "/tickets"
    heading = f"Edit ticket #{ticket['id']}" if editing else "New ticket"
    error_html = f'<div class="error">{esc(error)}</div>' if error else ""
    # On edit, the status select offers the current status plus the
    # transitions the workflow allows from it.
    if editing:
        status_values = (ticket["status"],) + tuple(
            s for s in allowed_transitions(ticket["status"])
            if s != ticket["status"]
        )
        status_field = f"""
  <div class="field"><label for="status">Status</label>
    <select id="status" name="status">
      {_options(status_values, ticket.get('status', ''))}</select></div>"""
    else:
        status_field = """
  <div class="field"><label>Status</label>
    <input value="New (set automatically)" disabled></div>"""
    body = f"""
<h1>{heading}</h1>
{error_html}
<form method="post" action="{action}">
  <div class="field"><label for="title">Title *</label>
    <input id="title" name="title" required maxlength="200"
           value="{esc(ticket.get('title', ''))}"
           placeholder="e.g. Laptop will not connect to Wi-Fi"></div>
  <div class="field"><label for="description">Description</label>
    <textarea id="description" name="description" rows="5"
      placeholder="Symptoms, impact, steps already tried…">{esc(ticket.get('description', ''))}</textarea></div>
  <div class="form-grid">
    <div class="field"><label for="requester">Requester *</label>
      <input id="requester" name="requester" required
             value="{esc(ticket.get('requester', ''))}"></div>
    <div class="field"><label for="assignee">Assignee</label>
      <input id="assignee" name="assignee"
             value="{esc(ticket.get('assignee', ''))}"
             placeholder="Unassigned"></div>
    <div class="field"><label for="category">Category</label>
      <select id="category" name="category">
        {_options(CATEGORIES, ticket.get('category', 'Other'))}</select></div>
    <div class="field"><label for="priority">Priority</label>
      <select id="priority" name="priority">
        {_options(PRIORITIES, ticket.get('priority', 'Medium'))}</select>
      <div class="muted">SLA: Critical 4h · High 8h · Medium 24h · Low 72h</div></div>
    {status_field}
  </div>
  <div class="actions">
    <button class="btn" type="submit">{'Save changes' if editing else 'Create ticket'}</button>
    <a class="btn secondary" href="{('/tickets/' + str(ticket['id'])) if editing else '/tickets'}">Cancel</a>
  </div>
</form>
"""
    return layout(heading, body)


def not_found(message: str = "Page not found.") -> str:
    """Render a friendly 404 page."""
    return layout(
        "Not found",
        f"<h1>404</h1><p>{esc(message)}</p>"
        '<p><a href="/">Back to the dashboard</a></p>',
    )


def search_url(q: str) -> str:
    """Helper kept for templates/tests: build a search URL."""
    return f"/tickets?q={quote_plus(q)}"
