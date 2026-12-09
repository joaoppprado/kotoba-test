from __future__ import annotations

from youtube_transcript_api import YouTubeTranscriptApi


class SubtitleUnavailable(Exception):
    pass


def fetch_youtube(video_id: str, api: YouTubeTranscriptApi | None = None) -> tuple[str, str]:
    api = api or YouTubeTranscriptApi()
    try:
        entries = list(api.list(video_id))
    except Exception as exc:
        name = type(exc).__name__
        if name == "TranscriptsDisabled":
            raise SubtitleUnavailable("legendas desabilitadas") from exc
        if name in ("NoTranscriptFound", "VideoUnavailable"):
            raise SubtitleUnavailable("sem legenda em japonês") from exc
        raise SubtitleUnavailable("não consegui ler a legenda") from exc

    japanese = [t for t in entries if t.language_code == "ja"]
    manual = [t for t in japanese if not t.is_generated]
    auto = [t for t in japanese if t.is_generated]
    chosen = manual[0] if manual else (auto[0] if auto else None)
    if chosen is None:
        raise SubtitleUnavailable("sem legenda em japonês")

    try:
        fetched = chosen.fetch()
    except Exception as exc:
        raise SubtitleUnavailable("falha ao baixar a legenda") from exc
    text = "\n".join(snippet.text for snippet in fetched)
    if not text.strip():
        raise SubtitleUnavailable("legenda vazia")
    return text, ("api_manual" if not chosen.is_generated else "api_auto")
