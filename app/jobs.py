from __future__ import annotations

import sqlite3
import time
from pathlib import Path

from sudachipy import dictionary

from . import db, discovery, service
from .analyze import analyze_text
from .config import load_base_terms
from .dictionary import open_dictionary
from .knowledge import Knowledge
from .subtitles import SubtitleUnavailable, fetch_youtube


def run_jobs(db_path: Path, dictionary_db: Path, base_words_path: Path,
             job_ids: list[int], band_limits: tuple[float, float] = (88.0, 96.0),
             subtitle_fetcher=fetch_youtube) -> None:
    conn = db.connect(db_path)
    lookup = open_dictionary(dictionary_db)
    tokenizer = dictionary.Dictionary(dict="core").tokenizer()
    base = load_base_terms(base_words_path)
    try:
        for index, job_id in enumerate(job_ids):
            if index:
                _pause()
            job = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
            if not job or job["status"] != "pending":
                continue
            material_id = job["ref_id"]
            conn.execute(
                "UPDATE jobs SET status='running', started_at=?, progress=0 WHERE id=?",
                (db.now_iso(), job_id),
            )
            conn.commit()
            material = conn.execute("SELECT * FROM materials WHERE id = ?", (material_id,)).fetchone()
            if not material:
                conn.execute("UPDATE jobs SET status='failed', error='material removido', finished_at=? WHERE id=?",
                             (db.now_iso(), job_id))
                conn.commit()
                continue
            if discovery.latest_analysis(conn, material_id):
                conn.execute("UPDATE jobs SET status='done', progress=100, finished_at=? WHERE id=?",
                             (db.now_iso(), job_id))
                conn.commit()
                continue
            try:
                pair = discovery.subtitle_text(conn, material_id)
                if pair:
                    text, origin = pair
                elif material["kind"] == "video" and material["external_id"]:
                    text, origin = subtitle_fetcher(material["external_id"])
                    discovery.save_subtitle(conn, material_id, text, origin)
                else:
                    raise SubtitleUnavailable("sem texto para analisar")
                knowledge = Knowledge.from_db(conn, base)
                result = analyze_text(text, tokenizer, lookup, knowledge, band_limits)
                service.save_analysis(conn, result, material_id)
                conn.execute(
                    "UPDATE jobs SET status='done', progress=100, finished_at=? WHERE id=?",
                    (db.now_iso(), job_id),
                )
                conn.commit()
            except SubtitleUnavailable:
                conn.execute(
                    "UPDATE materials SET subtitle_status='none', updated_at=? WHERE id=?",
                    (db.now_iso(), material_id),
                )
                conn.execute(
                    "UPDATE jobs SET status='failed', error='sem_legenda', finished_at=? WHERE id=?",
                    (db.now_iso(), job_id),
                )
                conn.commit()
            except Exception:
                conn.execute(
                    "UPDATE jobs SET status='failed', error='erro', finished_at=? WHERE id=?",
                    (db.now_iso(), job_id),
                )
                conn.commit()
    finally:
        conn.close()


def _pause(seconds: float = 0.4) -> None:
    time.sleep(seconds)
