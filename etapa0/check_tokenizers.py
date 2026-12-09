"""Etapa 0 - comparacao de tokenizadores nos textos T1-T4."""
import statistics
import sys
import time
from importlib.metadata import metadata, version

sys.stdout.reconfigure(encoding="utf-8")

from fugashi import Tagger
from sudachipy import dictionary, tokenizer

TEXTS = {
    "T1": "私は毎日日本語を勉強します。",
    "T2": "猫が好きです。猫は可愛いです。猫が走ります。",
    "T3": "2026年に東京でJLPT N5を受けました。",
    "T4": "昨日、友だちと渋谷に行って、映画を見た。めっちゃ楽しかった！",
}


def is_neutral(surface):
    return not any("\u3040" <= ch <= "\u30ff" or "\u4e00" <= ch <= "\u9fff" for ch in surface)


sudachi = dictionary.Dictionary(dict="core").create()
mode = tokenizer.Tokenizer.SplitMode.C
fugashi = Tagger()


def run_sudachi(text):
    return [(t.surface(), t.dictionary_form(), t.reading_form(), t.part_of_speech()) for t in sudachi.tokenize(text, mode)]


def run_fugashi(text):
    out = []
    for w in fugashi(text):
        f = w.feature
        out.append((w.surface, getattr(f, "lemma", None) or w.surface, getattr(f, "kana", None), (f.pos1, f.pos2)))
    return out


def bench(fn, text, n=100):
    times = []
    for _ in range(n):
        t0 = time.perf_counter()
        fn(text)
        times.append((time.perf_counter() - t0) * 1000)
    return statistics.median(times)


print("Versoes:", version("sudachipy"), version("fugashi"), version("unidic-lite"))
for pkg in ("sudachipy", "sudachidict_core", "fugashi", "unidic-lite"):
    md = metadata(pkg)
    print(f"  {pkg}: licenca={md.get('License') or md.get('License-Expression')}")

for name, text in TEXTS.items():
    sd = run_sudachi(text)
    fu = run_fugashi(text)
    sd_lem = {t[1] for t in sd if not is_neutral(t[0])}
    fu_lem = {t[1] for t in fu if not is_neutral(t[0])}
    jac = len(sd_lem & fu_lem) / len(sd_lem | fu_lem) if sd_lem | fu_lem else 1
    print(f"\n{name}: {text}")
    print(f"  Sudachi: {len(sd)} tokens, {len(sd_lem)} lemas unicos, {bench(run_sudachi, text):.2f} ms")
    print(f"    {[t[1] for t in sd]}")
    print(f"  fugashi: {len(fu)} tokens, {len(fu_lem)} lemas unicos, {bench(run_fugashi, text):.2f} ms")
    print(f"    {[t[1] for t in fu]}")
    print(f"  Jaccard dos lemas: {jac:.2f}")
