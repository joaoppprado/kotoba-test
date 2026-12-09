"""Etapa 0 - JMdict: baixa, mede cobertura nos textos T1-T4 e mostra leitura/gloss."""
import gzip
import sys
import time
import xml.etree.ElementTree as ET
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

import httpx
from sudachipy import dictionary, tokenizer

DATA = Path(__file__).parent / "data"
DATA.mkdir(exist_ok=True)
GZ = DATA / "JMdict_e.gz"
URL = "http://ftp.edrdg.org/pub/Nihongo/JMdict_e.gz"

if not GZ.exists():
    print("Baixando JMdict_e.gz ...")
    with httpx.stream("GET", URL, follow_redirects=True, timeout=120) as r:
        print("HTTP", r.status_code)
        r.raise_for_status()
        with open(GZ, "wb") as f:
            for chunk in r.iter_bytes():
                f.write(chunk)
print(f"arquivo: {GZ.stat().st_size/1e6:.1f} MB")

t0 = time.time()
entries = 0
index = {}
priority = {}
with gzip.open(GZ, "rb") as f:
    for _, elem in ET.iterparse(f, events=("end",)):
        if elem.tag != "entry":
            continue
        entries += 1
        kebs = [e.text for e in elem.findall("k_ele/keb") if e.text]
        rebs = [e.text for e in elem.findall("r_ele/reb") if e.text]
        glosses = [g.text for g in elem.findall("sense/gloss") if g.text]
        prio_tags = [p.text for p in elem.findall("k_ele/ke_pri") + elem.findall("r_ele/re_pri") if p.text]
        for key in kebs + rebs:
            if key not in index:
                index[key] = {"reading": rebs[0] if rebs else None,
                              "gloss": "; ".join(glosses[:3]),
                              "priority": prio_tags[:3]}
                priority[key] = prio_tags
        elem.clear()
print(f"entradas: {entries} | chaves indexadas: {len(index)} | parse: {time.time()-t0:.1f}s")

# licenca/copyright no cabecalho
with gzip.open(GZ, "rt", encoding="utf-8") as f:
    head = f.read(400)
print("cabecalho:", " ".join(head.split())[:300])

TEXTS = {
    "T1": "私は毎日日本語を勉強します。",
    "T2": "猫が好きです。猫は可愛いです。猫が走ります。",
    "T3": "2026年に東京でJLPT N5を受けました。",
    "T4": "昨日、友だちと渋谷に行って、映画を見た。めっちゃ楽しかった！",
}
sudachi = dictionary.Dictionary(dict="core").tokenizer()
mode = tokenizer.Tokenizer.SplitMode.C

for name, text in TEXTS.items():
    tokens = [t for t in sudachi.tokenize(text, mode)]
    content = [t for t in tokens if any("\u3040" <= ch <= "\u30ff" or "\u4e00" <= ch <= "\u9fff" for ch in t.surface())]
    hits = [t for t in content if t.dictionary_form() in index or t.surface() in index]
    print(f"\n{name}: {len(hits)}/{len(content)} tokens de conteudo no dicionario ({len(hits)/max(1,len(content))*100:.0f}%)")
    for t in content:
        key = t.dictionary_form() if t.dictionary_form() in index else t.surface()
        info = index.get(key)
        if info:
            print(f"  {t.surface()} -> {key} | leitura={info['reading']} | {info['gloss'][:60]}")
        else:
            print(f"  {t.surface()} -> {key} | SEM ENTRADA")
