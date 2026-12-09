from __future__ import annotations

import sqlite3

FEEDBACK_ADJ = {"hard": -30.0, "good": 0.0, "easy": -10.0}
FEEDBACK_LABEL = {"hard": "muito difícil", "good": "bom", "easy": "muito fácil"}
QUALITY = {"manual": 100.0, "pasted": 80.0, "rss": 80.0, "auto": 60.0}
QUALITY_LABEL = {"manual": "manual", "pasted": "colada", "rss": "texto do RSS", "auto": "automática"}


def _adj(value: float) -> str:
    return f"{value:+.0f}" if value else "0"


def band_score(coverage: float | None, limits: tuple[float, float]) -> float:
    if coverage is None:
        return 0.0
    low, high = limits
    if low <= coverage <= high:
        return 100.0
    distance = low - coverage if coverage < low else coverage - high
    return max(0.0, 100.0 - 3.0 * distance)


def repetition(conn: sqlite3.Connection, analysis_id: int) -> tuple[float, float, int]:
    row = conn.execute(
        "SELECT COUNT(*) AS unique_words, COALESCE(SUM(occurrences), 0) AS total "
        "FROM analysis_words WHERE analysis_id = ? AND state = 'unknown'",
        (analysis_id,),
    ).fetchone()
    if not row["unique_words"]:
        return 0.0, 1.0, 0
    average = row["total"] / row["unique_words"]
    score = min(100.0, max(0.0, 50.0 * (average - 1.0)))
    return score, average, row["unique_words"]


def source_adjustment(conn: sqlite3.Connection, source_id: int | None) -> tuple[float, int]:
    if not source_id:
        return 0.0, 0
    rows = conn.execute(
        "SELECT feedback FROM materials WHERE source_id = ? AND feedback IS NOT NULL "
        "ORDER BY updated_at DESC, id DESC LIMIT 5",
        (source_id,),
    ).fetchall()
    if not rows:
        return 0.0, 0
    average = sum(FEEDBACK_ADJ.get(row["feedback"], 0.0) for row in rows) / len(rows)
    return max(-10.0, min(10.0, average)), len(rows)


def score(
    conn: sqlite3.Connection, material, analysis_id: int, coverage: float | None,
    band_limits: tuple[float, float] = (88.0, 96.0),
) -> dict:
    coverage_score = band_score(coverage, band_limits)
    repetition_score, average_occurrences, unique_words = repetition(conn, analysis_id)
    quality = QUALITY.get(material["subtitle_status"], 50.0)
    feedback = FEEDBACK_ADJ.get(material["feedback"], 0.0)
    source, source_votes = source_adjustment(conn, material["source_id"])
    total = 0.6 * coverage_score + 0.3 * repetition_score + 0.1 * quality + feedback + source

    reasons = [
        f"cobertura {coverage:.1f}%" if coverage is not None else "cobertura n/d",
        f"repetição {average_occurrences:.1f}× por palavra nova" if unique_words else "sem palavras novas",
        f"legenda {QUALITY_LABEL.get(material['subtitle_status'], material['subtitle_status'])}",
    ]
    if material["feedback"]:
        reasons.append(f"seu feedback: {FEEDBACK_LABEL[material['feedback']]} ({_adj(feedback)})")
    if source_votes:
        reasons.append(f"média da fonte em {source_votes} voto(s): {_adj(source)}")

    return {
        "total": round(total, 1),
        "coverage": round(coverage_score, 1),
        "repetition": round(repetition_score, 1),
        "quality": quality,
        "feedback": feedback,
        "source": round(source, 1),
        "reasons": reasons,
    }
