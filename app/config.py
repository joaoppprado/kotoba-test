from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
APP_DB = DATA_DIR / "app.db"
DEMO_DB = DATA_DIR / "demo.db"
DICTIONARY_DB = DATA_DIR / "dictionary.db"
BASE_WORDS = DATA_DIR / "base_words.json"
JMDICT_GZ = DATA_DIR / "JMdict_e.gz"
ENV_FILE = Path.home() / ".config" / "japanese-study" / ".env"

THEME_COOKIE = "tema"
MAX_TEXT_CHARS = 100_000


@dataclass(frozen=True)
class AppPaths:
    real_db: Path = APP_DB
    demo_db: Path = DEMO_DB
    dictionary_db: Path = DICTIONARY_DB
    base_words: Path = BASE_WORDS
    jmdict_gz: Path = JMDICT_GZ


def load_secrets() -> None:
    """Carrega o .env externo no ambiente. Nunca imprime nem retorna valores."""
    load_dotenv(ENV_FILE)


def secret_configured(name: str) -> bool:
    return bool(os.environ.get(name, "").strip())


def load_base_terms(path: Path) -> set[str]:
    if not path.exists():
        return set()
    raw = json.loads(path.read_text(encoding="utf-8"))
    terms: set[str] = set()
    for item in raw:
        for key in item.get("keys", []):
            if key:
                terms.add(key)
        if item.get("display"):
            terms.add(item["display"])
    return terms
