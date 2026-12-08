"""Etapa 0 - Renshuu parte 2: existe caminho em massa para o que eu ja sei?"""
import json
import os
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

import httpx
from dotenv import load_dotenv

load_dotenv(Path.home() / ".config" / "japanese-study" / ".env")
KEY = os.environ.get("RENSHUU_API_KEY", "").strip()
if not KEY:
    raise SystemExit("Sem chave no ambiente.")
H = {"Authorization": f"Bearer {KEY}"}
BASE = "https://api.renshuu.org/v1"


def get(path, params=None):
    r = httpx.get(BASE + path, headers=H, params=params, timeout=30)
    try:
        body = r.json()
    except Exception:
        body = None
    usage = (body or {}).get("api_usage", {}) if isinstance(body, dict) else {}
    print(f"GET {path} -> {r.status_code} | api {usage.get('calls_today')}/{usage.get('daily_allowance')}")
    return r.status_code, body


st, body = get("/word/search", {"value": "猫"})
if st == 200 and body:
    words = body.get("words") or body.get("word") or []
    print(f"  resultados: {body.get('result_count')} | chaves: {sorted(body.keys())}")
    if words:
        w = words[0]
        ud = w.get("user_data") or {}
        print(f"  primeiro: {w.get('kanji_full')} / {w.get('hiragana_full')} | mastery={ud.get('mastery_avg_perc')} | studied_vectors={list((ud.get('study_vectors') or {}).keys())}")

st, lists = get("/lists")
if st == 200 and lists:
    print(f"  chaves: {sorted(lists.keys())}")
    ls = lists.get("lists") or []
    print(f"  listas: {len(ls)} | exemplo: {[(l.get('list_id'), l.get('title'), l.get('termtype'), l.get('num_terms')) for l in ls[:5]]}")

st, allv = get("/list/all/vocab")
if st == 200 and allv:
    print(f"  chaves: {sorted(allv.keys())}")
    ls = allv.get("lists") or []
    print(f"  listas de vocab: {len(ls)}")
    if ls:
        l = ls[0]
        print(f"  primeira: id={l.get('list_id')} titulo={l.get('title')} termos={l.get('num_terms')}")
        st2, detail = get(f"/list/{l.get('list_id')}")
        if st2 == 200 and detail:
            print(f"    detalhe chaves: {sorted(detail.keys())}")
            terms = (detail.get("contents") or {}).get("terms") or []
            print(f"    termos retornados: {len(terms)}")
            if terms:
                t = terms[0]
                ud = t.get("user_data") or {}
                print(f"    primeiro termo: {t.get('kanji_full')} | mastery={ud.get('mastery_avg_perc')} | campos={sorted(t.keys())}")

st, sched = get("/schedule")
if st == 200 and sched:
    schedules = sched.get("schedules") or []
    print(f"  schedules: {len(schedules)} | exemplo: {[(s.get('id'), s.get('name'), s.get('booktype'), s.get('today')) for s in schedules[:5]]}")
    if schedules:
        sid = schedules[0].get("id")
        st2, detail = get(f"/schedule/{sid}")
        if st2 == 200 and detail:
            print(f"    schedule/{sid} chaves: {sorted(detail.keys())}")
        st3, terms = get(f"/schedule/{sid}/list")
        if st3 == 200 and terms:
            print(f"    schedule/{sid}/list chaves: {sorted(terms.keys())}")
            arr = terms.get("terms") or terms.get("words") or []
            print(f"    termos: {len(arr)}")
            if arr:
                print(f"    primeiro: {json.dumps(arr[0], ensure_ascii=False)[:300]}")
