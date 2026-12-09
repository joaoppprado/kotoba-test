from __future__ import annotations

import httpx

from app import db, discovery

from tests.helpers import YOUTUBE_XML

RSS_XML = """<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0"><channel><title>Blog</title>
  <item>
    <title>Post de teste</title>
    <link>https://blog.example/post</link>
    <description>&lt;p&gt;Texto &lt;b&gt;com&lt;/b&gt; tags&lt;/p&gt;</description>
  </item>
</channel></rss>"""


def make_db(tmp_path):
    conn = db.connect(tmp_path / "app.db")
    db.init_db(conn)
    return conn


def test_parse_youtube_feed():
    items = discovery._parse_youtube(YOUTUBE_XML.encode())
    assert items[0]["url"] == "https://www.youtube.com/watch?v=abc12345678"
    assert items[0]["thumbnail"] == "https://img.example/1.jpg"
    assert items[0]["external_id"] == "abc12345678"


def test_parse_rss_feed_strips_html():
    items = discovery._parse_rss(RSS_XML.encode())
    assert items[0]["text"] == "Texto com tags"
    assert items[0]["url"] == "https://blog.example/post"


def test_upsert_dedupes_and_keeps_flags(tmp_path):
    conn = make_db(tmp_path)
    item = {"url": "https://x/1", "title": "A", "external_id": "1", "author": None,
            "thumbnail": None, "published_at": None, "text": ""}
    mid = discovery.upsert_material(conn, None, "video", item)
    conn.execute("UPDATE materials SET saved=1 WHERE id=?", (mid,))
    conn.commit()
    again = discovery.upsert_material(conn, None, "video", {**item, "title": "B"})
    assert again == mid
    row = conn.execute("SELECT title, saved FROM materials WHERE id=?", (mid,)).fetchone()
    assert row["title"] == "B"
    assert row["saved"] == 1
    assert conn.execute("SELECT COUNT(*) FROM materials").fetchone()[0] == 1


def test_fetch_all_isolates_source_error(tmp_path):
    conn = make_db(tmp_path)
    conn.execute(
        "INSERT INTO sources (kind, name, url, channel_id, enabled, created_at, last_status) "
        "VALUES ('youtube_channel', 'Canal', 'https://www.youtube.com/@canal', 'UC12345678901234567890', 1, 'x', 'never')"
    )
    conn.execute(
        "INSERT INTO sources (kind, name, url, enabled, created_at, last_status) "
        "VALUES ('rss', 'Blog', 'https://blog.example/feed', 1, 'x', 'never')"
    )
    conn.commit()

    def handler(request):
        if "feeds/videos.xml" in str(request.url):
            return httpx.Response(200, content=YOUTUBE_XML.encode())
        return httpx.Response(500)

    http = httpx.Client(transport=httpx.MockTransport(handler))
    summary = discovery.fetch_all(conn, http)
    assert summary["materials"] == 1
    assert summary["errors"] == 1
    assert conn.execute("SELECT COUNT(*) FROM materials").fetchone()[0] == 1
    statuses = dict(conn.execute("SELECT name, last_status FROM sources").fetchall())
    assert statuses == {"Canal": "ok", "Blog": "error"}


def test_feed_filters(tmp_path):
    conn = make_db(tmp_path)
    for i, (cov, saved, watched) in enumerate([(92, 0, 0), (60, 1, 0), (90, 0, 1)], start=1):
        conn.execute(
            "INSERT INTO materials (kind, url, title, saved, watched, created_at, updated_at) "
            "VALUES ('video', ?, ?, ?, ?, 'x', 'x')",
            (f"https://x/{i}", f"M{i}", saved, watched),
        )
        conn.execute(
            "INSERT INTO analyses (input_hash, origin, material_id, text, text_chars, token_count, "
            "known_tokens, unknown_tokens, ignored_tokens, neutral_tokens, coverage_pct, "
            "lexical_coverage_pct, band, created_at) VALUES ('h', 'material', ?, 't', 1, 1, 1, 0, 0, 0, ?, 50, 'ideal', 'x')",
            (i, cov),
        )
    conn.commit()

    assert [c["material"]["title"] for c in discovery.feed(conn, coverage_min=80)["analyzed"]] == ["M1"]
    assert [c["material"]["title"] for c in discovery.feed(conn, saved=True)["analyzed"]] == ["M2"]
    assert [c["material"]["title"] for c in discovery.feed(conn, watched=True)["analyzed"]] == ["M3"]
    assert {c["material"]["title"] for c in discovery.feed(conn)["analyzed"]} == {"M1", "M2"}


def test_feed_sort_by_coverage(tmp_path):
    conn = make_db(tmp_path)
    for i, coverage in enumerate([60, 90, 80], start=1):
        conn.execute(
            "INSERT INTO materials (kind, url, title, created_at, updated_at) "
            "VALUES ('video', ?, ?, 'x', 'x')",
            (f"https://x/{i}", f"M{i}"),
        )
        conn.execute(
            "INSERT INTO analyses (input_hash, origin, material_id, text, text_chars, token_count, "
            "known_tokens, unknown_tokens, ignored_tokens, neutral_tokens, coverage_pct, "
            "lexical_coverage_pct, band, created_at) "
            "VALUES ('h', 'material', ?, 't', 1, 1, 1, 0, 0, 0, ?, 50, 'ideal', 'x')",
            (i, coverage),
        )
    conn.commit()
    titles = [c["material"]["title"] for c in discovery.feed(conn, sort="coverage")["analyzed"]]
    assert titles == ["M2", "M3", "M1"]


def test_remove_source_cleans_unsaved_materials(tmp_path):
    conn = make_db(tmp_path)
    conn.execute(
        "INSERT INTO sources (kind, name, url, enabled, created_at, last_status) "
        "VALUES ('rss', 'Fonte', 'https://f', 1, 'x', 'never')"
    )
    for i, (saved, watched) in enumerate([(0, 0), (1, 0), (0, 1)], start=1):
        conn.execute(
            "INSERT INTO materials (source_id, kind, url, title, saved, watched, created_at, updated_at) "
            "VALUES (1, 'video', ?, ?, ?, ?, 'x', 'x')",
            (f"u{i}", f"M{i}", saved, watched),
        )
    conn.commit()
    plain = conn.execute("SELECT id FROM materials WHERE title='M1'").fetchone()[0]
    conn.execute(
        "INSERT INTO analyses (input_hash, origin, material_id, text, text_chars, token_count, "
        "known_tokens, unknown_tokens, ignored_tokens, neutral_tokens, coverage_pct, "
        "lexical_coverage_pct, band, created_at) "
        "VALUES ('h', 'material', ?, 't', 1, 1, 1, 0, 0, 0, 50, 50, 'ideal', 'x')",
        (plain,),
    )
    conn.commit()
    discovery.remove_source(conn, 1)
    assert {r["title"] for r in conn.execute("SELECT title FROM materials")} == {"M2", "M3"}
    assert conn.execute("SELECT COUNT(*) FROM analyses").fetchone()[0] == 0
    assert conn.execute("SELECT COUNT(*) FROM sources").fetchone()[0] == 0
    assert {r["source_id"] for r in conn.execute("SELECT source_id FROM materials")} == {None}


def test_enqueue_skips_failed_unless_forced(tmp_path):
    conn = make_db(tmp_path)
    conn.execute(
        "INSERT INTO materials (kind, url, title, subtitle_status, created_at, updated_at) "
        "VALUES ('video', 'u1', 'falhou', 'none', 'x', 'x')"
    )
    conn.execute(
        "INSERT INTO materials (kind, url, title, created_at, updated_at) "
        "VALUES ('video', 'u2', 'novo', 'x', 'x')"
    )
    conn.commit()
    failed_id = conn.execute("SELECT id FROM materials WHERE title='falhou'").fetchone()[0]
    assert len(discovery.enqueue_analysis(conn)) == 1
    assert discovery.enqueue_analysis(conn) == []
    assert discovery.enqueue_analysis(conn, failed_id) == []
    assert len(discovery.enqueue_analysis(conn, failed_id, force=True)) == 1
