from __future__ import annotations

import httpx
import pytest

from app import db
from app.wanikani import WaniKaniClient, WaniKaniError


def make_db(tmp_path):
    conn = db.connect(tmp_path / "app.db")
    db.init_db(conn)
    return conn


def make_client(handler):
    return WaniKaniClient(
        "token-falso", http=httpx.Client(transport=httpx.MockTransport(handler)),
        sleep=lambda seconds: None,
    )


def base_handler(request: httpx.Request) -> httpx.Response:
    path = request.url.path
    if path == "/v2/user":
        return httpx.Response(200, json={"data": {"username": "tester", "level": 3}})
    if path == "/v2/subjects":
        if request.url.params.get("page_after_id"):
            return httpx.Response(200, json={
                "data": [{"id": 3, "data": {"type": "kana_vocabulary", "characters": "いる", "slug": "いる", "level": 1}}],
                "pages": {"next_url": None},
            })
        return httpx.Response(200, json={
            "data": [
                {"id": 1, "data": {"type": "vocabulary", "characters": "猫", "slug": "cat", "level": 1}},
                {"id": 2, "data": {"type": "vocabulary", "characters": "犬", "slug": "dog", "level": 1}},
            ],
            "pages": {"next_url": "https://api.wanikani.com/v2/subjects?page_after_id=2"},
        })
    if path == "/v2/assignments":
        return httpx.Response(200, json={
            "data": [
                {"data": {"subject_id": 1, "srs_stage": 6}},
                {"data": {"subject_id": 2, "srs_stage": 4}},
                {"data": {"subject_id": 3, "srs_stage": 7}},
            ],
            "pages": {"next_url": None},
        })
    if path == "/v2/summary":
        return httpx.Response(200, json={
            "data": {"reviews": [{"available_at": "2026-12-08T19:00:00Z", "subject_ids": [1, 2]}],
                     "lessons": [{"available_at": "2026-12-08T18:00:00Z", "subject_ids": [3]}]},
        })
    return httpx.Response(404, json={"error": "not found"})


def test_sync_paginates_and_marks_guru_plus(tmp_path):
    conn = make_db(tmp_path)
    client = make_client(base_handler)
    counts = client.sync(conn)
    assert counts == {"subjects": 3, "assignments": 3, "guru_words": 2, "reviews": 2, "lessons": 1}
    known = {row["lemma_norm"] for row in conn.execute("SELECT lemma_norm FROM word_knowledge WHERE origin='wanikani'")}
    assert known == {"猫", "いる"}
    summary = conn.execute("SELECT * FROM wanikani_summary_cache").fetchone()
    assert summary["reviews_available"] == 2
    assert summary["lessons_available"] == 1


def test_sync_does_not_override_ignored(tmp_path):
    conn = make_db(tmp_path)
    db.set_setting(conn, "manual", "1")
    conn.execute(
        "INSERT INTO word_knowledge (lemma_norm, display, reading, status, origin, created_at, updated_at) "
        "VALUES ('猫', '猫', NULL, 'ignored', 'manual', 'x', 'x')"
    )
    conn.commit()
    make_client(base_handler).sync(conn)
    row = conn.execute("SELECT status, origin FROM word_knowledge WHERE lemma_norm='猫'").fetchone()
    assert (row["status"], row["origin"]) == ("ignored", "manual")


def test_auth_error_keeps_cache(tmp_path):
    conn = make_db(tmp_path)
    make_client(base_handler).sync(conn)
    before = conn.execute("SELECT reviews_available FROM wanikani_summary_cache").fetchone()[0]

    def unauthorized(request):
        return httpx.Response(401, json={"error": "Unauthorized"})

    with pytest.raises(WaniKaniError) as exc:
        make_client(unauthorized).sync(conn)
    assert exc.value.code == "auth"
    after = conn.execute("SELECT reviews_available FROM wanikani_summary_cache").fetchone()[0]
    assert after == before


def test_sync_records_knowledge_events_without_churn(tmp_path):
    conn = make_db(tmp_path)
    make_client(base_handler).sync(conn)
    first = conn.execute("SELECT COUNT(*) FROM knowledge_events WHERE origin='wanikani'").fetchone()[0]
    assert first == 2
    make_client(base_handler).sync(conn)
    second = conn.execute("SELECT COUNT(*) FROM knowledge_events WHERE origin='wanikani'").fetchone()[0]
    assert second == first


def test_rate_limit_retries(tmp_path):
    calls = {"n": 0}

    def handler(request):
        if request.url.path == "/v2/user":
            calls["n"] += 1
            if calls["n"] == 1:
                return httpx.Response(429, headers={"Retry-After": "0"})
        return base_handler(request)

    user = make_client(handler).test_connection()
    assert user["username"] == "tester"
    assert calls["n"] == 2
