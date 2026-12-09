from __future__ import annotations

import sqlite3
from datetime import datetime, timezone

from .analyze import AnalysisResult, analyze_text
from .dictionary import Lookup
from .knowledge import Knowledge


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def save_analysis(conn: sqlite3.Connection, result: AnalysisResult, material_id: int | None = None) -> int:
    from .db import text_hash

    cur = conn.execute(
        """
        INSERT INTO analyses (input_hash, origin, material_id, text, text_chars, token_count, known_tokens,
            unknown_tokens, ignored_tokens, neutral_tokens, coverage_pct, lexical_coverage_pct,
            band, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            text_hash(result.text), "material" if material_id else "text", material_id, result.text,
            result.text_chars, result.total_tokens, result.known, result.unknown, result.ignored,
            result.neutral, result.coverage, result.lexical_coverage, result.band, _now(),
        ),
    )
    analysis_id = int(cur.lastrowid)
    _insert_words(conn, analysis_id, result)
    conn.commit()
    return analysis_id


def update_analysis(conn: sqlite3.Connection, analysis_id: int, result: AnalysisResult) -> None:
    conn.execute(
        """
        UPDATE analyses SET text_chars=?, token_count=?, known_tokens=?, unknown_tokens=?,
            ignored_tokens=?, neutral_tokens=?, coverage_pct=?, lexical_coverage_pct=?, band=?
        WHERE id=?
        """,
        (
            result.text_chars, result.total_tokens, result.known, result.unknown, result.ignored,
            result.neutral, result.coverage, result.lexical_coverage, result.band, analysis_id,
        ),
    )
    conn.execute("DELETE FROM analysis_words WHERE analysis_id = ?", (analysis_id,))
    _insert_words(conn, analysis_id, result)
    conn.commit()


def _insert_words(conn: sqlite3.Connection, analysis_id: int, result: AnalysisResult) -> None:
    conn.executemany(
        """
        INSERT INTO analysis_words (analysis_id, lemma, display, reading, gloss, occurrences, state)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        [
            (analysis_id, w.lemma, w.display, w.reading, w.gloss, w.occurrences, w.state)
            for w in result.words
        ],
    )


def get_analysis(conn: sqlite3.Connection, analysis_id: int) -> sqlite3.Row | None:
    return conn.execute("SELECT * FROM analyses WHERE id = ?", (analysis_id,)).fetchone()


def list_analyses(conn: sqlite3.Connection, limit: int = 12) -> list[dict]:
    rows = conn.execute(
        "SELECT id, text, coverage_pct, band, created_at FROM analyses ORDER BY id DESC LIMIT ?",
        (limit,),
    ).fetchall()
    out = []
    for row in rows:
        preview = " ".join(row["text"].split())[:80]
        out.append({
            "id": row["id"],
            "preview": preview or "(vazio)",
            "coverage": row["coverage_pct"],
            "band": row["band"],
            "created_at": row["created_at"],
        })
    return out


def delete_analysis(conn: sqlite3.Connection, analysis_id: int) -> None:
    conn.execute("DELETE FROM analyses WHERE id = ?", (analysis_id,))
    conn.commit()


def _upsert_knowledge(
    conn: sqlite3.Connection, lemma: str, display: str, reading: str | None,
    status: str, origin: str = "manual",
) -> None:
    now = _now()
    conn.execute(
        """
        INSERT INTO word_knowledge (lemma_norm, display, reading, status, origin, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(lemma_norm) DO UPDATE SET display=excluded.display, reading=excluded.reading,
            status=excluded.status, origin=excluded.origin, updated_at=excluded.updated_at
        """,
        (lemma, display, reading, status, origin, now, now),
    )
    conn.execute(
        "INSERT INTO knowledge_events (lemma_norm, status, origin, created_at) VALUES (?, ?, ?, ?)",
        (lemma, status, origin, now),
    )
    conn.commit()


def mark_word(
    conn: sqlite3.Connection, lemma: str, display: str, reading: str | None, action: str
) -> None:
    if action == "known":
        _upsert_knowledge(conn, lemma, display, reading, "known")
    elif action == "ignored":
        _upsert_knowledge(conn, lemma, display, reading, "ignored")
    elif action == "undo":
        conn.execute("DELETE FROM word_knowledge WHERE lemma_norm = ? AND origin = 'manual'", (lemma,))
        conn.execute(
            "INSERT INTO knowledge_events (lemma_norm, status, origin, created_at) VALUES (?, 'removed', 'manual', ?)",
            (lemma, _now()),
        )
        conn.commit()


def add_known(conn: sqlite3.Connection, word: str, lookup: Lookup) -> int:
    word = word.strip()
    if not word:
        return 0
    entry = lookup.lookup(word)
    _upsert_knowledge(conn, word, word, entry.reading if entry else None, "known")
    return 1


def import_known(conn: sqlite3.Connection, lines: str, lookup: Lookup) -> int:
    count = 0
    for line in lines.replace(",", "\n").splitlines():
        word = line.strip()
        if not word:
            continue
        entry = lookup.lookup(word)
        _upsert_knowledge(conn, word, word, entry.reading if entry else None, "known")
        count += 1
    return count


def remove_knowledge(conn: sqlite3.Connection, lemma: str) -> None:
    row = conn.execute("SELECT status FROM word_knowledge WHERE lemma_norm = ?", (lemma,)).fetchone()
    conn.execute("DELETE FROM word_knowledge WHERE lemma_norm = ?", (lemma,))
    if row:
        conn.execute(
            "INSERT INTO knowledge_events (lemma_norm, status, origin, created_at) VALUES (?, 'removed', 'manual', ?)",
            (lemma, _now()),
        )
    conn.commit()


def knowledge_list(conn: sqlite3.Connection, status: str) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT lemma_norm, display, reading, origin, updated_at FROM word_knowledge "
        "WHERE status = ? ORDER BY updated_at DESC, display",
        (status,),
    ).fetchall()


def knowledge_page(
    conn: sqlite3.Connection, status: str, limit: int = 10, offset: int = 0
) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT lemma_norm, display, reading, origin, updated_at FROM word_knowledge "
        "WHERE status = ? ORDER BY updated_at DESC, display LIMIT ? OFFSET ?",
        (status, limit, offset),
    ).fetchall()


def knowledge_count(conn: sqlite3.Connection, status: str) -> int:
    row = conn.execute("SELECT COUNT(*) AS n FROM word_knowledge WHERE status = ?", (status,)).fetchone()
    return int(row["n"])


def seed_demo(
    conn: sqlite3.Connection, base_terms: set[str], tokenizer, lookup: Lookup
) -> None:
    from datetime import date, timedelta

    from . import discovery

    row = conn.execute("SELECT COUNT(*) AS n FROM analyses").fetchone()
    if row["n"]:
        return
    for word in ("日本語", "学生", "私"):
        add_known(conn, word, lookup)
    conn.execute(
        "INSERT INTO knowledge_events (lemma_norm, status, origin, created_at) VALUES ('田中', 'ignored', 'manual', ?)",
        (_now(),),
    )
    conn.execute(
        """
        INSERT INTO word_knowledge (lemma_norm, display, reading, status, origin, created_at, updated_at)
        VALUES ('田中', '田中', 'たなか', 'ignored', 'manual', ?, ?)
        ON CONFLICT(lemma_norm) DO NOTHING
        """,
        (_now(), _now()),
    )
    conn.commit()
    knowledge = Knowledge.from_db(conn, base_terms)
    texts = [
        "私は毎日日本語を勉強します。",
        "昨日、友だちと渋谷に行って、映画を見た。めっちゃ楽しかった！",
        "「ねえ、見て！あの猫、めっちゃかわいい！」",
    ]
    for text in texts:
        result = analyze_text(text, tokenizer, lookup, knowledge)
        save_analysis(conn, result)

    today = date.today()
    for days, minutes, category in (
        (0, 25, "reading"), (1, 40, "listening"), (3, 20, "grammar"),
        (9, 30, "video"), (16, 15, "reading"),
    ):
        conn.execute(
            "INSERT INTO study_logs (date, category, minutes, note, origin, created_at) "
            "VALUES (?, ?, ?, 'demo', 'manual', ?)",
            ((today - timedelta(days=days)).isoformat(), category, minutes, _now()),
        )
    conn.commit()

    demo_material = discovery.upsert_material(
        conn, None, "text",
        {
            "url": "urn:demo:podcast", "external_id": None, "title": "Podcast de exemplo",
            "author": "demo", "thumbnail": None, "published_at": None, "text": texts[1],
        },
    )
    result = analyze_text(texts[1], tokenizer, lookup, knowledge)
    save_analysis(conn, result, demo_material)
    discovery.mark_watched(conn, demo_material, True)
