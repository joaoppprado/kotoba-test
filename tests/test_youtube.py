from __future__ import annotations

import httpx
import pytest

from app import db, youtube
from app.youtube import YouTubeError


def make_db(tmp_path):
    conn = db.connect(tmp_path / "app.db")
    db.init_db(conn)
    return conn


def handler(calls):
    def handle(request: httpx.Request) -> httpx.Response:
        calls.append(request.url.path)
        if request.url.path.endswith("/search"):
            return httpx.Response(200, json={"items": [
                {"id": {"videoId": "aaaaaaaaaaa"}, "snippet": {
                    "title": "Vídeo A", "channelTitle": "Canal",
                    "publishedAt": "2026-12-01T10:00:00Z",
                    "thumbnails": {"high": {"url": "https://img/a.jpg"}},
                }},
                {"id": {"videoId": "bbbbbbbbbbb"}, "snippet": {
                    "title": "Vídeo B", "channelTitle": "Canal",
                    "publishedAt": "2026-12-02T10:00:00Z",
                    "thumbnails": {"default": {"url": "https://img/b.jpg"}},
                }},
            ]})
        if request.url.path.endswith("/videos"):
            return httpx.Response(200, json={"items": [
                {"id": "aaaaaaaaaaa", "contentDetails": {"duration": "PT10M5S"}},
                {"id": "bbbbbbbbbbb", "contentDetails": {"duration": "PT1H2M3S"}},
            ]})
        return httpx.Response(404)

    return handle


def test_search_parses_and_caches(tmp_path):
    conn = make_db(tmp_path)
    calls = []
    http = httpx.Client(transport=httpx.MockTransport(handler(calls)))
    results = youtube.search(conn, "japonês", http, "chave")
    assert [r["video_id"] for r in results] == ["aaaaaaaaaaa", "bbbbbbbbbbb"]
    assert results[0]["duration"] == 605
    assert results[1]["duration"] == 3723
    assert results[0]["thumbnail"] == "https://img/a.jpg"
    youtube.search(conn, "japonês", http, "chave")
    assert calls.count("/youtube/v3/search") == 1


def test_quota_error(tmp_path):
    conn = make_db(tmp_path)

    def quota(request):
        return httpx.Response(403, json={"error": {"errors": [{"reason": "quotaExceeded"}]}})

    with pytest.raises(YouTubeError) as exc:
        youtube.search(conn, "x", httpx.Client(transport=httpx.MockTransport(quota)), "chave")
    assert exc.value.code == "quota"


def test_no_key(tmp_path):
    conn = make_db(tmp_path)
    with pytest.raises(YouTubeError) as exc:
        youtube.search(conn, "x", httpx.Client(), "")
    assert exc.value.code == "sem_chave"


def test_parse_duration():
    assert youtube.parse_duration("PT1H2M3S") == 3723
    assert youtube.parse_duration("PT45S") == 45
    assert youtube.parse_duration(None) is None
