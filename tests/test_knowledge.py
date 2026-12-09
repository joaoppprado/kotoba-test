from __future__ import annotations

from app.knowledge import Knowledge


def test_precedence_ignored_over_known_over_base():
    k = Knowledge(frozenset({"は"}), frozenset({"猫"}), frozenset({"東京"}))
    assert k.state("は") == "known"
    assert k.state("猫") == "known"
    assert k.state("東京") == "ignored"
    assert k.state("未知") == "unknown"


def test_ignored_wins_even_if_also_known():
    k = Knowledge(frozenset(), frozenset({"猫"}), frozenset({"猫"}))
    assert k.state("猫") == "ignored"


def test_surface_fallback():
    k = Knowledge(frozenset(), frozenset({"行く"}), frozenset())
    assert k.state("行く", "行った") == "known"
