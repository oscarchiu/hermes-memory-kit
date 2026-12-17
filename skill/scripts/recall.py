#!/usr/bin/env python3
"""Read-only keyword search over the raw Hermes conversation log (~/.hermes/state.db).

The log is never modified: the database is opened with mode=ro and PRAGMA query_only.

Usage:
  recall.py search QUERY [options]        full-text search, newest first
  recall.py show ID [--context N]         messages around a hit (ID like h:2060)
  recall.py sessions [--since D] [...]    list conversations with their first user line
  recall.py sql "SELECT ..."              ad-hoc read-only SQL

Dates (--since/--until) are YYYY-MM-DD in the machine's local time zone.
Needs Python 3.9+ and nothing else.
"""
import argparse
import datetime as dt
import os
import re
import sqlite3
import sys
from pathlib import Path

HERMES_HOME = Path(os.environ.get("HERMES_HOME", Path.home() / ".hermes")).expanduser()
HERMES_DB = HERMES_HOME / "state.db"


# ---------------------------------------------------------------- helpers
def ts_fmt(ts):
    return dt.datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M")


def day_to_ts(day, end=False):
    d = dt.datetime.strptime(day, "%Y-%m-%d")
    if end:
        d += dt.timedelta(days=1)
    return d.timestamp()


def one_line(s):
    return re.sub(r"\s+", " ", s or "").strip()


def snippet(text, terms, width=180):
    flat = one_line(text)
    low = flat.lower()
    pos = -1
    for t in terms:
        pos = low.find(t.lower())
        if pos >= 0:
            break
    if pos < 0:
        return flat[:width] + ("…" if len(flat) > width else "")
    start = max(0, pos - width // 3)
    out = flat[start:start + width]
    return ("…" if start else "") + out + ("…" if start + width < len(flat) else "")


def terms_of(query):
    # quoted phrases stay together; everything else splits on whitespace
    return [a or b for a, b in re.findall(r'"([^"]+)"|(\S+)', query)]


def fts_query(terms):
    return " AND ".join('"' + t.replace('"', '""') + '"' for t in terms)


def open_ro():
    if not HERMES_DB.exists():
        sys.exit(f"missing database: {HERMES_DB} (set HERMES_HOME if Hermes lives elsewhere)")
    con = sqlite3.connect(f"file:{HERMES_DB}?mode=ro", uri=True, timeout=10)
    con.execute("PRAGMA query_only=1")
    return con


def has_trigram(con):
    return con.execute(
        "SELECT 1 FROM sqlite_master WHERE name='messages_fts_trigram'").fetchone() is not None


# ---------------------------------------------------------------- commands
def search(a):
    terms = terms_of(a.query)
    if not terms:
        sys.exit("empty query")
    con = open_ro()
    where, params = [], []
    if has_trigram(con) and all(len(t) >= 3 for t in terms):
        frm = "messages_fts_trigram f JOIN messages m ON m.id=f.rowid"
        where.append("messages_fts_trigram MATCH ?")
        params.append(fts_query(terms))
    else:  # trigram needs 3+ chars; short words (e.g. 2-char CJK) fall back to LIKE
        frm = "messages m"
        for t in terms:
            where.append("m.content LIKE ?")
            params.append(f"%{t}%")
    if a.role != "any":
        roles = a.role.split(",")
        where.append("m.role IN (%s)" % ",".join("?" * len(roles)))
        params += roles
    if not a.include_cron:
        where.append("s.source != 'cron'")
    if a.since:
        where.append("m.timestamp >= ?"); params.append(day_to_ts(a.since))
    if a.until:
        where.append("m.timestamp < ?"); params.append(day_to_ts(a.until, end=True))
    if a.session:
        where.append("m.session_id LIKE ?"); params.append(a.session + "%")
    sql = (f"SELECT m.id, m.timestamp, s.source, m.session_id, coalesce(s.title,''), m.role, m.content "
           f"FROM {frm} JOIN sessions s ON s.id=m.session_id WHERE {' AND '.join(where)} "
           f"ORDER BY m.timestamp DESC LIMIT ?")
    params.append(a.limit)
    rows = con.execute(sql, params).fetchall()
    if not rows:
        print("no hits")
        return
    for mid, ts, src, sid, title, role, text in rows:
        print(f"h:{mid:<7} {ts_fmt(ts)} {src:<9} {sid[:8]} {role:<9} {one_line(title)[:40]}")
        print(f"          {snippet(text or '', terms, a.width)}")


def show(a):
    kind, _, num = a.id.partition(":")
    if kind != "h" or not num.isdigit():
        sys.exit("ID must look like h:123")
    num = int(num)
    con = open_ro()
    row = con.execute("SELECT session_id FROM messages WHERE id=?", (num,)).fetchone()
    if not row:
        sys.exit(f"no message {a.id}")
    sid = row[0]
    rows = con.execute(
        "SELECT id, timestamp, role, coalesce(tool_name,''), coalesce(content,'') FROM messages "
        "WHERE session_id=? AND id BETWEEN ? AND ? ORDER BY id", (sid, num - a.context * 3, num + a.context * 3)
    ).fetchall()
    title = con.execute("SELECT coalesce(title,''), source FROM sessions WHERE id=?", (sid,)).fetchone() or ("", "")
    if not a.tools:
        rows = [r for r in rows if r[2] in ("user", "assistant") or r[0] == num]
    idx = next((i for i, r in enumerate(rows) if r[0] == num), 0)
    rows = rows[max(0, idx - a.context): idx + a.context + 1]
    print(f"session {sid}  [{title[1]}] {one_line(title[0])[:80]}")
    for rid, ts, role, tool, text in rows:
        mark = ">>" if rid == num else "  "
        body = text if len(text) <= a.chars else text[:a.chars] + f"… (+{len(text) - a.chars} chars)"
        print(f"\n{mark} h:{rid} {ts_fmt(ts)} {role}{' ' + tool if tool else ''}\n{body}")


def sessions(a):
    con = open_ro()
    q = ("SELECT s.id, s.started_at, s.source, coalesce(s.title,''), s.message_count, "
         "(SELECT content FROM messages WHERE session_id=s.id AND role='user' ORDER BY id LIMIT 1) "
         "FROM sessions s WHERE s.started_at >= ? AND s.started_at < ?")
    if not a.include_cron:
        q += " AND s.source != 'cron'"
    q += " ORDER BY s.started_at DESC LIMIT ?"
    rows = con.execute(q, (day_to_ts(a.since) if a.since else 0,
                           day_to_ts(a.until, True) if a.until else 1e12, a.limit))
    for sid, ts, src, title, n, first in rows:
        print(f"{ts_fmt(ts)} {src:<9} {sid[:8]} {n or 0:>4} msgs  {one_line(title)[:40]}")
        print(f"          first: {one_line(first)[:a.width]}")


def sql(a):
    if not re.match(r"\s*(select|with|pragma\s+table_info)\b", a.query, re.I):
        sys.exit("read-only: only SELECT / WITH / PRAGMA table_info")
    cur = open_ro().execute(a.query)
    print("\t".join(d[0] for d in cur.description or []))
    for i, row in enumerate(cur):
        if i >= a.limit:
            print(f"(stopped at --limit {a.limit})")
            break
        print("\t".join(one_line(str(v))[:a.width] if v is not None else "" for v in row))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    def common(sp):
        sp.add_argument("--since"); sp.add_argument("--until")
        sp.add_argument("--include-cron", action="store_true")
        sp.add_argument("--limit", type=int, default=20)
        sp.add_argument("--width", type=int, default=180)

    s = sub.add_parser("search"); s.add_argument("query"); common(s)
    s.add_argument("--role", default="user,assistant", help="comma list (user,assistant,tool) or 'any'")
    s.add_argument("--session", help="session id prefix"); s.set_defaults(fn=search)
    sh = sub.add_parser("show"); sh.add_argument("id")
    sh.add_argument("--context", type=int, default=3); sh.add_argument("--chars", type=int, default=1500)
    sh.add_argument("--tools", action="store_true", help="also show tool calls/results")
    sh.set_defaults(fn=show)
    ss = sub.add_parser("sessions"); common(ss); ss.set_defaults(fn=sessions)
    q = sub.add_parser("sql"); q.add_argument("query")
    q.add_argument("--limit", type=int, default=50); q.add_argument("--width", type=int, default=200)
    q.set_defaults(fn=sql)
    a = p.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
