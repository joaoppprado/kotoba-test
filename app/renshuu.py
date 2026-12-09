from __future__ import annotations

import sqlite3
import time
from dataclasses import dataclass

import httpx

BASE = "https://api.renshuu.org/v1"


class RenshuuError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass(frozen=True)
class RenshuuStatus:
    configured: bool
    enabled: bool
    has_cache: bool
    reviews: int | None = None
    new: int | None = None
    today_all: int | None = None
    total: int | None = None
    streak: int | None = None
    last_sync: str | None = None
    error: str | None = None
    calls_today: int | None = None
    daily_allowance: int | None = None
    mastery: int = 70

    @property
    def state(self) -> str:
        if not self.configured:
            return "sem_token"
        if self.error == "auth":
            return "invalido"
        if not self.enabled:
            return "desconectado"
        if self.error:
            return "erro"
        if self.has_cache:
            return "conectado"
        return "sem_dados"

    @property
    def label(self) -> str:
        return {
            "sem_token": "não configurado",
            "invalido": "chave inválida",
            "desconectado": "desconectado",
            "erro": "erro de conexão",
            "sem_dados": "sem dados",
            "conectado": "conectado",
        }.get(self.state, self.state)

    @property
    def tone(self) -> str:
        return {
            "sem_token": "na",
            "invalido": "hard",
            "desconectado": "na",
            "erro": "hard",
            "sem_dados": "easy",
            "conectado": "ideal",
        }.get(self.state, "na")

    @classmethod
    def from_db(cls, conn: sqlite3.Connection, configured: bool) -> "RenshuuStatus":
        from .db import get_setting

        profile = conn.execute("SELECT * FROM renshuu_profile_cache LIMIT 1").fetchone()
        usage = conn.execute("SELECT * FROM renshuu_usage_cache LIMIT 1").fetchone()
        reviews = conn.execute(
            "SELECT COALESCE(SUM(reviews_today), 0) FROM renshuu_schedule_cache"
        ).fetchone()[0]
        new = conn.execute(
            "SELECT COALESCE(SUM(new_today), 0) FROM renshuu_schedule_cache"
        ).fetchone()[0]
        return cls(
            configured=configured,
            enabled=get_setting(conn, "renshuu_enabled", "1") == "1",
            has_cache=profile is not None,
            reviews=int(reviews),
            new=int(new),
            today_all=profile["today_all"] if profile else None,
            total=profile["total_studied"] if profile else None,
            streak=profile["streak_days"] if profile else None,
            last_sync=get_setting(conn, "renshuu_last_sync"),
            error=get_setting(conn, "renshuu_last_error") or None,
            calls_today=usage["calls_today"] if usage else None,
            daily_allowance=usage["daily_allowance"] if usage else None,
            mastery=int(get_setting(conn, "renshuu_mastery", "70") or 70),
        )


def _set_setting(conn: sqlite3.Connection, key: str, value: str) -> None:
    from .db import now_iso

    conn.execute(
        "INSERT INTO app_settings (key, value, updated_at) VALUES (?, ?, ?) "
        "ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at",
        (key, value, now_iso()),
    )


def rebuild_knowledge(conn: sqlite3.Connection, threshold: int, now: str | None = None) -> int:
    """Recalcula as palavras conhecidas do Renshuu a partir do cache local."""
    from .db import now_iso

    now = now or now_iso()
    target: dict[str, str | None] = {}
    for row in conn.execute(
        "SELECT kanji, hiragana FROM renshuu_terms_cache WHERE mastery >= ?", (threshold,)
    ):
        key = (row["kanji"] or row["hiragana"] or "").strip()
        if key:
            target[key] = row["hiragana"]
    existing = {
        row["lemma_norm"]
        for row in conn.execute("SELECT lemma_norm FROM word_knowledge WHERE origin = 'renshuu'")
    }
    for word in sorted(set(target) - existing):
        cur = conn.execute(
            "INSERT INTO word_knowledge (lemma_norm, display, reading, status, origin, created_at, updated_at) "
            "VALUES (?, ?, ?, 'known', 'renshuu', ?, ?) ON CONFLICT(lemma_norm) DO NOTHING",
            (word, word, target[word], now, now),
        )
        if cur.rowcount:
            conn.execute(
                "INSERT INTO knowledge_events (lemma_norm, status, origin, created_at) "
                "VALUES (?, 'known', 'renshuu', ?)",
                (word, now),
            )
    for word in sorted(existing - set(target)):
        conn.execute("DELETE FROM word_knowledge WHERE lemma_norm = ? AND origin = 'renshuu'", (word,))
        conn.execute(
            "INSERT INTO knowledge_events (lemma_norm, status, origin, created_at) "
            "VALUES (?, 'removed', 'renshuu', ?)",
            (word, now),
        )
    return len(target)


class RenshuuClient:
    def __init__(self, token: str, http: httpx.Client | None = None, sleep=time.sleep):
        self.token = (token or "").strip()
        self._http = http or httpx.Client(timeout=30)
        self._sleep = sleep

    @property
    def configured(self) -> bool:
        return bool(self.token)

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.token}"}

    def _get(self, path: str, params: dict | None = None, retries: int = 2) -> dict:
        url = path if path.startswith("http") else BASE + path
        for attempt in range(retries + 1):
            try:
                response = self._http.get(
                    url, headers=self._headers(), params=params, timeout=30
                )
            except httpx.HTTPError as exc:
                raise RenshuuError("network", "Não consegui falar com o Renshuu agora.") from exc
            if response.status_code == 401:
                raise RenshuuError("auth", "Chave do Renshuu inválida. Edite o .env e reinicie.")
            if response.status_code == 403:
                raise RenshuuError("pro", "Este recurso do Renshuu exige uma conta Pro.")
            if response.status_code == 429:
                if attempt < retries:
                    retry = min(float(response.headers.get("Retry-After", "5") or 5), 30)
                    self._sleep(retry)
                    continue
                raise RenshuuError("rate", "Limite diário do Renshuu atingido; tente de novo depois.")
            if response.status_code >= 500:
                if attempt < retries:
                    self._sleep(2 * (attempt + 1))
                    continue
                raise RenshuuError("server", "O Renshuu está fora do ar agora.")
            if response.status_code != 200:
                raise RenshuuError("http", f"O Renshuu respondeu {response.status_code}.")
            return response.json()
        raise RenshuuError("server", "O Renshuu não respondeu.")

    def test_connection(self) -> dict:
        profile = self._get("/profile")
        studied = profile.get("studied") or {}
        return {
            "today": studied.get("today_all"),
            "total": studied.get("total"),
            "usage": profile.get("api_usage") or {},
        }

    def sync(self, conn: sqlite3.Connection, threshold: int = 70) -> dict:
        profile = self._get("/profile")
        self._get("/heatmap")
        schedules_payload = self._get("/schedule")
        schedules = schedules_payload.get("schedules") or []
        usage = profile.get("api_usage") or {}

        terms: dict[int, dict] = {}
        for schedule in schedules:
            schedule_id = schedule.get("id")
            page = 1
            total_pages = 1
            while page <= total_pages:
                if usage.get("daily_allowance"):
                    remaining = int(usage["daily_allowance"]) - int(usage.get("calls_today") or 0)
                    if remaining <= 2:
                        raise RenshuuError("rate", "Limite diário do Renshuu atingido; tente de novo depois.")
                detail = self._get(f"/schedule/{schedule_id}/list", params={"pg": page})
                usage = detail.get("api_usage") or usage
                contents = detail.get("contents") or {}
                total_pages = int(contents.get("total_pg") or 1)
                for term in contents.get("terms") or []:
                    term_id = term.get("id")
                    mastery = (term.get("user_data") or {}).get("mastery_avg_perc")
                    if term_id is None or mastery is None:
                        continue
                    terms[int(term_id)] = {
                        "kanji": term.get("kanji_full"),
                        "hiragana": term.get("hiragana_full"),
                        "mastery": int(mastery),
                        "term_type": schedule.get("booktype"),
                    }
                page += 1
                if page > 300:
                    raise RenshuuError("http", "O Renshuu devolveu páginas demais; parei por segurança.")

        from .db import now_iso

        now = now_iso()
        studied = profile.get("studied") or {}
        streaks = profile.get("streaks") or {}
        streak = max(
            ((info or {}).get("days_studied_in_a_row") or 0) for info in streaks.values()
        ) if streaks else 0
        try:
            conn.execute("BEGIN")
            conn.execute("DELETE FROM renshuu_profile_cache")
            conn.execute(
                "INSERT INTO renshuu_profile_cache (id, fetched_at, today_all, today_vocab, today_grammar, "
                "today_kanji, today_sent, total_studied, streak_days, level_progress_json, raw_json) "
                "VALUES (1, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    now, studied.get("today_all"), studied.get("today_vocab"),
                    studied.get("today_grammar"), studied.get("today_kanji"),
                    studied.get("today_sent"), studied.get("total"), streak,
                    str(profile.get("level_progress_percs") or {}), None,
                ),
            )
            conn.execute("DELETE FROM renshuu_usage_cache")
            conn.execute(
                "INSERT INTO renshuu_usage_cache (id, fetched_at, calls_today, daily_allowance) "
                "VALUES (1, ?, ?, ?)",
                (now, int(usage.get("calls_today") or 0), int(usage.get("daily_allowance") or 0)),
            )
            conn.execute("DELETE FROM renshuu_schedule_cache")
            for schedule in schedules:
                today = schedule.get("today") or {}
                conn.execute(
                    "INSERT INTO renshuu_schedule_cache (schedule_id, name, booktype, reviews_today, new_today, updated_at) "
                    "VALUES (?, ?, ?, ?, ?, ?)",
                    (
                        schedule.get("id"), schedule.get("name"), schedule.get("booktype"),
                        int(today.get("review") or 0), int(today.get("new") or 0), now,
                    ),
                )
            conn.execute("DELETE FROM renshuu_terms_cache")
            conn.executemany(
                "INSERT INTO renshuu_terms_cache (term_id, kanji, hiragana, mastery, term_type, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                [
                    (term_id, t["kanji"], t["hiragana"], t["mastery"], t["term_type"], now)
                    for term_id, t in terms.items()
                ],
            )
            known = rebuild_knowledge(conn, threshold, now)
            _set_setting(conn, "renshuu_enabled", "1")
            _set_setting(conn, "renshuu_last_sync", now)
            _set_setting(conn, "renshuu_last_error", "")
            conn.commit()
        except sqlite3.Error:
            conn.rollback()
            raise RenshuuError("local", "Não consegui salvar os dados do Renshuu no banco local.")

        return {
            "schedules": len(schedules),
            "terms": len(terms),
            "known": known,
            "reviews": sum(int((s.get("today") or {}).get("review") or 0) for s in schedules),
        }
