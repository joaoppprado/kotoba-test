from __future__ import annotations

import json

from app import db, discovery
from app.jobs import run_jobs
from app.subtitles import SubtitleUnavailable


def setup(tmp_path):
    conn = db.connect(tmp_path / "app.db")
    db.init_db(conn)
    base = tmp_path / "base.json"
    base.write_text(json.dumps([{"keys": ["は", "が", "を", "です"], "display": "base"}], ensure_ascii=False), encoding="utf-8")
    conn.execute(
        "INSERT INTO materials (kind, url, title, created_at, updated_at) VALUES ('video', 'https://x/1', 'Vídeo', 'x', 'x')"
    )
    conn.commit()
    material_id = conn.execute("SELECT id FROM materials").fetchone()[0]
    return conn, base, material_id


def test_run_jobs_with_pasted_subtitle(tmp_path):
    conn, base, material_id = setup(tmp_path)
    discovery.save_subtitle(conn, material_id, "私は猫が好きです。", "pasted")
    job_ids = discovery.enqueue_analysis(conn, material_id)
    assert len(job_ids) == 1
    run_jobs(tmp_path / "app.db", tmp_path / "missing.db", base, job_ids)
    conn = db.connect(tmp_path / "app.db")
    job = conn.execute("SELECT status FROM jobs WHERE id=?", (job_ids[0],)).fetchone()
    analysis = conn.execute("SELECT * FROM analyses WHERE material_id=?", (material_id,)).fetchone()
    assert job["status"] == "done"
    assert analysis is not None
    assert analysis["coverage_pct"] is not None


def test_run_jobs_without_subtitle_fails_gracefully(tmp_path):
    conn, base, material_id = setup(tmp_path)
    conn.execute("UPDATE materials SET external_id='abc12345678' WHERE id=?", (material_id,))
    conn.commit()
    job_ids = discovery.enqueue_analysis(conn, material_id)

    def unavailable(video_id):
        raise SubtitleUnavailable("sem legenda")

    run_jobs(tmp_path / "app.db", tmp_path / "missing.db", base, job_ids, subtitle_fetcher=unavailable)
    conn = db.connect(tmp_path / "app.db")
    job = conn.execute("SELECT status, error FROM jobs WHERE id=?", (job_ids[0],)).fetchone()
    material = conn.execute("SELECT subtitle_status FROM materials WHERE id=?", (material_id,)).fetchone()
    assert (job["status"], job["error"]) == ("failed", "sem_legenda")
    assert material["subtitle_status"] == "none"
