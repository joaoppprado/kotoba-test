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
    material_id INTEGER REFERENCES materials(id) ON DELETE SET NULL,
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

CREATE TABLE IF NOT EXISTS sources (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    kind TEXT NOT NULL CHECK (kind IN ('youtube_channel', 'rss')),
    name TEXT NOT NULL,
    url TEXT NOT NULL UNIQUE,
    channel_id TEXT,
    enabled INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    last_fetch_at TEXT,
    last_status TEXT NOT NULL DEFAULT 'never',
    last_error TEXT
);

CREATE TABLE IF NOT EXISTS materials (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_id INTEGER REFERENCES sources(id) ON DELETE SET NULL,
    kind TEXT NOT NULL CHECK (kind IN ('video', 'text')),
    url TEXT NOT NULL UNIQUE,
    external_id TEXT,
    title TEXT NOT NULL,
    author TEXT,
    thumbnail_url TEXT,
    duration_seconds INTEGER,
    published_at TEXT,
    subtitle_status TEXT NOT NULL DEFAULT 'unknown',
    saved INTEGER NOT NULL DEFAULT 0,
    watched INTEGER NOT NULL DEFAULT 0,
    feedback TEXT,
    consumed_at TEXT,
    consumed_coverage REAL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS subtitles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    material_id INTEGER NOT NULL REFERENCES materials(id) ON DELETE CASCADE,
    origin TEXT NOT NULL,
    language TEXT,
    text TEXT NOT NULL,
    char_count INTEGER NOT NULL,
    fetched_at TEXT NOT NULL,
    UNIQUE (material_id, origin)
);

CREATE TABLE IF NOT EXISTS jobs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    kind TEXT NOT NULL,
    ref_id INTEGER,
    status TEXT NOT NULL DEFAULT 'pending',
    progress INTEGER NOT NULL DEFAULT 0,
    error TEXT,
    created_at TEXT NOT NULL,
    started_at TEXT,
    finished_at TEXT
);

CREATE TABLE IF NOT EXISTS study_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    category TEXT NOT NULL,
    minutes INTEGER NOT NULL CHECK (minutes >= 0),
    note TEXT,
    origin TEXT NOT NULL DEFAULT 'manual',
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_study_logs_date ON study_logs(date);

CREATE TABLE IF NOT EXISTS renshuu_profile_cache (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    fetched_at TEXT NOT NULL,
    today_all INTEGER,
    today_vocab INTEGER,
    today_grammar INTEGER,
    today_kanji INTEGER,
    today_sent INTEGER,
    total_studied INTEGER,
    streak_days INTEGER,
    level_progress_json TEXT,
    raw_json TEXT
);

CREATE TABLE IF NOT EXISTS renshuu_usage_cache (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    fetched_at TEXT NOT NULL,
    calls_today INTEGER NOT NULL,
    daily_allowance INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS renshuu_schedule_cache (
    schedule_id INTEGER PRIMARY KEY,
    name TEXT,
    booktype TEXT,
    reviews_today INTEGER NOT NULL DEFAULT 0,
    new_today INTEGER NOT NULL DEFAULT 0,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS renshuu_terms_cache (
    term_id INTEGER PRIMARY KEY,
    kanji TEXT,
    hiragana TEXT,
    mastery INTEGER NOT NULL,
    term_type TEXT,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS api_cache (
    cache_key TEXT PRIMARY KEY,
    payload TEXT NOT NULL,
    fetched_at TEXT NOT NULL,
    expires_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_materials_source ON materials(source_id);
CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs(status);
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
    columns = {row["name"] for row in conn.execute("PRAGMA table_info(analyses)")}
    if "material_id" not in columns:
        conn.execute("ALTER TABLE analyses ADD COLUMN material_id INTEGER")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_analyses_material ON analyses(material_id)")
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
