from __future__ import annotations

import sqlite3
from collections import defaultdict
from datetime import date, timedelta

from . import db

CATEGORIES = [
    ("grammar", "gramática"),
    ("listening", "escuta"),
    ("reading", "leitura"),
    ("video", "vídeo"),
    ("other", "outro"),
]


def _date(value: str) -> date:
    return date.fromisoformat(value[:10])


def week_start(day: date) -> date:
    return day - timedelta(days=day.weekday())


def add_log(conn: sqlite3.Connection, day: date, category: str, minutes: int, note: str = "") -> None:
    conn.execute(
        "INSERT INTO study_logs (date, category, minutes, note, origin, created_at) "
        "VALUES (?, ?, ?, ?, 'manual', ?)",
        (day.isoformat(), category, minutes, note.strip() or None, db.now_iso()),
    )
    conn.commit()


def delete_log(conn: sqlite3.Connection, log_id: int) -> None:
    conn.execute("DELETE FROM study_logs WHERE id = ?", (log_id,))
    conn.commit()


def logs_for(conn: sqlite3.Connection, day: date) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT * FROM study_logs WHERE date = ? ORDER BY id DESC", (day.isoformat(),)
    ).fetchall()


def week_minutes(conn: sqlite3.Connection, day: date | None = None) -> int:
    day = day or date.today()
    start = week_start(day)
    end = start + timedelta(days=6)
    row = conn.execute(
        "SELECT COALESCE(SUM(minutes), 0) FROM study_logs WHERE date BETWEEN ? AND ?",
        (start.isoformat(), end.isoformat()),
    ).fetchone()
    return int(row[0])


def weekly_minutes(conn: sqlite3.Connection, weeks: int = 12, day: date | None = None) -> list[dict]:
    day = day or date.today()
    this_week = week_start(day)
    out = []
    for offset in range(weeks - 1, -1, -1):
        start = this_week - timedelta(weeks=offset)
        end = start + timedelta(days=6)
        row = conn.execute(
            "SELECT COALESCE(SUM(minutes), 0) FROM study_logs WHERE date BETWEEN ? AND ?",
            (start.isoformat(), end.isoformat()),
        ).fetchone()
        out.append({"label": start.strftime("%d/%m"), "value": int(row[0])})
    return out


def streak(conn: sqlite3.Connection, day: date | None = None) -> int:
    day = day or date.today()
    active = {r[0] for r in conn.execute("SELECT DISTINCT date FROM study_logs WHERE minutes > 0")}
    cursor = day if day.isoformat() in active else day - timedelta(days=1)
    count = 0
    while cursor.isoformat() in active:
        count += 1
        cursor -= timedelta(days=1)
    return count


def vocab_timeline(conn: sqlite3.Connection, base_terms: set[str]) -> list[dict]:
    rows = conn.execute(
        "SELECT lemma_norm, status, created_at FROM knowledge_events ORDER BY created_at, id"
    ).fetchall()
    if not rows:
        return []
    state: dict[str, str] = {}
    per_day: dict[str, int] = {}
    for row in rows:
        state[row["lemma_norm"]] = row["status"]
        known = {lemma for lemma, status in state.items() if status == "known"} | base_terms
        per_day[row["created_at"][:10]] = len(known)
    return [
        {"label": _date(day).strftime("%d/%m"), "value": per_day[day]}
        for day in sorted(per_day)
    ]


def coverage_weeks(conn: sqlite3.Connection) -> list[dict]:
    rows = conn.execute(
        "SELECT consumed_at, consumed_coverage FROM materials "
        "WHERE watched = 1 AND consumed_at IS NOT NULL AND consumed_coverage IS NOT NULL "
        "ORDER BY consumed_at"
    ).fetchall()
    buckets: dict[date, list[float]] = defaultdict(list)
    for row in rows:
        buckets[week_start(_date(row["consumed_at"]))].append(row["consumed_coverage"])
    return [
        {
            "label": start.strftime("%d/%m"),
            "value": round(sum(values) / len(values), 1),
            "count": len(values),
        }
        for start, values in sorted(buckets.items())
    ]


def summary(conn: sqlite3.Connection, base_terms: set[str]) -> dict:
    manual = {
        row[0] for row in conn.execute("SELECT lemma_norm FROM word_knowledge WHERE status = 'known'")
    }
    known = len(manual | base_terms)
    consumed = conn.execute("SELECT COUNT(*) FROM materials WHERE watched = 1").fetchone()[0]
    avg = conn.execute(
        "SELECT AVG(consumed_coverage) FROM materials WHERE watched = 1 AND consumed_coverage IS NOT NULL"
    ).fetchone()[0]
    since = (date.today() - timedelta(days=27)).isoformat()
    minutes = conn.execute(
        "SELECT COALESCE(SUM(minutes), 0) FROM study_logs WHERE date >= ?", (since,)
    ).fetchone()[0]
    return {
        "known": known,
        "consumed": consumed,
        "avg_coverage": round(avg, 1) if avg is not None else None,
        "minutes_4w": int(minutes),
    }
