"""Etapa 0 - legendas: testa a biblioteca candidata (youtube-transcript-api) nos videos coletados."""
import json
import time
from pathlib import Path

from youtube_transcript_api import YouTubeTranscriptApi
from youtube_transcript_api._errors import (
    NoTranscriptFound,
    RequestBlocked,
    TranscriptsDisabled,
    VideoUnavailable,
)

VIDEOS = json.loads((Path(__file__).parent / "videos.json").read_text(encoding="utf-8"))
api = YouTubeTranscriptApi()

stats = {"manual": 0, "auto": 0, "nenhuma": 0, "erro": 0}
detalhes = []

for i, v in enumerate(VIDEOS, 1):
    vid = v["video_id"]
    try:
        tl = api.list(vid)
        entries = list(tl)
        ja = [t for t in entries if t.language_code == "ja"]
        manual = [t for t in ja if not t.is_generated]
        auto = [t for t in ja if t.is_generated]
        kind = "manual" if manual else ("auto" if auto else "nenhuma")
        stats[kind] += 1
        detalhes.append({"video_id": vid, "title": v["title"], "status": kind,
                         "manual_langs": sorted({t.language_code for t in manual}),
                         "auto_langs": sorted({t.language_code for t in auto}),
                         "total_transcricoes": len(entries)})
        print(f"[{i}/{len(VIDEOS)}] {vid} {kind} manual={len(manual)} auto={len(auto)} total={len(entries)}")
    except TranscriptsDisabled:
        stats["nenhuma"] += 1
        detalhes.append({"video_id": vid, "title": v["title"], "status": "desabilitada"})
        print(f"[{i}/{len(VIDEOS)}] {vid} legendas desabilitadas")
    except (NoTranscriptFound, VideoUnavailable) as e:
        stats["nenhuma"] += 1
        detalhes.append({"video_id": vid, "title": v["title"], "status": type(e).__name__})
        print(f"[{i}/{len(VIDEOS)}] {vid} {type(e).__name__}")
    except (RequestBlocked, Exception) as e:
        stats["erro"] += 1
        detalhes.append({"video_id": vid, "title": v["title"], "status": f"erro:{type(e).__name__}"})
        print(f"[{i}/{len(VIDEOS)}] {vid} ERRO {type(e).__name__}: {str(e)[:100]}")
    time.sleep(0.7)

total = len(VIDEOS)
print("\nRESUMO")
for k, n in stats.items():
    print(f"  {k}: {n} ({n/total*100:.0f}%)")
print(f"  legivel (manual+auto): {(stats['manual']+stats['auto'])/total*100:.0f}%")

json.dump(detalhes, open(Path(__file__).parent / "legendas.json", "w", encoding="utf-8"),
          ensure_ascii=False, indent=2)

# testa o download de uma legenda real
for d in detalhes:
    if d["status"] in ("manual", "auto"):
        try:
            t0 = time.time()
            fetched = api.fetch(d["video_id"], languages=["ja", "en"])
            text = " ".join(s.text for s in fetched)
            print(f"\nDownload teste {d['video_id']}: {len(text)} chars em {time.time()-t0:.1f}s")
            print("  inicio:", text[:80].replace("\n", " "))
        except Exception as e:
            print(f"\nDownload teste {d['video_id']} falhou: {type(e).__name__}: {str(e)[:100]}")
        break
