from __future__ import annotations

import html
import json
import re
import sqlite3
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

import feedparser
import httpx

from . import ranking

USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) kotoba/0.1"
MAX_ITEMS = 12
NS = {
    "atom": "http://www.w3.org/2005/Atom",
    "yt": "http://www.youtube.com/xml/schemas/2015",
    "media": "http://search.yahoo.com/mrss/",
}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def youtube_video_id(url: str) -> str | None:
    match = re.search(r"(?:v=|youtu\.be/|/shorts/|/embed/)([\w-]{11})", url)
    return match.group(1) if match else None


def strip_html(value: str | None) -> str:
    if not value:
        return ""
    text = re.sub(r"<script.*?</script>", " ", value, flags=re.S | re.I)
    text = re.sub(r"<style.*?</style>", " ", text, flags=re.S | re.I)
    text = re.sub(r"<[^>]+>", " ", text)
    return " ".join(html.unescape(text).split())


def _iso(value) -> str | None:
    if not value:
        return None
    try:
        return datetime(*value[:6], tzinfo=timezone.utc).isoformat(timespec="seconds")
    except Exception:
        return None


def resolve_channel_id(url: str, http: httpx.Client) -> str:
    match = re.search(r"/channel/(UC[\w-]{20,24})", url)
    if match:
        return match.group(1)
    handle = re.search(r"@([\w.-]+)", url)
    if handle:
        response = http.get(
            f"https://www.youtube.com/@{handle.group(1)}",
            headers={"User-Agent": USER_AGENT}, follow_redirects=True, timeout=20,
        )
        if response.status_code != 200:
            raise ValueError("canal do YouTube não encontrado")
        found = re.search(r'"channelId":"(UC[\w-]{20,24})"', response.text)
        if found:
            return found.group(1)
    raise ValueError("URL de canal inválida; use /channel/UC... ou /@handle")


def add_source(conn: sqlite3.Connection, kind: str, name: str, url: str,
               http: httpx.Client) -> int:
    url = url.strip()
    if not url.startswith("http://") and not url.startswith("https://"):
        raise ValueError("URL inválida")
    channel_id = None
    if kind == "youtube_channel":
        if "youtube.com" not in url and "youtu.be" not in url:
            raise ValueError("URL do YouTube inválida")
        channel_id = resolve_channel_id(url, http)
        name = name.strip() or url.rstrip("/").split("/")[-1].lstrip("@")
    else:
        kind = "rss"
        name = name.strip() or url.split("//")[-1].split("/")[0]
    try:
        cur = conn.execute(
            "INSERT INTO sources (kind, name, url, channel_id, enabled, created_at, last_status) "
            "VALUES (?, ?, ?, ?, 1, ?, 'never')",
            (kind, name, url, channel_id, _now()),
        )
    except sqlite3.IntegrityError as exc:
        raise ValueError("esta fonte já existe") from exc
    conn.commit()
    return int(cur.lastrowid)


def list_sources(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT s.*, (SELECT COUNT(*) FROM materials m WHERE m.source_id = s.id) AS materials "
        "FROM sources s ORDER BY s.enabled DESC, s.name COLLATE NOCASE"
    ).fetchall()


def toggle_source(conn: sqlite3.Connection, source_id: int) -> None:
    conn.execute("UPDATE sources SET enabled = 1 - enabled WHERE id = ?", (source_id,))
    conn.commit()


def remove_source(conn: sqlite3.Connection, source_id: int) -> None:
    rows = conn.execute(
        "SELECT id, saved, watched FROM materials WHERE source_id = ?", (source_id,)
    ).fetchall()
    for row in rows:
        if row["saved"] or row["watched"]:
            conn.execute(
                "UPDATE materials SET source_id = NULL, updated_at = ? WHERE id = ?",
                (_now(), row["id"]),
            )
        else:
            conn.execute("DELETE FROM jobs WHERE ref_id = ?", (row["id"],))
            conn.execute("DELETE FROM analyses WHERE material_id = ?", (row["id"],))
            conn.execute("DELETE FROM materials WHERE id = ?", (row["id"],))
    conn.execute("DELETE FROM sources WHERE id = ?", (source_id,))
    conn.commit()


def _parse_youtube(content: bytes) -> list[dict]:
    root = ET.fromstring(content)
    items = []
    for entry in root.findall("atom:entry", NS):
        video_id = entry.findtext("yt:videoId", namespaces=NS)
        if not video_id:
            continue
        thumbnail = None
        group = entry.find("media:group", NS)
        if group is not None:
            thumb = group.find("media:thumbnail", NS)
            if thumb is not None:
                thumbnail = thumb.get("url")
        items.append({
            "url": f"https://www.youtube.com/watch?v={video_id}",
            "external_id": video_id,
            "title": entry.findtext("atom:title", namespaces=NS) or "(sem título)",
            "author": entry.findtext("atom:author/atom:name", namespaces=NS),
            "thumbnail": thumbnail,
            "published_at": entry.findtext("atom:published", namespaces=NS),
            "text": "",
        })
    return items


def _parse_rss(content: bytes) -> list[dict]:
    parsed = feedparser.parse(content)
    items = []
    for entry in parsed.entries:
        link = entry.get("link")
        if not link:
            continue
        if entry.get("content"):
            raw = entry.content[0].get("value", "")
        else:
            raw = entry.get("summary", "")
        items.append({
            "url": link,
            "external_id": entry.get("id") or link,
            "title": entry.get("title") or "(sem título)",
            "author": entry.get("author"),
            "thumbnail": None,
            "published_at": _iso(entry.get("published_parsed") or entry.get("updated_parsed")),
            "text": strip_html(raw),
        })
    return items


def upsert_material(conn: sqlite3.Connection, source_id: int | None, kind: str,
                    item: dict) -> int:
    now = _now()
    conn.execute(
        """
        INSERT INTO materials (source_id, kind, url, external_id, title, author, thumbnail_url,
            duration_seconds, published_at, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(url) DO UPDATE SET
            title = excluded.title,
            author = COALESCE(excluded.author, materials.author),
            thumbnail_url = COALESCE(excluded.thumbnail_url, materials.thumbnail_url),
            duration_seconds = COALESCE(excluded.duration_seconds, materials.duration_seconds),
            published_at = COALESCE(excluded.published_at, materials.published_at),
            source_id = COALESCE(excluded.source_id, materials.source_id),
            updated_at = excluded.updated_at
        """,
        (source_id, kind, item["url"], item.get("external_id"), item["title"],
         item.get("author"), item.get("thumbnail"), item.get("duration"),
         item.get("published_at"), now, now),
    )
    row = conn.execute("SELECT id FROM materials WHERE url = ?", (item["url"],)).fetchone()
    material_id = int(row["id"])
    text = item.get("text") or ""
    if text and len(text) >= 120:
        conn.execute(
            "INSERT INTO subtitles (material_id, origin, language, text, char_count, fetched_at) "
            "VALUES (?, 'rss', 'ja', ?, ?, ?) ON CONFLICT(material_id, origin) DO UPDATE SET "
            "text=excluded.text, char_count=excluded.char_count, fetched_at=excluded.fetched_at",
            (material_id, text, len(text), now),
        )
        conn.execute(
            "UPDATE materials SET subtitle_status='rss', updated_at=? WHERE id=?",
            (now, material_id),
        )
    return material_id


def fetch_source(conn: sqlite3.Connection, source: sqlite3.Row, http: httpx.Client) -> int:
    try:
        if source["kind"] == "youtube_channel":
            if not source["channel_id"]:
                raise ValueError("canal sem id")
            url = f"https://www.youtube.com/feeds/videos.xml?channel_id={source['channel_id']}"
        else:
            url = source["url"]
        response = http.get(url, headers={"User-Agent": USER_AGENT}, follow_redirects=True, timeout=30)
        if response.status_code != 200:
            raise ValueError(f"resposta {response.status_code}")
        if source["kind"] == "youtube_channel":
            items = _parse_youtube(response.content)
            kind = "video"
        else:
            items = _parse_rss(response.content)
            kind = "text"
        count = 0
        for item in items[:MAX_ITEMS]:
            upsert_material(conn, source["id"], kind, item)
            count += 1
        conn.execute(
            "UPDATE sources SET last_fetch_at=?, last_status='ok', last_error=NULL WHERE id=?",
            (_now(), source["id"]),
        )
        conn.commit()
        return count
    except Exception as exc:
        message = str(exc)[:160] or type(exc).__name__
        conn.execute(
            "UPDATE sources SET last_fetch_at=?, last_status='error', last_error=? WHERE id=?",
            (_now(), message, source["id"]),
        )
        conn.commit()
        return 0


def fetch_all(conn: sqlite3.Connection, http: httpx.Client) -> dict:
    rows = conn.execute("SELECT * FROM sources WHERE enabled = 1").fetchall()
    total = 0
    errors = 0
    for source in rows:
        got = fetch_source(conn, source, http)
        total += got
        if got == 0 and conn.execute("SELECT last_status FROM sources WHERE id=?", (source["id"],)).fetchone()[0] == "error":
            errors += 1
    return {"sources": len(rows), "materials": total, "errors": errors}


def enqueue_analysis(
    conn: sqlite3.Connection, material_id: int | None = None, force: bool = False
) -> list[int]:
    params: list = []
    where = ""
    if material_id is not None:
        where = "AND m.id = ?"
        params.append(material_id)
    params.append(1 if force else 0)
    rows = conn.execute(
        f"""
        SELECT m.id FROM materials m
        WHERE m.watched = 0 {where}
          AND (m.subtitle_status != 'none' OR ?)
          AND NOT EXISTS (SELECT 1 FROM analyses a WHERE a.material_id = m.id)
          AND NOT EXISTS (
              SELECT 1 FROM jobs j WHERE j.ref_id = m.id AND j.kind = 'analyze_material'
                AND j.status IN ('pending', 'running')
          )
        """,
        params,
    ).fetchall()
    ids = []
    for row in rows:
        cur = conn.execute(
            "INSERT INTO jobs (kind, ref_id, status, created_at) VALUES ('analyze_material', ?, 'pending', ?)",
            (row["id"], _now()),
        )
        ids.append(int(cur.lastrowid))
    conn.commit()
    return ids


def job_counts(conn: sqlite3.Connection) -> dict:
    rows = conn.execute("SELECT status, COUNT(*) AS n FROM jobs GROUP BY status").fetchall()
    counts = {row["status"]: row["n"] for row in rows}
    return {
        "pending": counts.get("pending", 0),
        "running": counts.get("running", 0),
        "done": counts.get("done", 0),
        "failed": counts.get("failed", 0),
    }


def latest_analysis(conn: sqlite3.Connection, material_id: int) -> sqlite3.Row | None:
    return conn.execute(
        "SELECT * FROM analyses WHERE material_id = ? ORDER BY id DESC LIMIT 1", (material_id,)
    ).fetchone()


def top_words(conn: sqlite3.Connection, analysis_id: int, limit: int = 3) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT aw.lemma, aw.display, aw.reading, aw.gloss, aw.occurrences FROM analysis_words aw "
        "WHERE aw.analysis_id = ? AND aw.state = 'unknown' "
        "AND NOT EXISTS (SELECT 1 FROM word_knowledge wk "
        "                WHERE wk.lemma_norm = aw.lemma AND wk.status IN ('known', 'ignored')) "
        "ORDER BY aw.occurrences DESC, aw.lemma LIMIT ?",
        (analysis_id, limit),
    ).fetchall()


def feed(conn: sqlite3.Connection, *, source_id: int | None = None,
         coverage_min: float | None = None, coverage_max: float | None = None,
         duration_max: int | None = None, subtitle: str | None = None,
         saved: bool = False, watched: bool = False, no_analysis: bool = False,
         band_limits: tuple[float, float] = (88.0, 96.0), sort: str = "ranking") -> dict:
    clauses = ["m.watched = ?"]
    params: list = [1 if watched else 0]
    if source_id:
        clauses.append("m.source_id = ?")
        params.append(source_id)
    if subtitle:
        clauses.append("m.subtitle_status = ?")
        params.append(subtitle)
    if saved:
        clauses.append("m.saved = 1")
    if duration_max:
        clauses.append("(m.duration_seconds IS NULL OR m.duration_seconds <= ?)")
        params.append(duration_max)
    base = " AND ".join(clauses)

    analysis_clauses = [base]
    analysis_params = list(params)
    if coverage_min is not None:
        analysis_clauses.append("a.coverage_pct >= ?")
        analysis_params.append(coverage_min)
    if coverage_max is not None:
        analysis_clauses.append("a.coverage_pct <= ?")
        analysis_params.append(coverage_max)

    analyzed = []
    if not no_analysis:
        rows = conn.execute(
            f"""
            SELECT m.*, s.name AS source_name, a.id AS analysis_id, a.coverage_pct, a.band
            FROM materials m
            LEFT JOIN sources s ON s.id = m.source_id
            JOIN analyses a ON a.id = (
                SELECT id FROM analyses WHERE material_id = m.id ORDER BY id DESC LIMIT 1
            )
            WHERE {' AND '.join(analysis_clauses)}
            ORDER BY m.published_at DESC, m.id DESC
            """,
            analysis_params,
        ).fetchall()
        for row in rows:
            analyzed.append({
                "material": row,
                "words": top_words(conn, row["analysis_id"]),
                "rank": ranking.score(
                    conn, row, row["analysis_id"], row["coverage_pct"], band_limits
                ),
            })
        if sort == "ranking":
            analyzed.sort(key=lambda c: c["material"]["published_at"] or "", reverse=True)
            analyzed.sort(key=lambda c: (
                c["material"]["duration_seconds"]
                if c["material"]["duration_seconds"] is not None else 10**9
            ))
            analyzed.sort(key=lambda c: -c["rank"]["total"])
        elif sort == "coverage":
            analyzed.sort(key=lambda c: -(c["material"]["coverage_pct"] or 0))
        elif sort == "duration":
            analyzed.sort(key=lambda c: (
                c["material"]["duration_seconds"]
                if c["material"]["duration_seconds"] is not None else 10**9
            ))

    unanalyzed = []
    rows = conn.execute(
        f"""
        SELECT m.*, s.name AS source_name
        FROM materials m
        LEFT JOIN sources s ON s.id = m.source_id
        WHERE {' AND '.join([base, 'NOT EXISTS (SELECT 1 FROM analyses a WHERE a.material_id = m.id)'])}
        ORDER BY m.published_at DESC, m.id DESC
        """,
        params,
    ).fetchall()
    unanalyzed = list(rows)
    return {"analyzed": analyzed, "unanalyzed": unanalyzed}


def material_detail(conn: sqlite3.Connection, material_id: int) -> dict | None:
    material = conn.execute(
        "SELECT m.*, s.name AS source_name FROM materials m LEFT JOIN sources s ON s.id = m.source_id WHERE m.id = ?",
        (material_id,),
    ).fetchone()
    if not material:
        return None
    analysis = latest_analysis(conn, material_id)
    words = []
    word_total = 0
    if analysis:
        word_total = conn.execute(
            "SELECT COUNT(*) FROM analysis_words WHERE analysis_id = ?", (analysis["id"],)
        ).fetchone()[0]
        words = conn.execute(
            "SELECT * FROM analysis_words WHERE analysis_id = ? ORDER BY occurrences DESC, lemma LIMIT 200",
            (analysis["id"],),
        ).fetchall()
    subtitle = conn.execute(
        "SELECT * FROM subtitles WHERE material_id = ? ORDER BY id DESC LIMIT 1", (material_id,)
    ).fetchone()
    return {"material": material, "analysis": analysis, "words": words,
            "word_total": word_total, "subtitle": subtitle}


def save_subtitle(conn: sqlite3.Connection, material_id: int, text: str,
                  origin: str = "pasted") -> None:
    now = _now()
    conn.execute(
        "INSERT INTO subtitles (material_id, origin, language, text, char_count, fetched_at) "
        "VALUES (?, ?, 'ja', ?, ?, ?) ON CONFLICT(material_id, origin) DO UPDATE SET "
        "text=excluded.text, char_count=excluded.char_count, fetched_at=excluded.fetched_at",
        (material_id, origin, text, len(text), now),
    )
    conn.execute(
        "UPDATE materials SET subtitle_status=?, updated_at=? WHERE id=?",
        ({"api_manual": "manual", "api_auto": "auto"}.get(origin, origin), now, material_id),
    )
    conn.commit()


def subtitle_text(conn: sqlite3.Connection, material_id: int) -> tuple[str, str] | None:
    row = conn.execute(
        "SELECT text, origin FROM subtitles WHERE material_id = ? ORDER BY id DESC LIMIT 1",
        (material_id,),
    ).fetchone()
    if row and row["text"].strip():
        return row["text"], row["origin"]
    return None


def mark_watched(conn: sqlite3.Connection, material_id: int, watched: bool) -> None:
    if watched:
        analysis = latest_analysis(conn, material_id)
        conn.execute(
            "UPDATE materials SET watched=1, consumed_at=?, consumed_coverage=?, updated_at=? WHERE id=?",
            (_now(), analysis["coverage_pct"] if analysis else None, _now(), material_id),
        )
    else:
        conn.execute(
            "UPDATE materials SET watched=0, consumed_at=NULL, consumed_coverage=NULL, updated_at=? WHERE id=?",
            (_now(), material_id),
        )
    conn.commit()


def toggle_saved(conn: sqlite3.Connection, material_id: int) -> None:
    conn.execute("UPDATE materials SET saved = 1 - saved, updated_at=? WHERE id=?", (_now(), material_id))
    conn.commit()


def seed_curated_sources(conn: sqlite3.Connection, path: Path) -> None:
    from .db import get_setting, set_setting

    if get_setting(conn, "curated_seeded") == "1" or not path.exists():
        return
    data = json.loads(path.read_text(encoding="utf-8"))
    for item in data:
        conn.execute(
            "INSERT INTO sources (kind, name, url, channel_id, enabled, created_at, last_status) "
            "VALUES ('youtube_channel', ?, ?, ?, 0, ?, 'never') "
            "ON CONFLICT(url) DO NOTHING",
            (item["name"], item["url"], item["channel_id"], _now()),
        )
    conn.commit()
    set_setting(conn, "curated_seeded", "1")
