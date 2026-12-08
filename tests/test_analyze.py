from __future__ import annotations

from app.analyze import analyze_text
from app.knowledge import Knowledge
from sudachipy import dictionary

from tests.helpers import BASE, T1, T2, T3, T4, FakeDictionary

TOKENIZER = dictionary.Dictionary(dict="core").tokenizer()
DICT = FakeDictionary()


def knowledge(known=(), ignored=()):
    return Knowledge(frozenset(BASE), frozenset(known), frozenset(ignored))


def run(text, known=(), ignored=()):
    return analyze_text(text, TOKENIZER, DICT, knowledge(known, ignored))


def test_particles_are_known():
    result = run(T1)
    particles = [t for t in result.tokens if t.surface in ("は", "を")]
    assert particles and all(t.state == "known" for t in particles)


def test_repeated_unknown_counts_each_occurrence_in_coverage():
    before = run(T2)
    after = run(T2, known={"猫"})
    cat = next(w for w in before.words if w.lemma == "猫")
    assert cat.occurrences == 3
    delta = after.coverage - before.coverage
    assert abs(delta - 3 / before.counted * 100) < 0.15


def test_ignored_leaves_denominator():
    before = run(T2)
    after = run(T2, ignored={"猫"})
    assert before.counted - after.counted == 3
    assert after.ignored == 3


def test_neutral_tokens_not_counted():
    result = run(T3)
    assert result.neutral > 0
    assert "2026" not in {w.lemma for w in result.words}
    assert all("JLPT" not in w.lemma for w in result.words)


def test_deterministic():
    a, b = run(T1), run(T1)
    assert a.coverage == b.coverage
    assert [(w.lemma, w.occurrences) for w in a.words] == [(w.lemma, w.occurrences) for w in b.words]


def test_empty_text():
    result = run("   ")
    assert result.coverage is None
    assert result.band == "na"
    assert result.words == []


def test_band_limits():
    result = run(T1)
    assert result.band in ("hard", "ideal", "easy")


def test_dictionary_reading_and_gloss():
    cat = next(w for w in run(T2).words if w.lemma == "猫")
    assert cat.reading == "ねこ"
    assert cat.gloss == "cat"


def test_word_list_uses_dictionary_form():
    result = run(T2)
    assert any(w.lemma == "走る" and w.display == "走る" for w in result.words)


def test_lexical_coverage_is_consistent():
    result = run(T4)
    assert result.lexical_coverage is not None
    assert 0 <= result.lexical_coverage <= 100


def test_segments_rebuild_text():
    for text in (T1, T2, T3, T4):
        assert "".join(s.text for s in run(text).segments) == text


def test_known_compound_merges_split_tokens():
    result = analyze_text("一つ", TOKENIZER, DICT, knowledge(known={"一つ"}))
    assert result.unknown == 0
    assert result.known == 2
