"""Etapa 0 - YouTube RSS: resolve canais, baixa feeds e coleta ~30 videos."""
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path

import httpx

OUT = Path(__file__).parent / "videos.json"
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}

CANDIDATES = [
    ("Speak Japanese Naturally", "SpeakJapaneseNaturally"),
    ("Japanese with Shun", "JapanesewithShun"),
    ("Onomappu", "Onomappu"),
    ("Japanese Ammo with Misa", "JapaneseAmmowithMisa"),
    ("Nihongo con Teppei", "nihongoconteppei"),
    ("Learn Japanese with Tanaka", "learnjapanesewithtanaka"),
]

NS = {
    "atom": "http://www.w3.org/2005/Atom",
    "yt": "http://www.youtube.com/xml/schemas/2015",
    "media": "http://search.yahoo.com/mrss/",
}


def resolve_channel(handle):
    url = f"https://www.youtube.com/@{handle}"
    r = httpx.get(url, headers=HEADERS, follow_redirects=True, timeout=30)
    if r.status_code != 200:
        return None, r.status_code
    m = re.search(r'"channelId":"(UC[\w-]{20,24})"', r.text) or re.search(r'channel_id=(UC[\w-]{20,24})', r.text)
    return (m.group(1) if m else None), r.status_code


channels = []
for name, handle in CANDIDATES:
    cid, status = resolve_channel(handle)
    print(f"{name}: @{handle} -> HTTP {status} | channelId={'ok' if cid else 'nao'}")
    if cid:
        channels.append({"name": name, "handle": handle, "channel_id": cid})
    if len(channels) == 5:
        break

videos = []
for ch in channels:
    feed_url = f"https://www.youtube.com/feeds/videos.xml?channel_id={ch['channel_id']}"
    r = httpx.get(feed_url, headers=HEADERS, timeout=30)
    print(f"RSS {ch['name']}: HTTP {r.status_code}")
    if r.status_code != 200:
        continue
    root = ET.fromstring(r.content)
    entries = root.findall("atom:entry", NS)
    print(f"  itens no feed: {len(entries)}")
    for entry in entries[:6]:
        vid = entry.findtext("yt:videoId", namespaces=NS)
        title = entry.findtext("atom:title", namespaces=NS)
        published = entry.findtext("atom:published", namespaces=NS)
        videos.append({
            "video_id": vid,
            "title": title,
            "channel": ch["name"],
            "channel_id": ch["channel_id"],
            "published": published,
            "url": f"https://www.youtube.com/watch?v={vid}",
        })

OUT.write_text(json.dumps(videos, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"total de videos coletados: {len(videos)} -> {OUT}")
