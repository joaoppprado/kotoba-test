from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient

from app.config import AppPaths
from app.main import create_app

from tests.helpers import BASE, FakeDictionary


@pytest.fixture
def app(tmp_path):
    base_path = tmp_path / "base.json"
    base_path.write_text(
        json.dumps([{"keys": BASE, "display": "base"}], ensure_ascii=False), encoding="utf-8"
    )
    paths = AppPaths(
        real_db=tmp_path / "app.db",
        demo_db=tmp_path / "demo.db",
        dictionary_db=tmp_path / "dictionary.db",
        base_words=base_path,
        jmdict_gz=tmp_path / "missing.gz",
    )
    return create_app(paths=paths, lookup=FakeDictionary(), base_terms=set(BASE))


@pytest.fixture
def client(app):
    with TestClient(app) as test_client:
        yield test_client
