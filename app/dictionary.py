from __future__ import annotations

import gzip
import sqlite3
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from .config import AppPaths


@dataclass(frozen=True)
class Entry:
    term: str
    reading: str | None
    gloss: str | None
    pos: tuple[str, ...]
    priority: int


class Lookup(Protocol):
    def lookup(self, term: str, pos: tuple[str, ...] = ()) -> Entry | None: ...


class NullDictionary:
    def lookup(self, term: str, pos: tuple[str, ...] = ()) -> Entry | None:
        return None


POS_HINTS = {
    "名詞": "noun",
    "動詞": "verb",
    "形容詞": "adjective",
    "助詞": "particle",
    "助動詞": "auxiliary",
    "副詞": "adverb",
    "接続詞": "conjunction",
    "連体詞": "pre-noun adjectival",
    "感動詞": "interjection",
    "接頭詞": "prefix",
    "接尾辞": "suffix",
}


def _hint(pos: tuple[str, ...]) -> str | None:
    for p in pos:
        if p in POS_HINTS:
            return POS_HINTS[p]
    return None


class JMDictDictionary:
    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn
        self._cache: dict[tuple[str, str], Entry | None] = {}

    def lookup(self, term: str, pos: tuple[str, ...] = ()) -> Entry | None:
        hint = _hint(pos) or ""
        key = (term, hint)
        if key in self._cache:
            return self._cache[key]
        rows = self.conn.execute(
            "SELECT id, term, reading, gloss, pos, priority FROM entries WHERE term = ? LIMIT 60",
            (term,),
        ).fetchall()
        best = None
        if rows:
            def score(row):
                entry_pos = (row["pos"] or "").lower()
                pos_score = 2 if hint and hint in entry_pos else (1 if not entry_pos else 0)
                return (pos_score, -int(row["priority"] or 99), -int(row["id"]))

            row = max(rows, key=score)
            best = Entry(
                term=row["term"],
                reading=row["reading"],
                gloss=row["gloss"],
                pos=tuple((row["pos"] or "").split(",")),
                priority=int(row["priority"] or 99),
            )
        self._cache[key] = best
        return best


def open_dictionary(path: Path) -> Lookup:
    if not path.exists():
        return NullDictionary()
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    try:
        has = conn.execute("SELECT 1 FROM entries LIMIT 1").fetchone()
    except sqlite3.OperationalError:
        has = None
    if not has:
        conn.close()
        return NullDictionary()
    return JMDictDictionary(conn)


def build_dictionary(gz_path: Path, db_path: Path) -> int:
    if db_path.exists():
        conn = sqlite3.connect(db_path)
        try:
            count = conn.execute("SELECT COUNT(*) FROM entries").fetchone()[0]
        except sqlite3.OperationalError:
            count = 0
        conn.close()
        if count:
            return count

    if not gz_path.exists():
        raise FileNotFoundError(f"JMdict nao encontrado em {gz_path}")

    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.executescript(
        """
        PRAGMA journal_mode = WAL;
        PRAGMA synchronous = OFF;
        CREATE TABLE IF NOT EXISTS entries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            term TEXT NOT NULL,
            reading TEXT,
            gloss TEXT,
            pos TEXT,
            priority INTEGER NOT NULL DEFAULT 99
        );
        """
    )
    batch: list[tuple[str, str | None, str | None, str, int]] = []
    inserted = 0
    with gzip.open(gz_path, "rb") as fh:
        for _, elem in ET.iterparse(fh, events=("end",)):
            if elem.tag != "entry":
                continue
            kebs = [e.text for e in elem.findall("k_ele/keb") if e.text]
            rebs = [e.text for e in elem.findall("r_ele/reb") if e.text]
            glosses = [g.text for g in elem.findall("sense/gloss") if g.text]
            pos = sorted({p.text for p in elem.findall("sense/pos") if p.text})
            pri = [p.text for p in elem.findall("k_ele/ke_pri") + elem.findall("r_ele/re_pri") if p.text]
            rank = 99
            for tag in pri:
                if tag in ("ichi1", "news1", "spec1"):
                    rank = min(rank, 0)
                elif tag.startswith("nf") and tag[2:].isdigit():
                    rank = min(rank, int(tag[2:]))
            keys = list(dict.fromkeys(kebs + rebs))
            reading = rebs[0] if rebs else None
            gloss = "; ".join(glosses[:3]) or None
            pos_text = ", ".join(pos)
            for key in keys:
                batch.append((key, reading, gloss, pos_text, rank))
            elem.clear()
            if len(batch) >= 5000:
                conn.executemany(
                    "INSERT INTO entries (term, reading, gloss, pos, priority) VALUES (?, ?, ?, ?, ?)",
                    batch,
                )
                inserted += len(batch)
                batch.clear()
    if batch:
        conn.executemany(
            "INSERT INTO entries (term, reading, gloss, pos, priority) VALUES (?, ?, ?, ?, ?)",
            batch,
        )
        inserted += len(batch)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_entries_term ON entries(term)")
    conn.commit()
    conn.close()
    return inserted


if __name__ == "__main__":
    paths = AppPaths()
    total = build_dictionary(paths.jmdict_gz, paths.dictionary_db)
    print(f"dicionario: {total} linhas em {paths.dictionary_db}")
