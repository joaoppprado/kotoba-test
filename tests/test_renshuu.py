from __future__ import annotations

import httpx
import pytest

from app import db, renshuu
from app.renshuu import RenshuuClient, RenshuuError

USAGE = {"calls_today": 1, "daily_allowance": 500}


def make_db(tmp_path):
    conn = db.connect(tmp_path / "app.db")
    db.init_db(conn)
    return conn


def make_client(handler):
    return RenshuuClient(
        "chave-falsa", http=httpx.Client(transport=httpx.MockTransport(handler)),
        sleep=lambda seconds: None,
    )


def base_handler(request: httpx.Request) -> httpx.Response:
    path = request.url.path
    if path == "/v1/profile":
        return httpx.Response(200, json={
            "studied": {"today_all": 5, "total": 314},
            "streaks": {"vocab": {"days_studied_in_a_row": 3}},
            "level_progress_percs": {"vocab": {"n5": 50}},
            "api_usage": USAGE,
        })
    if path == "/v1/heatmap":
        return httpx.Response(200, json={"heatmap": {"Week 1": {}}, "api_usage": USAGE})
    if path == "/v1/schedule":
        return httpx.Response(200, json={
            "schedules": [
                {"id": 1, "name": "Vocab", "booktype": "vocab", "today": {"review": 10, "new": 2}},
                {"id": 2, "name": "Grammar", "booktype": "grammar", "today": {"review": 3, "new": 0}},
            ],
            "api_usage": USAGE,
        })
    if path == "/v1/schedule/1/list":
        if request.url.params.get("pg") == "2":
            return httpx.Response(200, json={
                "contents": {"pg": 2, "total_pg": 2, "terms": [
                    {"id": 13, "kanji_full": "学生", "hiragana_full": "がくせい",
                     "user_data": {"mastery_avg_perc": 80}},
                ]},
                "api_usage": USAGE,
            })
        return httpx.Response(200, json={
            "contents": {"pg": 1, "total_pg": 2, "terms": [
                {"id": 11, "kanji_full": "猫", "hiragana_full": "ねこ",
                 "user_data": {"mastery_avg_perc": 75}},
                {"id": 12, "kanji_full": "犬", "hiragana_full": "いぬ",
                 "user_data": {"mastery_avg_perc": 50}},
            ]},
            "api_usage": USAGE,
        })
    if path == "/v1/schedule/2/list":
        return httpx.Response(200, json={
            "contents": {"pg": 1, "total_pg": 1, "terms": [
                {"id": 14, "kanji_full": None, "hiragana_full": "ながら",
                 "user_data": {"mastery_avg_perc": 90}},
            ]},
            "api_usage": USAGE,
        })
    return httpx.Response(404, json={"error": "not found"})


def test_sync_paginates_and_respects_threshold(tmp_path):
    conn = make_db(tmp_path)
    counts = make_client(base_handler).sync(conn, threshold=70)
    assert counts["schedules"] == 2
    assert counts["terms"] == 4
    assert counts["known"] == 3
    profile = conn.execute("SELECT * FROM renshuu_profile_cache").fetchone()
    assert (profile["today_all"], profile["total_studied"], profile["streak_days"]) == (5, 314, 3)
    usage = conn.execute("SELECT * FROM renshuu_usage_cache").fetchone()
    assert (usage["calls_today"], usage["daily_allowance"]) == (1, 500)
    assert conn.execute("SELECT SUM(reviews_today) FROM renshuu_schedule_cache").fetchone()[0] == 13
    known = {
        row["lemma_norm"]
        for row in conn.execute("SELECT lemma_norm FROM word_knowledge WHERE origin = 'renshuu'")
    }
    assert known == {"猫", "学生", "ながら"}


def test_rebuild_from_cache_changes_threshold_without_api(tmp_path):
    conn = make_db(tmp_path)
    make_client(base_handler).sync(conn, threshold=70)
    renshuu.rebuild_knowledge(conn, 50)
    conn.commit()
    known = {
        row["lemma_norm"]
        for row in conn.execute("SELECT lemma_norm FROM word_knowledge WHERE origin = 'renshuu'")
    }
    assert "犬" in known


def test_auth_error(tmp_path):
    def unauthorized(request):
        return httpx.Response(401, json={"error": "Unauthorized"})

    with pytest.raises(RenshuuError) as exc:
        make_client(unauthorized).test_connection()
    assert exc.value.code == "auth"
