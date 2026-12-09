from __future__ import annotations

from app import db, discovery, ranking


def make_db(tmp_path):
    conn = db.connect(tmp_path / "app.db")
    db.init_db(conn)
    return conn


def add_material(conn, url, subtitle="manual", feedback=None, source_id=None, duration=None):
    cur = conn.execute(
        "INSERT INTO materials (kind, url, title, subtitle_status, feedback, source_id, "
        "duration_seconds, published_at, created_at, updated_at) "
        "VALUES ('video', ?, ?, ?, ?, ?, ?, '2026-12-01', 'x', 'x')",
        (url, url, subtitle, feedback, source_id, duration),
    )
    return int(cur.lastrowid)


def add_analysis(conn, material_id, coverage):
    cur = conn.execute(
        "INSERT INTO analyses (input_hash, origin, material_id, text, text_chars, token_count, "
        "known_tokens, unknown_tokens, ignored_tokens, neutral_tokens, coverage_pct, "
        "lexical_coverage_pct, band, created_at) "
        "VALUES ('h', 'material', ?, 't', 1, 1, 1, 0, 0, 0, ?, 50, 'ideal', 'x')",
        (material_id, coverage),
    )
    return int(cur.lastrowid)


def add_word(conn, analysis_id, lemma, occurrences):
    conn.execute(
        "INSERT INTO analysis_words (analysis_id, lemma, display, occurrences, state) "
        "VALUES (?, ?, ?, ?, 'unknown')",
        (analysis_id, lemma, lemma, occurrences),
    )


def material(conn, material_id):
    return conn.execute("SELECT * FROM materials WHERE id = ?", (material_id,)).fetchone()


def test_score_components(tmp_path):
    conn = make_db(tmp_path)
    mid = add_material(conn, "a")
    aid = add_analysis(conn, mid, 92)
    add_word(conn, aid, "猫", 3)
    add_word(conn, aid, "犬", 1)
    result = ranking.score(conn, material(conn, mid), aid, 92)
    assert result["coverage"] == 100
    assert result["repetition"] == 50
    assert result["quality"] == 100
    assert result["total"] == 85.0
    assert result["reasons"]


def test_band_penalty(tmp_path):
    conn = make_db(tmp_path)
    mid = add_material(conn, "a")
    aid = add_analysis(conn, mid, 70)
    add_word(conn, aid, "猫", 3)
    add_word(conn, aid, "犬", 1)
    result = ranking.score(conn, material(conn, mid), aid, 70)
    assert result["coverage"] == 46
    assert result["total"] == 52.6


def test_feedback_adjusts(tmp_path):
    conn = make_db(tmp_path)
    mid = add_material(conn, "a", feedback="hard")
    aid = add_analysis(conn, mid, 92)
    add_word(conn, aid, "猫", 3)
    add_word(conn, aid, "犬", 1)
    hard = ranking.score(conn, material(conn, mid), aid, 92)["total"]
    conn.execute("UPDATE materials SET feedback='easy' WHERE id=?", (mid,))
    easy = ranking.score(conn, material(conn, mid), aid, 92)["total"]
    conn.execute("UPDATE materials SET feedback='good' WHERE id=?", (mid,))
    good = ranking.score(conn, material(conn, mid), aid, 92)["total"]
    assert hard == 55.0
    assert easy == 75.0
    assert good == 85.0


def test_source_adjustment_is_clamped(tmp_path):
    conn = make_db(tmp_path)
    conn.execute(
        "INSERT INTO sources (kind, name, url, enabled, created_at, last_status) "
        "VALUES ('youtube_channel', 'Canal', 'https://y', 1, 'x', 'never')"
    )
    add_material(conn, "b", feedback="hard", source_id=1)
    add_material(conn, "c", feedback="easy", source_id=1)
    mid = add_material(conn, "a", source_id=1)
    aid = add_analysis(conn, mid, 92)
    add_word(conn, aid, "猫", 3)
    add_word(conn, aid, "犬", 1)
    result = ranking.score(conn, material(conn, mid), aid, 92)
    assert result["source"] == -10
    assert result["total"] == 75.0


def test_feed_orders_by_ranking_and_feedback_changes_it(tmp_path):
    conn = make_db(tmp_path)
    mid_a = add_material(conn, "A")
    aid_a = add_analysis(conn, mid_a, 92)
    add_word(conn, aid_a, "猫", 3)
    add_word(conn, aid_a, "犬", 1)
    mid_b = add_material(conn, "B")
    aid_b = add_analysis(conn, mid_b, 92)
    add_word(conn, aid_b, "犬", 5)

    titles = [c["material"]["title"] for c in discovery.feed(conn)["analyzed"]]
    assert titles == ["B", "A"]

    conn.execute("UPDATE materials SET feedback='hard' WHERE id=?", (mid_b,))
    conn.commit()
    titles = [c["material"]["title"] for c in discovery.feed(conn)["analyzed"]]
    assert titles == ["A", "B"]
