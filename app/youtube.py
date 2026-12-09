from __future__ import annotations

import json
import re
import sqlite3
from datetime import datetime, timedelta, timezone

import httpx

API = "https://www.googleapis.com/youtube/v3"


class YouTubeError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


def parse_duration(value: str | None) -> int | None:
    if not value:
        return None
    match = re.fullmatch(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", value)
    if not match:
        return None
    hours, minutes, seconds = (int(part) if part else 0 for part in match.groups())
    return hours * 3600 + minutes * 60 + seconds


def _now() -> datetime:
    return datetime.now(timezone.utc)


def cache_get(conn: sqlite3.Connection, key: str):
    row = conn.execute(
        "SELECT payload FROM api_cache WHERE cache_key = ? AND expires_at > ?",
        (key, _now().isoformat(timespec="seconds")),
    ).fetchone()
    return json.loads(row["payload"]) if row else None


def cache_set(conn: sqlite3.Connection, key: str, value, hours: int = 24) -> None:
    now = _now()
    conn.execute(
        "INSERT INTO api_cache (cache_key, payload, fetched_at, expires_at) VALUES (?, ?, ?, ?) "
        "ON CONFLICT(cache_key) DO UPDATE SET payload=excluded.payload, "
        "fetched_at=excluded.fetched_at, expires_at=excluded.expires_at",
        (
            key, json.dumps(value, ensure_ascii=False),
            now.isoformat(timespec="seconds"),
            (now + timedelta(hours=hours)).isoformat(timespec="seconds"),
        ),
    )
    conn.commit()


def _fail(response: httpx.Response) -> None:
    try:
        error = response.json().get("error", {})
    except Exception:
        error = {}
    reason = ((error.get("errors") or [{}])[0]).get("reason", "")
    if reason in ("quotaExceeded", "dailyLimitExceeded"):
        raise YouTubeError("quota", "A cota diária do YouTube acabou. Os resultados em cache continuam.")
    if reason in ("keyInvalid", "badRequest") or response.status_code == 400:
        raise YouTubeError("chave", "A chave da YouTube API é inválida. Confira o .env.")
    raise YouTubeError("http", f"O YouTube respondeu {response.status_code}.")


def search(conn: sqlite3.Connection, query: str, http: httpx.Client, key: str,
           max_results: int = 25) -> list[dict]:
    if not (key or "").strip():
        raise YouTubeError("sem_chave", "Adicione YOUTUBE_API_KEY no .env para buscar.")
    query = query.strip()
    if not query:
        raise YouTubeError("vazia", "Digite um tema para buscar.")
    cache_key = f"yt_search:{query.lower()}:{max_results}"
    cached = cache_get(conn, cache_key)
    if cached is not None:
        return cached

    params = {
        "key": key, "part": "snippet", "q": query, "type": "video",
        "videoCaption": "closedCaption", "relevanceLanguage": "ja",
        "maxResults": max_results, "order": "relevance",
    }
    try:
        response = http.get(f"{API}/search", params=params, timeout=30)
    except httpx.HTTPError as exc:
        raise YouTubeError("network", "Não consegui falar com o YouTube agora.") from exc
    if response.status_code != 200:
        _fail(response)
    data = response.json()

    video_ids = [
        item["id"]["videoId"]
        for item in data.get("items", [])
        if (item.get("id") or {}).get("videoId")
    ]
    durations: dict[str, int | None] = {}
    if video_ids:
        try:
            detail = http.get(
                f"{API}/videos",
                params={"key": key, "part": "contentDetails", "id": ",".join(video_ids)},
                timeout=30,
            )
        except httpx.HTTPError as exc:
            raise YouTubeError("network", "Não consegui falar com o YouTube agora.") from exc
        if detail.status_code == 200:
            for item in detail.json().get("items", []):
                durations[item["id"]] = parse_duration(item.get("contentDetails", {}).get("duration"))
        elif detail.status_code == 403:
            _fail(detail)

    results = []
    for item in data.get("items", []):
        video_id = (item.get("id") or {}).get("videoId")
        if not video_id:
            continue
        snippet = item.get("snippet") or {}
        thumbs = snippet.get("thumbnails") or {}
        thumbnail = (thumbs.get("high") or thumbs.get("medium") or thumbs.get("default") or {}).get("url")
        results.append({
            "video_id": video_id,
            "title": snippet.get("title") or "(sem título)",
            "channel": snippet.get("channelTitle"),
            "published_at": snippet.get("publishedAt"),
            "thumbnail": thumbnail,
            "duration": durations.get(video_id),
        })
    cache_set(conn, cache_key, results)
    return results
