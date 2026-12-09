from __future__ import annotations

import sqlite3
from dataclasses import dataclass


@dataclass(frozen=True)
class Knowledge:
    base: frozenset[str]
    known: frozenset[str]
    ignored: frozenset[str]

    def state(self, lemma: str, surface: str = "") -> str:
        candidates = {lemma, surface} - {""}
        if candidates & self.ignored:
            return "ignored"
        if candidates & self.known:
            return "known"
        if candidates & self.base:
            return "known"
        return "unknown"

    def is_known_term(self, term: str) -> bool:
        return term in self.known or term in self.base

    def is_ignored_term(self, term: str) -> bool:
        return term in self.ignored

    @classmethod
    def from_db(cls, conn: sqlite3.Connection, base_terms: set[str]) -> "Knowledge":
        known: set[str] = set()
        ignored: set[str] = set()
        for row in conn.execute("SELECT lemma_norm, status FROM word_knowledge"):
            (known if row["status"] == "known" else ignored).add(row["lemma_norm"])
        return cls(frozenset(base_terms), frozenset(known), frozenset(ignored))
