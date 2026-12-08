from __future__ import annotations

import sqlite3
import time
from dataclasses import dataclass

import httpx

BASE = "https://api.wanikani.com/v2"
REVISION = "20170710"


class WaniKaniError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass(frozen=True)
class WaniKaniStatus:
    configured: bool
    enabled: bool
    has_cache: bool
    reviews: int | None = None
    lessons: int | None = None
    next_review_at: str | None = None
    last_sync: str | None = None
    error: str | None = None
    username: str | None = None
    level: int | None = None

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
            "invalido": "token inválido",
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
    def from_db(cls, conn: sqlite3.Connection, configured: bool) -> "WaniKaniStatus":
        from .db import get_setting

        summary = conn.execute("SELECT * FROM wanikani_summary_cache LIMIT 1").fetchone()
        return cls(
            configured=configured,
            enabled=get_setting(conn, "wanikani_enabled", "1") == "1",
            has_cache=summary is not None,
            reviews=summary["reviews_available"] if summary else None,
            lessons=summary["lessons_available"] if summary else None,
            next_review_at=summary["next_review_at"] if summary else None,
            last_sync=get_setting(conn, "wanikani_last_sync"),
            error=get_setting(conn, "wanikani_last_error") or None,
            username=get_setting(conn, "wanikani_username"),
            level=int(get_setting(conn, "wanikani_level") or 0) or None,
        )


def _set_setting(conn: sqlite3.Connection, key: str, value: str) -> None:
    from .db import now_iso

    conn.execute(
        "INSERT INTO app_settings (key, value, updated_at) VALUES (?, ?, ?) "
        "ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at",
        (key, value, now_iso()),
    )


class WaniKaniClient:
    def __init__(self, token: str, http: httpx.Client | None = None, sleep=time.sleep):
        self.token = (token or "").strip()
        self._http = http or httpx.Client(timeout=30)
        self._sleep = sleep

    @property
    def configured(self) -> bool:
        return bool(self.token)

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.token}", "Wanikani-Revision": REVISION}

    def _get(self, path_or_url: str, retries: int = 2) -> dict:
        url = path_or_url if path_or_url.startswith("http") else BASE + path_or_url
        for attempt in range(retries + 1):
            try:
                response = self._http.get(url, headers=self._headers())
            except httpx.HTTPError as exc:
                raise WaniKaniError("network", "Não consegui falar com o WaniKani agora.") from exc
            if response.status_code == 401:
                raise WaniKaniError("auth", "Token do WaniKani inválido ou expirado. Edite o .env e reinicie.")
            if response.status_code == 429:
                if attempt < retries:
                    retry = min(float(response.headers.get("Retry-After", "5") or 5), 30)
                    self._sleep(retry)
                    continue
                raise WaniKaniError("rate", "Limite do WaniKani atingido; tente de novo em instantes.")
            if response.status_code >= 500:
                if attempt < retries:
                    self._sleep(2 * (attempt + 1))
                    continue
                raise WaniKaniError("server", "O WaniKani está fora do ar agora.")
            if response.status_code != 200:
                raise WaniKaniError("http", f"O WaniKani respondeu {response.status_code}.")
            return response.json()
        raise WaniKaniError("server", "O WaniKani não respondeu.")

    def _collection(self, path: str) -> list[dict]:
        payload = self._get(path)
        items = list(payload.get("data", []))
        while payload.get("pages", {}).get("next_url"):
            payload = self._get(payload["pages"]["next_url"])
            items.extend(payload.get("data", []))
        return items

    def test_connection(self) -> dict:
        data = self._get("/user")["data"]
        return {"username": data.get("username"), "level": data.get("level")}

    def sync(self, conn: sqlite3.Connection) -> dict:
        user = self.test_connection()
        subjects = self._collection("/subjects?types=vocabulary,kana_vocabulary&per_page=1000")
        assignments = self._collection("/assignments?per_page=500")
        summary = self._get("/summary")["data"]

        reviews = sum(len(slot.get("subject_ids", [])) for slot in (summary.get("reviews") or []))
        lessons = sum(len(slot.get("subject_ids", [])) for slot in (summary.get("lessons") or []))
        next_review = (summary.get("reviews") or [{}])[0].get("available_at")
        from .db import now_iso

        try:
            conn.execute("BEGIN")
            for subject in subjects:
                data = subject.get("data", {})
                conn.execute(
                    "INSERT INTO wanikani_subjects_cache (subject_id, object_type, characters, slug, level, data_updated_at) "
                    "VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT(subject_id) DO UPDATE SET "
                    "object_type=excluded.object_type, characters=excluded.characters, slug=excluded.slug, "
                    "level=excluded.level, data_updated_at=excluded.data_updated_at",
                    (
                        subject.get("id"), data.get("type"), data.get("characters"), data.get("slug"),
                        data.get("level"), subject.get("data_updated_at"),
                    ),
                )
            for assignment in assignments:
                data = assignment.get("data", {})
                conn.execute(
                    "INSERT INTO wanikani_assignments_cache (subject_id, srs_stage, available_at, started_at, passed_at, burned_at, data_updated_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?) ON CONFLICT(subject_id) DO UPDATE SET "
                    "srs_stage=excluded.srs_stage, available_at=excluded.available_at, started_at=excluded.started_at, "
                    "passed_at=excluded.passed_at, burned_at=excluded.burned_at, data_updated_at=excluded.data_updated_at",
                    (
                        data.get("subject_id"), data.get("srs_stage"), data.get("available_at"),
                        data.get("started_at"), data.get("passed_at"), data.get("burned_at"),
                        assignment.get("data_updated_at"),
                    ),
                )
            conn.execute("DELETE FROM wanikani_summary_cache")
            conn.execute(
                "INSERT INTO wanikani_summary_cache (fetched_at, reviews_available, lessons_available, next_review_at) "
                "VALUES (?, ?, ?, ?)",
                (now_iso(), reviews, lessons, next_review),
            )
            target = {
                row["characters"]
                for row in conn.execute(
                    "SELECT s.characters FROM wanikani_assignments_cache a "
                    "JOIN wanikani_subjects_cache s ON s.subject_id = a.subject_id "
                    "WHERE a.srs_stage >= 5 AND s.characters IS NOT NULL"
                )
            }
            existing = {
                row["lemma_norm"]
                for row in conn.execute(
                    "SELECT lemma_norm FROM word_knowledge WHERE origin = 'wanikani'"
                )
            }
            now = now_iso()
            for word in sorted(target - existing):
                cur = conn.execute(
                    "INSERT INTO word_knowledge (lemma_norm, display, reading, status, origin, created_at, updated_at) "
                    "VALUES (?, ?, NULL, 'known', 'wanikani', ?, ?) ON CONFLICT(lemma_norm) DO NOTHING",
                    (word, word, now, now),
                )
                if cur.rowcount:
                    conn.execute(
                        "INSERT INTO knowledge_events (lemma_norm, status, origin, created_at) "
                        "VALUES (?, 'known', 'wanikani', ?)",
                        (word, now),
                    )
            for word in sorted(existing - target):
                conn.execute(
                    "DELETE FROM word_knowledge WHERE lemma_norm = ? AND origin = 'wanikani'", (word,)
                )
                conn.execute(
                    "INSERT INTO knowledge_events (lemma_norm, status, origin, created_at) "
                    "VALUES (?, 'removed', 'wanikani', ?)",
                    (word, now),
                )
            _set_setting(conn, "wanikani_enabled", "1")
            _set_setting(conn, "wanikani_last_sync", now_iso())
            _set_setting(conn, "wanikani_username", str(user.get("username") or ""))
            _set_setting(conn, "wanikani_level", str(user.get("level") or ""))
            _set_setting(conn, "wanikani_last_error", "")
            conn.commit()
        except sqlite3.Error:
            conn.rollback()
            raise WaniKaniError("local", "Não consegui salvar os dados do WaniKani no banco local.")

        return {
            "subjects": len(subjects),
            "assignments": len(assignments),
            "guru_words": len(target),
            "reviews": reviews,
            "lessons": lessons,
        }
