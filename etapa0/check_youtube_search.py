"""Etapa 0 - YouTube Data API: a busca com filtro de legenda entrega o que promete?"""
import os
import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

import httpx
from dotenv import load_dotenv

load_dotenv(Path.home() / ".config" / "japanese-study" / ".env")
KEY = os.environ.get("YOUTUBE_API_KEY", "").strip()
print(f"YOUTUBE_API_KEY definida: {'sim' if KEY else 'nao'}")
if not KEY:
    raise SystemExit("Sem chave; busca do YouTube fica como pendencia da Etapa 0.")

API = "https://www.googleapis.com/youtube/v3"


def call(path, params):
    params = {**params, "key": KEY}
    try:
        r = httpx.get(API + path, params=params, timeout=30)
    except Exception as e:
        print(f"GET {path} -> erro de rede: {type(e).__name__}")
        return None
    print(f"GET {path} -> {r.status_code}")
    if r.status_code != 200:
        err = r.json().get("error", {})
        print("  motivo:", err.get("message", "")[:160])
        return None
    return r.json()


def iso_duration_to_seconds(value):
    m = re.fullmatch(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", value or "")
    if not m:
        return None
    h, mi, s = (int(x) if x else 0 for x in m.groups())
    return h * 3600 + mi * 60 + s


base = {"q": "日本語 初心者", "type": "video", "relevanceLanguage": "ja",
        "maxResults": 10, "part": "snippet", "order": "relevance"}

com_filtro = call("/search", {**base, "videoCaption": "closedCaption"})
sem_filtro = call("/search", base)

ids_com = [it["id"]["videoId"] for it in (com_filtro or {}).get("items", []) if it.get("id", {}).get("videoId")]
ids_sem = [it["id"]["videoId"] for it in (sem_filtro or {}).get("items", []) if it.get("id", {}).get("videoId")]
print(f"  resultados com filtro: {len(ids_com)} | sem filtro: {len(ids_sem)} | interseccao: {len(set(ids_com) & set(ids_sem))}")

if ids_com:
    details = call("/videos", {"part": "contentDetails,snippet", "id": ",".join(ids_com)})
    if details:
        com_legenda = 0
        for item in details.get("items", []):
            caption = item.get("contentDetails", {}).get("caption")
            dur = iso_duration_to_seconds(item.get("contentDetails", {}).get("duration"))
            if caption == "true":
                com_legenda += 1
            print(f"  {item['id']} | legenda={caption} | duracao={dur}s | {item['snippet']['title'][:50]}")
        print(f"  dos {len(details.get('items', []))} resultados filtrados, {com_legenda} declaram legenda")
