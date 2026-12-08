from __future__ import annotations

import unicodedata
from collections import Counter
from dataclasses import dataclass, field

from .dictionary import Lookup
from .knowledge import Knowledge


def has_japanese(text: str) -> bool:
    return any(
        "\u3040" <= ch <= "\u30ff" or "\u3400" <= ch <= "\u9fff" or "\uff66" <= ch <= "\uff9f"
        for ch in text
    )


def to_hiragana(text: str | None) -> str | None:
    if not text:
        return text
    out = []
    for ch in text:
        code = ord(ch)
        if 0x30A1 <= code <= 0x30F6:
            out.append(chr(code - 0x60))
        else:
            out.append(ch)
    return "".join(out)


def normalize_lemma(value: str) -> str:
    return unicodedata.normalize("NFKC", value).strip()


@dataclass
class Token:
    surface: str
    lemma: str
    reading: str | None
    pos: tuple[str, ...]
    start: int
    end: int
    state: str


@dataclass
class WordStat:
    lemma: str
    display: str
    reading: str | None
    gloss: str | None
    occurrences: int
    state: str


@dataclass
class Segment:
    text: str
    state: str


@dataclass
class AnalysisResult:
    text: str
    tokens: list[Token] = field(default_factory=list)
    words: list[WordStat] = field(default_factory=list)
    segments: list[Segment] = field(default_factory=list)
    total_tokens: int = 0
    known: int = 0
    unknown: int = 0
    ignored: int = 0
    neutral: int = 0
    coverage: float | None = None
    lexical_coverage: float | None = None
    band: str = "na"

    @property
    def counted(self) -> int:
        return self.known + self.unknown

    @property
    def text_chars(self) -> int:
        return len(self.text)


def _band(coverage: float | None, limits: tuple[float, float]) -> str:
    if coverage is None:
        return "na"
    low, high = limits
    if coverage < low:
        return "hard"
    if coverage > high:
        return "easy"
    return "ideal"


def _merge_known_compounds(tokens: list[Token], knowledge: Knowledge) -> None:
    """Se uma sequência contígua de tokens desconhecidos forma uma palavra conhecida
    (ex.: 一 + つ = 一つ), marca a sequência inteira como conhecida."""
    i = 0
    while i < len(tokens):
        merged = False
        for size in (3, 2):
            chunk = tokens[i:i + size]
            if len(chunk) < size:
                continue
            if any(t.state not in ("unknown", "known") for t in chunk):
                continue
            if all(t.state == "known" for t in chunk):
                continue
            if any(chunk[j].end != chunk[j + 1].start for j in range(size - 1)):
                continue
            joined = normalize_lemma("".join(t.surface for t in chunk))
            joined_lemma = normalize_lemma("".join(t.lemma for t in chunk))
            if knowledge.is_ignored_term(joined) or knowledge.is_ignored_term(joined_lemma):
                continue
            if knowledge.is_known_term(joined) or knowledge.is_known_term(joined_lemma):
                for token in chunk:
                    token.state = "known"
                merged = True
                break
        i += size if merged else 1


def analyze_text(
    text: str,
    tokenizer,
    dictionary: Lookup,
    knowledge: Knowledge,
    band_limits: tuple[float, float] = (88.0, 96.0),
) -> AnalysisResult:
    result = AnalysisResult(text=text)
    tokens: list[Token] = []

    for morph in tokenizer.tokenize(text):
        surface = morph.surface()
        lemma = normalize_lemma(morph.dictionary_form() or surface)
        pos = tuple(morph.part_of_speech())
        reading = to_hiragana(morph.reading_form()) if morph.reading_form() else None
        if not has_japanese(surface):
            state = "neutral"
        else:
            state = knowledge.state(lemma, surface)
        tokens.append(Token(surface, lemma, reading, pos, morph.begin(), morph.end(), state))

    _merge_known_compounds(tokens, knowledge)

    unknown_surfaces: dict[str, Counter] = {}
    unknown_pos: dict[str, tuple[str, ...]] = {}
    for token in tokens:
        if token.state == "known":
            result.known += 1
        elif token.state == "unknown":
            result.unknown += 1
            unknown_surfaces.setdefault(token.lemma, Counter())[token.surface] += 1
            unknown_pos.setdefault(token.lemma, token.pos)
        elif token.state == "ignored":
            result.ignored += 1
        else:
            result.neutral += 1

    result.tokens = tokens
    result.total_tokens = len(tokens)
    counted = result.known + result.unknown
    result.coverage = round(result.known / counted * 100, 1) if counted else None

    unique = {t.lemma for t in tokens if t.state in ("known", "unknown")}
    unique_known = {t.lemma for t in tokens if t.state == "known"}
    result.lexical_coverage = round(len(unique_known) / len(unique) * 100, 1) if unique else None
    result.band = _band(result.coverage, band_limits)

    words = []
    for lemma, counter in unknown_surfaces.items():
        entry = dictionary.lookup(lemma, unknown_pos.get(lemma, ()))
        words.append(
            WordStat(
                lemma=lemma,
                display=lemma,
                reading=(entry.reading if entry and entry.reading else None),
                gloss=(entry.gloss if entry else None),
                occurrences=sum(counter.values()),
                state="unknown",
            )
        )
    words.sort(key=lambda w: (-w.occurrences, w.lemma))
    result.words = words

    cursor = 0
    for token in tokens:
        if token.start > cursor:
            result.segments.append(Segment(text[cursor:token.start], "plain"))
        result.segments.append(Segment(token.surface, token.state))
        cursor = token.end
    if cursor < len(text):
        result.segments.append(Segment(text[cursor:], "plain"))

    return result
