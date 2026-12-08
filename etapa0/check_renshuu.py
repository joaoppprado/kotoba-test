"""Etapa 0 - Renshuu. Nunca imprime a chave."""
import os
from pathlib import Path

import httpx
from dotenv import load_dotenv

load_dotenv(Path.home() / ".config" / "japanese-study" / ".env")

KEY = os.environ.get("RENSHUU_API_KEY", "").strip()
print(f"RENSHUU_API_KEY definida: {'sim' if KEY else 'nao'}")
if not KEY:
    raise SystemExit("Sem chave no ambiente.")

HEADERS = {"Authorization": f"Bearer {KEY}"}
BASE = "https://api.renshuu.org/v1"


def get(path, params=None):
    r = httpx.get(BASE + path, headers=HEADERS, params=params, timeout=30)
    print(f"GET {path} -> {r.status_code}")
    try:
        body = r.json()
    except Exception:
        body = None
    return r.status_code, body


status, profile = get("/profile")
if status == 200 and profile:
    studied = profile.get("studied", {})
    print("  campos do profile:", ", ".join(sorted(profile.keys())))
    print(f"  hoje (todos): {studied.get('today_all')} | total: {studied.get('total')}")
    streaks = profile.get("streaks", {})
    vocab_streak = (streaks.get("vocab") or {}).get("days_studied_in_a_row")
    print(f"  streak vocab: {vocab_streak}")
    usage = profile.get("api_usage", {})
    print(f"  uso da API hoje: {usage.get('calls_today')} de {usage.get('daily_allowance')}")

status, heat = get("/heatmap")
if status == 200 and heat:
    hm = heat.get("heatmap", {})
    weeks = list(hm.keys())
    print(f"  heatmap: {len(weeks)} semanas | primeira={weeks[0] if weeks else '-'} | ultima={weeks[-1] if weeks else '-'}")

for path, params in [
    ("/vocab/search", {"value": "猫"}),
    ("/kanji/search", {"value": "猫"}),
    ("/grammar/search", {"value": "ながら"}),
    ("/profile/schedule", None),
    ("/schedule", None),
    ("/list", None),
]:
    status, body = get(path, params)
    if status == 200 and isinstance(body, dict):
        keys = ", ".join(sorted(body.keys())[:12])
        print(f"  ok: chaves {keys}")
