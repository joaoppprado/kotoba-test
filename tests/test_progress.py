from __future__ import annotations

from datetime import date

from app import db, progress


def make_db(tmp_path):
    conn = db.connect(tmp_path / "app.db")
    db.init_db(conn)
    return conn


def log(conn, day, minutes, category="reading"):
    progress.add_log(conn, date.fromisoformat(day), category, minutes)


def test_week_minutes_and_buckets(tmp_path):
    conn = make_db(tmp_path)
    log(conn, "2026-12-08", 10)
    log(conn, "2026-12-09", 5)
    log(conn, "2026-12-01", 20)
    assert progress.week_minutes(conn, date(2026, 12, 9)) == 15
    buckets = progress.weekly_minutes(conn, weeks=2, day=date(2026, 12, 9))
    assert [b["value"] for b in buckets] == [20, 15]
    assert buckets[1]["label"] == "07/12"


def test_streak(tmp_path):
    conn = make_db(tmp_path)
    today = date(2026, 12, 9)
    log(conn, "2026-12-09", 10)
    log(conn, "2026-12-08", 10)
    log(conn, "2026-12-07", 10)
    assert progress.streak(conn, today) == 3
    log_id = conn.execute("SELECT id FROM study_logs WHERE date='2026-12-09'").fetchone()[0]
    progress.delete_log(conn, log_id)
    assert progress.streak(conn, today) == 2
    conn.execute("DELETE FROM study_logs")
    conn.commit()
    assert progress.streak(conn, today) == 0


def test_vocab_timeline(tmp_path):
    conn = make_db(tmp_path)
    events = [
        ("a", "known", "2026-12-01T10:00:00+00:00"),
        ("b", "known", "2026-12-01T11:00:00+00:00"),
        ("a", "ignored", "2026-12-02T10:00:00+00:00"),
        ("c", "known", "2026-12-03T10:00:00+00:00"),
    ]
    for lemma, status, when in events:
        conn.execute(
            "INSERT INTO knowledge_events (lemma_norm, status, origin, created_at) VALUES (?, ?, 'manual', ?)",
            (lemma, status, when),
        )
    conn.commit()
    timeline = progress.vocab_timeline(conn, base_terms={f"base{i}" for i in range(10)})
    assert timeline == [
        {"label": "01/12", "value": 12},
        {"label": "02/12", "value": 11},
        {"label": "03/12", "value": 12},
    ]


def test_coverage_weeks(tmp_path):
    conn = make_db(tmp_path)
    for url, consumed, coverage in [
        ("u1", "2026-12-01T10:00:00+00:00", 50.0),
        ("u2", "2026-12-08T10:00:00+00:00", 80.0),
        ("u3", "2026-12-09T10:00:00+00:00", 60.0),
    ]:
        conn.execute(
            "INSERT INTO materials (kind, url, title, watched, consumed_at, consumed_coverage, created_at, updated_at) "
            "VALUES ('video', ?, 'm', 1, ?, ?, 'x', 'x')",
            (url, consumed, coverage),
        )
    conn.commit()
    weeks = progress.coverage_weeks(conn)
    assert [w["label"] for w in weeks] == ["30/11", "07/12"]
    assert [w["value"] for w in weeks] == [50.0, 70.0]


def test_summary(tmp_path):
    conn = make_db(tmp_path)
    conn.execute(
        "INSERT INTO word_knowledge (lemma_norm, display, status, origin, created_at, updated_at) "
        "VALUES ('猫', '猫', 'known', 'manual', 'x', 'x')"
    )
    conn.execute(
        "INSERT INTO materials (kind, url, title, watched, consumed_at, consumed_coverage, created_at, updated_at) "
        "VALUES ('video', 'u1', 'm', 1, '2026-12-08T10:00:00+00:00', 80.0, 'x', 'x')"
    )
    log(conn, date.today().isoformat(), 30)
    log(conn, "2020-01-01", 100)
    conn.commit()
    result = progress.summary(conn, base_terms={f"base{i}" for i in range(100)})
    assert result["known"] == 101
    assert result["consumed"] == 1
    assert result["avg_coverage"] == 80.0
    assert result["minutes_4w"] == 30
