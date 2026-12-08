"""Etapa 0 - WaniKani. Nunca imprime o token."""
import os
from pathlib import Path

import httpx
from dotenv import load_dotenv

load_dotenv(Path.home() / ".config" / "japanese-study" / ".env")

TOKEN = os.environ.get("WANIKANI_TOKEN", "").strip()
print(f"WANIKANI_TOKEN definido: {'sim' if TOKEN else 'nao'}")
if not TOKEN:
    raise SystemExit("Sem token no ambiente.")

HEADERS = {
    "Authorization": f"Bearer {TOKEN}",
    "Wanikani-Revision": "20170710",
}
BASE = "https://api.wanikani.com/v2"


def get(path):
    r = httpx.get(BASE + path, headers=HEADERS, timeout=30)
    print(f"GET {path} -> {r.status_code} | limite={r.headers.get('RateLimit-Limit')} restante={r.headers.get('RateLimit-Remaining')}")
    if r.status_code != 200:
        print("  erro:", r.json().get("error", "")[:120] if r.headers.get("content-type", "").startswith("application/json") else "")
        return None
    return r.json()


user = get("/user")
if user:
    d = user["data"]
    print(f"  usuario: {d.get('username')} | nivel: {d.get('level')}")

summary = get("/summary")
if summary:
    d = summary["data"]
    reviews = d.get("reviews") or []
    lessons = d.get("lessons") or []
    n_rev = sum(len(slot.get("subject_ids", [])) for slot in reviews)
    n_les = sum(len(slot.get("subject_ids", [])) for slot in lessons)
    print(f"  revisoes agora: {n_rev} | licoes agora: {n_les}")
    print(f"  proxima revisao: {reviews[0].get('available_at') if reviews else '-'}")

assign = get("/assignments?per_page=500")
if assign:
    total = assign.get("total_count", 0)
    items = []
    payload = assign
    while payload:
        items.extend(payload.get("data", []))
        nxt = payload.get("pages", {}).get("next_url")
        payload = get(nxt.replace(BASE, "")) if nxt else None
    vocab = [a for a in items if a["data"].get("subject_type") in ("vocabulary", "kana_vocabulary")]
    guru = [a for a in vocab if (a["data"].get("srs_stage") or 0) >= 5]
    burned = [a for a in vocab if a["data"].get("burned_at")]
    print(f"  assignments totais: {total} (baixados {len(items)})")
    print(f"  vocab/kana: {len(vocab)} | Guru+ (conhecidas): {len(guru)} | burned: {len(burned)}")

subjects = get("/subjects?types=vocabulary,kana_vocabulary&per_page=1000")
if subjects:
    print(f"  subjects de vocabulario: total_count={subjects.get('total_count')} | baixados={len(subjects.get('data', []))}")
