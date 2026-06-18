"""
database.py — SQLite schema + helpers for Lens
Unified to match what scraper.py, analyzer.py, loop.py, and api.py all expect.
"""

import sqlite3
import json
from datetime import datetime, timedelta
from pathlib import Path

DB_PATH = Path(__file__).parent / "lens.db"


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def init_db():
    with get_conn() as conn:
        conn.executescript("""
        -- Raw signals from scrapers (unprocessed)
        CREATE TABLE IF NOT EXISTS signals (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            source      TEXT NOT NULL,
            title       TEXT NOT NULL,
            url         TEXT UNIQUE,
            body        TEXT,
            score       INTEGER DEFAULT 0,
            topic       TEXT,
            raw_json    TEXT DEFAULT '{}',
            created_at  TEXT DEFAULT (datetime('now'))
        );

        -- Analyzed insights produced by Mistral from signals
        CREATE TABLE IF NOT EXISTS insights (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            signal_id     INTEGER,
            source        TEXT,
            title         TEXT,
            url           TEXT,
            summary       TEXT,
            what_it_means TEXT,
            action_hint   TEXT,
            relevance     INTEGER DEFAULT 5,
            urgency       INTEGER DEFAULT 5,
            priority      INTEGER DEFAULT 5,
            keywords      TEXT DEFAULT '[]',
            competitors   TEXT DEFAULT '[]',
            pinned        INTEGER DEFAULT 0,
            created_at    TEXT DEFAULT (datetime('now')),
            FOREIGN KEY (signal_id) REFERENCES signals(id)
        );

        -- Morning briefs
        CREATE TABLE IF NOT EXISTS briefs (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            date       TEXT NOT NULL,
            topic      TEXT,
            content    TEXT NOT NULL,
            created_at TEXT DEFAULT (datetime('now'))
        );

        -- Intelligence profile (single row)
        CREATE TABLE IF NOT EXISTS profile (
            id          INTEGER PRIMARY KEY,
            topic       TEXT DEFAULT 'AI and machine learning',
            keywords    TEXT DEFAULT '["AI", "ML", "LLM", "agents"]',
            competitors TEXT DEFAULT '[]',
            updated_at  TEXT DEFAULT (datetime('now'))
        );

        INSERT OR IGNORE INTO profile (id, topic) VALUES (1, 'AI and machine learning');
        """)

        # Safe migrations for installs that already have an older schema
        migrations = [
            "ALTER TABLE insights ADD COLUMN signal_id INTEGER",
            "ALTER TABLE insights ADD COLUMN what_it_means TEXT",
            "ALTER TABLE insights ADD COLUMN action_hint TEXT",
            "ALTER TABLE insights ADD COLUMN source TEXT",
            "ALTER TABLE insights ADD COLUMN title TEXT",
            "ALTER TABLE insights ADD COLUMN url TEXT",
            "ALTER TABLE insights ADD COLUMN pinned INTEGER DEFAULT 0",
            "ALTER TABLE insights ADD COLUMN keywords TEXT DEFAULT '[]'",
            "ALTER TABLE insights ADD COLUMN competitors TEXT DEFAULT '[]'",
            "ALTER TABLE briefs ADD COLUMN topic TEXT",
            "ALTER TABLE signals ADD COLUMN topic TEXT",
            "ALTER TABLE signals ADD COLUMN raw_json TEXT DEFAULT '{}'",
        ]
        for m in migrations:
            try:
                conn.execute(m)
            except Exception:
                pass


# ── Signals (raw, from scrapers) ──────────────────────────────────────────────

def signal_exists(url: str) -> bool:
    """Dedup check — True if a signal with this URL already exists."""
    if not url:
        return False
    with get_conn() as conn:
        row = conn.execute(
            "SELECT 1 FROM signals WHERE url = ? LIMIT 1", (url,)
        ).fetchone()
        return row is not None


def insert_signal(source: str, title: str, url: str, body: str = "",
                  score: int = 0, topic: str = "", raw_json: str = "{}") -> int:
    """Insert a raw scraped signal. Returns new row id."""
    with get_conn() as conn:
        cur = conn.execute(
            "INSERT OR IGNORE INTO signals (source, title, url, body, score, topic, raw_json) VALUES (?,?,?,?,?,?,?)",
            (source, title, url, body, score, topic, raw_json)
        )
        return cur.lastrowid or 0


def get_unprocessed_signals(limit: int = 20) -> list[dict]:
    """
    Return raw signals that have not yet been turned into insights.
    Joins signals LEFT JOIN insights to find orphans.
    """
    with get_conn() as conn:
        rows = conn.execute("""
            SELECT s.*
            FROM signals s
            LEFT JOIN insights i ON i.signal_id = s.id
            WHERE i.id IS NULL
            ORDER BY s.created_at ASC
            LIMIT ?
        """, (limit,)).fetchall()
        return [dict(r) for r in rows]


# ── Insights (Mistral-analyzed) ───────────────────────────────────────────────

def insert_insight(signal_id: int, relevance: int, urgency: int,
                   summary: str, what_it_means: str, action_hint: str,
                   competitors_mentioned: list = None) -> int:   # ← add this
    with get_conn() as conn:
        sig = conn.execute(
            "SELECT source, title, url FROM signals WHERE id=?", (signal_id,)
        ).fetchone()

        source = sig["source"] if sig else ""
        title  = sig["title"]  if sig else ""
        url    = sig["url"]    if sig else ""

        priority = max(1, min(10, round(11 - (relevance + urgency) / 2)))
        competitors_json = json.dumps(competitors_mentioned or [])  # ← serialize

        cur = conn.execute("""
            INSERT INTO insights
              (signal_id, source, title, url, summary, what_it_means,
               action_hint, relevance, urgency, priority, competitors)
            VALUES (?,?,?,?,?,?,?,?,?,?,?)
        """, (signal_id, source, title, url, summary, what_it_means,
              action_hint, relevance, urgency, priority, competitors_json))  # ← add competitors_json
        return cur.lastrowid

def get_latest_insights(limit: int = 30) -> list[dict]:
    """Recent analyzed insights — used by analyzer for brief/ask context."""
    with get_conn() as conn:
        rows = conn.execute("""
            SELECT * FROM insights
            ORDER BY created_at DESC
            LIMIT ?
        """, (limit,)).fetchall()
        return [dict(r) for r in rows]


def get_insights(limit: int = 100, since_hours: int = None,
                 source: str = None, min_priority: int = None) -> list[dict]:
    """REST API: fetch insights with optional filters."""
    query = "SELECT * FROM insights WHERE 1=1"
    params = []

    if since_hours:
        cutoff = (datetime.utcnow() - timedelta(hours=since_hours)).isoformat()
        query += " AND created_at >= ?"
        params.append(cutoff)
    if source:
        query += " AND source = ?"
        params.append(source)
    if min_priority is not None:
        query += " AND priority <= ?"
        params.append(min_priority)

    query += " ORDER BY created_at DESC LIMIT ?"
    params.append(limit)

    with get_conn() as conn:
        rows = conn.execute(query, params).fetchall()
        return [dict(r) for r in rows]


def get_pinned_insights() -> list[dict]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM insights WHERE pinned=1 ORDER BY created_at DESC"
        ).fetchall()
        return [dict(r) for r in rows]


def set_pinned(insight_id: int, pinned: bool):
    with get_conn() as conn:
        conn.execute(
            "UPDATE insights SET pinned=? WHERE id=?",
            (1 if pinned else 0, insight_id)
        )


def get_stats() -> dict:
    with get_conn() as conn:
        by_source = conn.execute("""
            SELECT source, COUNT(*) as count FROM insights
            WHERE created_at >= datetime('now', '-24 hours')
            GROUP BY source
        """).fetchall()

        by_priority = conn.execute("""
            SELECT priority, COUNT(*) as count FROM insights
            WHERE created_at >= datetime('now', '-24 hours')
            GROUP BY priority
        """).fetchall()

        total_today = conn.execute("""
            SELECT COUNT(*) as c FROM insights
            WHERE created_at >= datetime('now', 'start of day')
        """).fetchone()["c"]

        total_yesterday = conn.execute("""
            SELECT COUNT(*) as c FROM insights
            WHERE created_at >= datetime('now', '-1 day', 'start of day')
              AND created_at < datetime('now', 'start of day')
        """).fetchone()["c"]

        critical_today = conn.execute("""
            SELECT COUNT(*) as c FROM insights
            WHERE priority <= 3
              AND created_at >= datetime('now', 'start of day')
        """).fetchone()["c"]

        critical_yesterday = conn.execute("""
            SELECT COUNT(*) as c FROM insights
            WHERE priority <= 3
              AND created_at >= datetime('now', '-1 day', 'start of day')
              AND created_at < datetime('now', 'start of day')
        """).fetchone()["c"]

        return {
            "by_source":          {r["source"]: r["count"] for r in by_source},
            "by_priority":        {str(r["priority"]): r["count"] for r in by_priority},
            "total_today":        total_today,
            "total_yesterday":    total_yesterday,
            "critical_today":     critical_today,
            "critical_yesterday": critical_yesterday,
        }


def get_weekly_volume() -> list[dict]:
    with get_conn() as conn:
        rows = conn.execute("""
            SELECT date(created_at) as day,
                   COUNT(*) as total,
                   SUM(CASE WHEN priority <= 3 THEN 1 ELSE 0 END) as critical,
                   SUM(CASE WHEN priority BETWEEN 4 AND 6 THEN 1 ELSE 0 END) as medium,
                   SUM(CASE WHEN priority > 6 THEN 1 ELSE 0 END) as low
            FROM insights
            WHERE created_at >= datetime('now', '-30 days')
            GROUP BY day ORDER BY day ASC
        """).fetchall()
        return [dict(r) for r in rows]


def get_competitor_signals() -> list[dict]:
    with get_conn() as conn:
        rows = conn.execute("""
            SELECT * FROM insights
            WHERE competitors IS NOT NULL AND competitors != '[]'
            ORDER BY created_at DESC LIMIT 300
        """).fetchall()
        result = []
        for r in rows:
            d = dict(r)
            try:
                d["competitors_list"] = json.loads(d.get("competitors") or "[]")
            except Exception:
                d["competitors_list"] = []
            result.append(d)
        return result


# ── Briefs ────────────────────────────────────────────────────────────────────

def insert_brief(date: str, topic: str, content: str) -> int:
    """Called by analyzer.py after generating a brief."""
    with get_conn() as conn:
        conn.execute("DELETE FROM briefs WHERE date=?", (date,))
        cur = conn.execute(
            "INSERT INTO briefs (date, topic, content) VALUES (?,?,?)",
            (date, topic, content)
        )
        return cur.lastrowid


def save_brief(date: str, content: str) -> int:
    """Alias used by api.py on-demand generation (no topic arg)."""
    topic = get_profile().get("topic", "")
    return insert_brief(date, topic, content)


def get_brief(date: str) -> dict | None:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM briefs WHERE date=? ORDER BY created_at DESC LIMIT 1", (date,)
        ).fetchone()
        return dict(row) if row else None


def get_latest_brief() -> dict | None:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM briefs ORDER BY created_at DESC LIMIT 1"
        ).fetchone()
        return dict(row) if row else None


# ── Profile ───────────────────────────────────────────────────────────────────

def get_profile() -> dict:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM profile WHERE id=1").fetchone()
        if row:
            d = dict(row)
            d["keywords"]    = json.loads(d.get("keywords")    or "[]")
            d["competitors"] = json.loads(d.get("competitors") or "[]")
            return d
        return {"topic": "AI and machine learning", "keywords": [], "competitors": []}


def update_profile(topic: str, keywords: list, competitors: list):
    with get_conn() as conn:
        conn.execute("""
            UPDATE profile
            SET topic=?, keywords=?, competitors=?, updated_at=datetime('now')
            WHERE id=1
        """, (topic, json.dumps(keywords), json.dumps(competitors)))