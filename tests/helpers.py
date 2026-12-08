from __future__ import annotations

from app.dictionary import Entry

BASE = ["は", "が", "を", "に", "で", "と", "も", "の", "です", "ます", "する", "た", "て", "ね", "よ"]

T1 = "私は毎日日本語を勉強します。"
T2 = "猫が好きです。猫は可愛いです。猫が走ります。"
T3 = "2026年に東京でJLPT N5を受けました。"
T4 = "昨日、友だちと渋谷に行って、映画を見た。めっちゃ楽しかった！"
T6 = "「ねえ、見て！あの猫、めっちゃかわいい！」「また猫を見てる…」"

YOUTUBE_XML = """<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom" xmlns:yt="http://www.youtube.com/xml/schemas/2015" xmlns:media="http://search.yahoo.com/mrss/">
  <entry>
    <yt:videoId>abc12345678</yt:videoId>
    <title>Vídeo de teste</title>
    <published>2026-12-01T10:00:00+00:00</published>
    <author><name>Canal Teste</name></author>
    <media:group><media:thumbnail url="https://img.example/1.jpg"/></media:group>
  </entry>
</feed>"""


class FakeDictionary:
    ENTRIES = {
        "猫": ("ねこ", "cat", ("noun",)),
        "走る": ("はしる", "to run", ("verb",)),
        "可愛い": ("かわいい", "cute", ("adjective",)),
        "好き": ("すき", "liking", ("adjective",)),
        "勉強": ("べんきょう", "study", ("noun",)),
        "日本語": ("にほんご", "Japanese", ("noun",)),
        "毎日": ("まいにち", "every day", ("noun",)),
        "東京": ("とうきょう", "Tokyo", ("noun",)),
        "受ける": ("うける", "to receive", ("verb",)),
        "年": ("とし", "year", ("noun",)),
        "昨日": ("きのう", "yesterday", ("noun",)),
        "映画": ("えいが", "movie", ("noun",)),
        "渋谷": ("しぶや", "Shibuya", ("noun",)),
    }

    def lookup(self, term: str, pos: tuple[str, ...] = ()) -> Entry | None:
        data = self.ENTRIES.get(term)
        if not data:
            return None
        reading, gloss, entry_pos = data
        return Entry(term=term, reading=reading, gloss=gloss, pos=entry_pos, priority=1)
