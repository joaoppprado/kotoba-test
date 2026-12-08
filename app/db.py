from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS app_settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS analyses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    input_hash TEXT NOT NULL,
    origin TEXT NOT NULL DEFAULT 'text',
    text TEXT NOT NULL,
    text_chars INTEGER NOT NULL,
    token_count INTEGER NOT NULL,
    known_tokens INTEGER NOT NULL,
    unknown_tokens INTEGER NOT NULL,
    ignored_tokens INTEGER NOT NULL,
    neutral_tokens INTEGER NOT NULL,
    coverage_pct REAL,
    lexical_coverage_pct REAL,
    band TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS analysis_words (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    analysis_id INTEGER NOT NULL REFERENCES analyses(id) ON DELETE CASCADE,
    lemma TEXT NOT NULL,
    display TEXT NOT NULL,
    reading TEXT,
    gloss TEXT,
    occurrences INTEGER NOT NULL,
    state TEXT NOT NULL,
    UNIQUE (analysis_id, lemma)
);

CREATE TABLE IF NOT EXISTS word_knowledge (
    lemma_norm TEXT PRIMARY KEY,
    display TEXT NOT NULL,
    reading TEXT,
    status TEXT NOT NULL CHECK (status IN ('known', 'ignored')),
    origin TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS knowledge_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    lemma_norm TEXT NOT NULL,
    status TEXT NOT NULL,
    origin TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS wanikani_subjects_cache (
    subject_id INTEGER PRIMARY KEY,
    object_type TEXT,
    characters TEXT,
    slug TEXT,
    level INTEGER,
    data_updated_at TEXT
);

CREATE TABLE IF NOT EXISTS wanikani_assignments_cache (
    subject_id INTEGER PRIMARY KEY,
    srs_stage INTEGER,
    available_at TEXT,
    started_at TEXT,
    passed_at TEXT,
    burned_at TEXT,
    data_updated_at TEXT
);

CREATE TABLE IF NOT EXISTS wanikani_summary_cache (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    fetched_at TEXT NOT NULL,
    reviews_available INTEGER NOT NULL,
    lessons_available INTEGER NOT NULL,
    next_review_at TEXT
);
"""


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def connect(path: Path) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


def init_db(conn: sqlite3.Connection) -> None:
    conn.executescript(SCHEMA)
    conn.commit()


def get_setting(conn: sqlite3.Connection, key: str, default: str | None = None) -> str | None:
    row = conn.execute("SELECT value FROM app_settings WHERE key = ?", (key,)).fetchone()
    return row["value"] if row else default


def set_setting(conn: sqlite3.Connection, key: str, value: str) -> None:
    conn.execute(
        "INSERT INTO app_settings (key, value, updated_at) VALUES (?, ?, ?) "
        "ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at",
        (key, value, now_iso()),
    )
    conn.commit()


def text_hash(text: str) -> str:
    import hashlib

    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]
