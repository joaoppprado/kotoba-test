"""Etapa 0 - gera a lista base v0 a partir do JMdict (classes funcionais + prioridade)."""
import gzip
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

from sudachipy import dictionary, tokenizer

DATA = Path(__file__).parent / "data"
GZ = DATA / "JMdict_e.gz"
OUT = DATA / "base_words_v0.json"

FUNC_POS = {"particle", "auxiliary", "auxiliary verb", "auxiliary adjective", "copula", "conjunction", "pronoun"}
POS_RANK = {"particle": 0, "auxiliary": 1, "auxiliary verb": 1, "auxiliary adjective": 1,
            "copula": 2, "conjunction": 3, "pronoun": 4}


def prio_rank(tags):
    best = 99
    for t in tags:
        if t in ("ichi1", "news1", "spec1"):
            best = min(best, 0)
        elif t.startswith("nf") and t[2:].isdigit():
            best = min(best, int(t[2:]))
    return best


items = []
with gzip.open(GZ, "rb") as f:
    for _, elem in ET.iterparse(f, events=("end",)):
        if elem.tag != "entry":
            continue
        kebs = [e.text for e in elem.findall("k_ele/keb") if e.text]
        rebs = [e.text for e in elem.findall("r_ele/reb") if e.text]
        pos = {p.text for p in elem.findall("sense/pos") if p.text}
        func = pos & FUNC_POS
        if func and (kebs or rebs):
            pri = [p.text for p in elem.findall("k_ele/ke_pri") + elem.findall("r_ele/re_pri") if p.text]
            glosses = [g.text for g in elem.findall("sense/gloss") if g.text]
            items.append({
                "keys": list(dict.fromkeys(kebs + rebs)),
                "display": kebs[0] if kebs else rebs[0],
                "reading": rebs[0] if rebs else None,
                "pos": sorted(func),
                "gloss": "; ".join(glosses[:2]),
                "priority": pri,
                "rank": (min(POS_RANK[p] for p in func), prio_rank(pri)),
            })
        elem.clear()

items.sort(key=lambda x: (x["rank"], x["display"]))
QUOTAS = {"particle": 80, "auxiliary verb": 40, "auxiliary adjective": 10, "auxiliary": 10,
          "copula": 4, "conjunction": 40, "pronoun": 36}
used = {k: 0 for k in QUOTAS}
seen = set()
base = []
for it in items:
    main_pos = min(it["pos"], key=lambda p: POS_RANK.get(p, 9))
    if used.get(main_pos, 0) >= QUOTAS.get(main_pos, 0):
        continue
    key = it["display"]
    if key in seen:
        continue
    seen.add(key)
    used[main_pos] += 1
    base.append(it)
    if len(base) >= 220:
        break

ESSENTIALS = ["は", "が", "を", "に", "で", "と", "も", "の", "か", "ね", "よ", "な", "や", "へ",
              "から", "まで", "だけ", "ます", "です", "だ", "た", "て", "する", "いる", "ある",
              "なる", "私", "これ", "それ", "この", "その", "何", "誰", "今日", "明日", "昨日"]
base_keys = {k for it in base for k in it["keys"]}
for ess in ESSENTIALS:
    if ess in base_keys:
        continue
    for it in items:
        if ess in it["keys"]:
            base.append(it)
            base_keys.update(it["keys"])
            break

OUT.write_text(json.dumps(base, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"lista base v0: {len(base)} itens -> {OUT}")
by_pos = {}
for it in base:
    for p in it["pos"]:
        by_pos[p] = by_pos.get(p, 0) + 1
print("por classe:", by_pos)
print("primeiros 15:", [it["display"] for it in base[:15]])
print("ultimos 5:", [it["display"] for it in base[-5:]])

keys = {k for it in base for k in it["keys"]}
sudachi = dictionary.Dictionary(dict="core").tokenizer()
mode = tokenizer.Tokenizer.SplitMode.C
TEXTS = {
    "T1": "私は毎日日本語を勉強します。",
    "T2": "猫が好きです。猫は可愛いです。猫が走ります。",
    "T3": "2026年に東京でJLPT N5を受けました。",
    "T4": "昨日、友だちと渋谷に行って、映画を見た。めっちゃ楽しかった！",
}
for name, text in TEXTS.items():
    toks = [t for t in sudachi.tokenize(text, mode)
            if any("\u3040" <= ch <= "\u30ff" or "\u4e00" <= ch <= "\u9fff" for ch in t.surface())]
    known = [t for t in toks if t.dictionary_form() in keys or t.surface() in keys]
    print(f"{name}: base cobre {len(known)}/{len(toks)} tokens ({len(known)/max(1,len(toks))*100:.0f}%)")
