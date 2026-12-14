from __future__ import annotations

import re
import sqlite3
from datetime import date

import httpx

from tests.helpers import T1, T2, YOUTUBE_XML

COVERAGE_RE = re.compile(r'([\d.]+)<span>%</span>')
ANALYSIS_ID_RE = re.compile(r"/analisar/(\d+)/palavra")
HTMX = {"HX-Request": "true"}


def coverage(html: str) -> float | None:
    match = COVERAGE_RE.search(html)
    return float(match.group(1)) if match else None


def analysis_id(html: str) -> int:
    match = ANALYSIS_ID_RE.search(html)
    assert match, "id da análise não apareceu no HTML"
    return int(match.group(1))


def analyze(client, text: str, htmx: bool = False) -> str:
    headers = HTMX if htmx else {}
    response = client.post("/analisar", data={"text": text}, headers=headers)
    assert response.status_code == 200
    return response.text


def test_four_screens(client):
    for path in ("/", "/descobrir", "/analisar", "/configuracoes"):
        response = client.get(path)
        assert response.status_code == 200, path
        assert "kotoba" in response.text


def test_analyze_creates_history(client):
    html = analyze(client, T1)
    assert "cobertura estimada" in html
    page = client.get("/analisar").text
    assert "私は毎日" in page


def test_htmx_returns_partial(client):
    html = analyze(client, T1, htmx=True)
    assert "<html" not in html.lower()
    assert "cobertura estimada" in html


def test_htmx_analysis_updates_history_oob(client):
    html = analyze(client, T1, htmx=True)
    assert 'hx-swap-oob="innerHTML"' in html
    assert 'id="historico"' in html
    assert "私は毎日" in html


def test_mark_known_recalculates(client, app):
    html = analyze(client, T2)
    aid = analysis_id(html)
    before = coverage(html)
    response = client.post(
        f"/analisar/{aid}/palavra",
        data={"lemma": "猫", "display": "猫", "action": "known"},
        headers=HTMX,
    )
    assert response.status_code == 200
    after = coverage(response.text)
    assert after is not None and before is not None and after > before
    assert 'hx-swap-oob="innerHTML"' in response.text
    assert 'value="猫"' not in response.text
    conn = sqlite3.connect(app.state.paths.real_db)
    row = conn.execute("SELECT status, origin FROM word_knowledge WHERE lemma_norm='猫'").fetchone()
    assert row == ("known", "manual")


def test_ignore_then_undo(client):
    html = analyze(client, T2)
    aid = analysis_id(html)
    client.post(
        f"/analisar/{aid}/palavra",
        data={"lemma": "猫", "display": "猫", "action": "ignored"},
        headers=HTMX,
    )
    page = client.get("/configuracoes").text
    assert "猫" in page
    response = client.post(
        "/configuracoes/ignoradas/remover", data={"lemma": "猫"}, follow_redirects=True
    )
    assert response.status_code == 200
    assert '<span class="font-jp">猫</span>' not in response.text


def test_hoje_register_updates_goal_panel(client):
    page = client.get("/").text
    assert 'id="meta-painel"' in page
    assert 'hx-select-oob="#meta-painel:outerHTML"' in page
    assert '<dialog id="registro-dialog"' in page


def test_theme_defaults_to_dark(client):
    page = client.get("/").text
    assert 'class="dark"' in page
    assert any(label in page for label in ("Nenhuma fonte configurada", "fonte configurada", "fontes configuradas"))
    assert 'class="dark"' not in client.get("/?tema=light").text


def test_theme_cookie_persists(client):
    client.post("/configuracoes/tema", data={"tema": "dark"})
    assert 'class="dark"' in client.get("/").text
    client.post("/configuracoes/tema", data={"tema": "light"})
    assert 'class="dark"' not in client.get("/").text


def test_demo_mode_isolated(client, app):
    analyze(client, T1)
    real = sqlite3.connect(app.state.paths.real_db).execute("SELECT COUNT(*) FROM analyses").fetchone()[0]
    client.post("/configuracoes/demo")
    page = client.get("/").text
    assert "Modo demo ligado" in page
    real_after = sqlite3.connect(app.state.paths.real_db).execute("SELECT COUNT(*) FROM analyses").fetchone()[0]
    assert real_after == real
    client.post("/configuracoes/demo")
    assert "Modo demo ligado" not in client.get("/").text


def test_empty_text_error(client):
    response = client.post("/analisar", data={"text": "   "})
    assert "Cole um texto para analisar" in response.text


def test_too_long_error(client):
    response = client.post("/analisar", data={"text": "あ" * 100_001})
    assert "o limite é" in response.text


def test_history_open_and_delete(client, app):
    aid = analysis_id(analyze(client, T1))
    opened = client.get(f"/analisar/historico/{aid}")
    assert opened.status_code == 200
    assert T1 in opened.text
    client.post(f"/analisar/historico/{aid}/excluir")
    conn = sqlite3.connect(app.state.paths.real_db)
    assert conn.execute("SELECT COUNT(*) FROM analyses WHERE id=?", (aid,)).fetchone()[0] == 0


def test_404_page(client):
    response = client.get("/nao-existe")
    assert response.status_code == 404
    assert "Página não encontrada" in response.text


def test_html_is_escaped(client):
    response = client.post("/analisar", data={"text": "<script>alert(1)</script>"})
    assert "<script>alert(1)</script>" not in response.text
    assert "&lt;script&gt;" in response.text


def test_config_add_and_remove_known(client):
    client.post("/configuracoes/conhecidas", data={"palavra": "東京"})
    assert '<span class="font-jp" lang="ja">東京</span>' in client.get("/configuracoes").text
    client.post("/configuracoes/conhecidas/remover", data={"lemma": "東京"})
    assert "東京" not in client.get("/configuracoes").text


def test_import_known(client):
    client.post("/configuracoes/importar", data={"linhas": "猫\n映画"})
    page = client.get("/configuracoes").text
    assert "猫" in page and "映画" in page


def test_band_setting_changes_chip(client):
    client.post("/configuracoes/faixa", data={"band_min": 50, "band_max": 70})
    assert "chip-ideal" in analyze(client, T1)
    client.post("/configuracoes/faixa", data={"band_min": 90, "band_max": 98})
    assert "chip-hard" in analyze(client, T1)


def test_invalid_band_rejected(client):
    response = client.post(
        "/configuracoes/faixa", data={"band_min": 90, "band_max": 80}, follow_redirects=True
    )
    assert "mínimo menor que o máximo" in response.text


def test_onboarding_hides_after_first_analysis(client):
    assert "Comece por aqui" in client.get("/").text
    analyze(client, T1)
    assert "Comece por aqui" not in client.get("/").text
    assert "Comece por aqui" in client.get("/?intro=1").text


class FakeWK:
    configured = True

    def test_connection(self):
        return {"username": "tester", "level": 3}

    def sync(self, conn):
        from app import db

        for key, value in {
            "wanikani_last_sync": "2026-12-08T18:00:00+00:00",
            "wanikani_username": "tester",
            "wanikani_level": "3",
            "wanikani_last_error": "",
            "wanikani_enabled": "1",
        }.items():
            db.set_setting(conn, key, value)
        conn.execute("DELETE FROM wanikani_summary_cache")
        conn.execute(
            "INSERT INTO wanikani_summary_cache (id, fetched_at, reviews_available, lessons_available, next_review_at) "
            "VALUES (1, 'x', 7, 3, NULL)"
        )
        conn.execute(
            "INSERT INTO word_knowledge (lemma_norm, display, reading, status, origin, created_at, updated_at) "
            "VALUES ('猫', '猫', NULL, 'known', 'wanikani', 'x', 'x') ON CONFLICT(lemma_norm) DO NOTHING"
        )
        conn.commit()
        return {"guru_words": 1, "reviews": 7, "lessons": 3}


class BadWK:
    configured = True

    def test_connection(self):
        from app.wanikani import WaniKaniError

        raise WaniKaniError("auth", "Token inválido.")

    def sync(self, conn):
        from app.wanikani import WaniKaniError

        raise WaniKaniError("auth", "Token inválido.")


def test_wanikani_sem_token(client, monkeypatch):
    monkeypatch.delenv("WANIKANI_TOKEN", raising=False)
    assert "não configurado" in client.get("/configuracoes").text
    response = client.post("/configuracoes/wanikani/sincronizar", follow_redirects=True)
    assert "Nenhum token configurado" in response.text


def test_wanikani_sync_and_disconnect(client):
    client.app.state.wanikani = FakeWK()
    response = client.post("/configuracoes/wanikani/sincronizar", follow_redirects=True)
    assert "WaniKani sincronizado" in response.text
    assert "conectado" in response.text
    assert "<b>7</b>" in client.get("/").text
    client.post("/configuracoes/wanikani/desconectar", follow_redirects=True)
    assert "desconectado" in client.get("/configuracoes").text
    conn = sqlite3.connect(client.app.state.paths.real_db)
    assert conn.execute("SELECT COUNT(*) FROM word_knowledge WHERE origin='wanikani'").fetchone()[0] == 0


def test_wanikani_auth_error_keeps_cache(client):
    client.app.state.wanikani = FakeWK()
    client.post("/configuracoes/wanikani/sincronizar")
    client.app.state.wanikani = BadWK()
    response = client.post("/configuracoes/wanikani/sincronizar", follow_redirects=True)
    assert "Token inválido" in response.text
    assert "Revisões 7" in response.text


def test_source_add_toggle_remove(client, app):
    response = client.post(
        "/configuracoes/fontes",
        data={"kind": "youtube_channel", "name": "Canal QA",
              "url": "https://www.youtube.com/channel/UC12345678901234567890"},
        follow_redirects=True,
    )
    assert "Canal QA" in response.text
    conn = sqlite3.connect(app.state.paths.real_db)
    sid = conn.execute("SELECT id FROM sources WHERE name='Canal QA'").fetchone()[0]
    client.post(f"/configuracoes/fontes/{sid}/alternar")
    assert sqlite3.connect(app.state.paths.real_db).execute(
        "SELECT enabled FROM sources WHERE id=?", (sid,)).fetchone()[0] == 0
    client.post(f"/configuracoes/fontes/{sid}/remover")
    assert sqlite3.connect(app.state.paths.real_db).execute(
        "SELECT COUNT(*) FROM sources").fetchone()[0] == 0


def test_source_invalid_url(client, app):
    response = client.post(
        "/configuracoes/fontes", data={"kind": "rss", "name": "x", "url": "nao-e-url"},
        follow_redirects=True,
    )
    assert "Não consegui adicionar" in response.text
    assert sqlite3.connect(app.state.paths.real_db).execute(
        "SELECT COUNT(*) FROM sources").fetchone()[0] == 0


def test_descobrir_atualizar_with_mock_feed(client, app):
    def handler(request):
        if "feeds/videos.xml" in str(request.url):
            return httpx.Response(200, content=YOUTUBE_XML.encode())
        return httpx.Response(404)

    client.app.state.http = httpx.Client(transport=httpx.MockTransport(handler))
    client.app.state.job_runner = lambda *args, **kwargs: None
    client.post(
        "/configuracoes/fontes",
        data={"kind": "youtube_channel", "name": "Canal Mock",
              "url": "https://www.youtube.com/channel/UC12345678901234567890"},
    )
    response = client.post("/descobrir/atualizar", follow_redirects=True)
    assert "Vídeo de teste" in response.text
    conn = sqlite3.connect(app.state.paths.real_db)
    assert conn.execute("SELECT COUNT(*) FROM materials").fetchone()[0] == 1
    assert conn.execute("SELECT COUNT(*) FROM jobs WHERE status='pending'").fetchone()[0] == 1


def test_manual_text_analyzed(client):
    response = client.post(
        "/descobrir/manual", data={"texto": T1, "titulo": "Texto manual QA"},
        follow_redirects=True,
    )
    assert "Texto manual QA" in response.text
    assert "cobertura" in response.text


def test_paste_subtitle_then_mark_word(client, app):
    client.post("/descobrir/manual", data={"url": "https://example.com/artigo", "titulo": "Artigo QA"})
    db_path = app.state.paths.real_db
    mid = sqlite3.connect(db_path).execute(
        "SELECT id FROM materials WHERE title='Artigo QA'").fetchone()[0]
    response = client.post(f"/materiais/{mid}/legenda", data={"texto": T2}, follow_redirects=True)
    assert "猫" in response.text
    aid, before = sqlite3.connect(db_path).execute(
        "SELECT id, coverage_pct FROM analyses WHERE material_id=? ORDER BY id DESC LIMIT 1", (mid,)
    ).fetchone()
    client.post(
        f"/analisar/{aid}/palavra",
        data={"lemma": "猫", "display": "猫", "action": "known", "voltar": f"/materiais/{mid}"},
    )
    after = sqlite3.connect(db_path).execute(
        "SELECT coverage_pct FROM analyses WHERE id=?", (aid,)).fetchone()[0]
    assert after > before


def test_material_htmx_word_action_redirects_back(client, app):
    client.post("/descobrir/manual", data={"texto": T2, "titulo": "Mat HTMX pagina"})
    db_path = app.state.paths.real_db
    mid = sqlite3.connect(db_path).execute(
        "SELECT id FROM materials WHERE title='Mat HTMX pagina'").fetchone()[0]
    aid = sqlite3.connect(db_path).execute(
        "SELECT id FROM analyses WHERE material_id=? ORDER BY id DESC LIMIT 1", (mid,)
    ).fetchone()[0]
    page = client.get(f"/materiais/{mid}").text
    assert 'id="material-page"' in page
    assert 'hx-select="#material-page"' in page
    response = client.post(
        f"/analisar/{aid}/palavra",
        data={"lemma": "猫", "display": "猫", "action": "known", "voltar": f"/materiais/{mid}"},
        headers=HTMX, follow_redirects=False,
    )
    assert response.status_code == 303
    assert response.headers["location"] == f"/materiais/{mid}"


def test_watched_moves_out_of_default_feed(client, app):
    client.post("/descobrir/manual", data={"texto": T1, "titulo": "Para assistir QA"})
    mid = sqlite3.connect(app.state.paths.real_db).execute(
        "SELECT id FROM materials WHERE title='Para assistir QA'").fetchone()[0]
    client.post(f"/materiais/{mid}/assistido", data={"watched": "1", "voltar": "/descobrir"})
    assert "Para assistir QA" not in client.get("/descobrir").text
    assert "Para assistir QA" in client.get("/descobrir?assistidos=1").text


def test_progress_partial_refreshes_feed_when_done(client, app):
    conn = sqlite3.connect(app.state.paths.real_db)
    conn.execute("INSERT INTO jobs (kind, ref_id, status, created_at) VALUES ('analyze_material', 1, 'pending', 'x')")
    conn.commit()
    headers = {"HX-Current-URL": "http://127.0.0.1:8000/descobrir?fonte=3"}
    response = client.get("/descobrir/progresso", headers=headers)
    assert "na fila" in response.text
    assert 'hx-trigger="load"' not in response.text
    assert response.headers.get("HX-Refresh") is None
    conn.execute("UPDATE jobs SET status='done'")
    conn.commit()
    response = client.get("/descobrir/progresso", headers=headers)
    assert 'hx-swap-oob="outerHTML"' in response.text
    assert 'hx-get="/descobrir?fonte=3"' in response.text
    assert response.headers.get("HX-Refresh") is None


def test_marking_word_known_propagates_to_other_materials(client, app):
    from app import discovery

    client.post("/descobrir/manual", data={"texto": T2, "titulo": "Mat A"})
    client.post("/descobrir/manual", data={"texto": T2, "titulo": "Mat B"})
    db_path = app.state.paths.real_db
    conn = sqlite3.connect(db_path)
    aid_a = conn.execute(
        "SELECT id FROM analyses WHERE material_id=(SELECT id FROM materials WHERE title='Mat A')"
    ).fetchone()[0]
    bid = conn.execute("SELECT id FROM materials WHERE title='Mat B'").fetchone()[0]
    before = conn.execute("SELECT coverage_pct FROM analyses WHERE material_id=?", (bid,)).fetchone()[0]
    conn.close()

    client.post(
        f"/analisar/{aid_a}/palavra",
        data={"lemma": "猫", "display": "猫", "action": "known", "voltar": "/descobrir"},
    )

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    card = next(
        c for c in discovery.feed(conn)["analyzed"] if c["material"]["id"] == bid
    )
    assert "猫" not in {w["lemma"] for w in card["words"]}
    conn.close()

    client.get(f"/materiais/{bid}")
    conn = sqlite3.connect(db_path)
    after = conn.execute("SELECT coverage_pct FROM analyses WHERE material_id=?", (bid,)).fetchone()[0]
    stale = conn.execute(
        "SELECT COUNT(*) FROM analysis_words WHERE analysis_id=(SELECT MAX(id) FROM analyses WHERE material_id=?) AND lemma='猫'",
        (bid,),
    ).fetchone()[0]
    conn.close()
    assert after > before
    assert stale == 0


def test_cross_origin_post_is_rejected(client, app):
    data = {"categoria": "reading", "minutos": 10, "dia": date.today().isoformat()}
    response = client.post("/hoje/registrar", data=data, headers={"Origin": "https://evil.example"})
    assert response.status_code == 403
    assert sqlite3.connect(app.state.paths.real_db).execute(
        "SELECT COUNT(*) FROM study_logs").fetchone()[0] == 0
    ok = client.post(
        "/hoje/registrar", data=data, headers={"Origin": "http://testserver"},
        follow_redirects=False,
    )
    assert ok.status_code == 303


def test_hoje_registrar_e_excluir(client, app):
    today = date.today().isoformat()
    response = client.post(
        "/hoje/registrar",
        data={"categoria": "reading", "minutos": 20, "dia": today, "nota": "artigo"},
        follow_redirects=True,
    )
    assert "20 min" in response.text
    assert "artigo" in response.text
    log_id = sqlite3.connect(app.state.paths.real_db).execute("SELECT id FROM study_logs").fetchone()[0]
    client.post(f"/hoje/registrar/{log_id}/excluir")
    assert "Nada registrado hoje" in client.get("/").text


def test_hoje_registro_invalido(client):
    response = client.post(
        "/hoje/registrar",
        data={"categoria": "reading", "minutos": 0, "dia": date.today().isoformat()},
        follow_redirects=True,
    )
    assert "Registro inválido" in response.text


def test_hoje_registro_invalido_preserva_valores(client):
    response = client.post(
        "/hoje/registrar",
        data={"categoria": "reading", "minutos": 0, "dia": date.today().isoformat(), "nota": "rascunho"},
    )
    assert "Registro inválido" in response.text
    assert 'value="rascunho"' in response.text
    assert '<option value="reading" selected>' in response.text


def test_meta_semanal_setting(client):
    client.post("/configuracoes/meta", data={"minutos": 200})
    assert "de 200 minutos" in client.get("/").text


def test_hoje_estados_vazios(client):
    page = client.get("/").text
    assert "Sem dados ainda" in page
    assert "Marque palavras como" in page
    assert "Marque um material como assistido" in page


def test_hoje_graficos_com_dados(client, app):
    today = date.today().isoformat()
    client.post("/hoje/registrar", data={"categoria": "reading", "minutos": 15, "dia": today})
    conn = sqlite3.connect(app.state.paths.real_db)
    conn.execute(
        "INSERT INTO knowledge_events (lemma_norm, status, origin, created_at) "
        "VALUES ('猫', 'known', 'manual', ?)",
        (today + "T10:00:00+00:00",),
    )
    conn.execute(
        "INSERT INTO materials (kind, url, title, watched, consumed_at, consumed_coverage, created_at, updated_at) "
        "VALUES ('video', 'u', 'm', 1, ?, 80, 'x', 'x')",
        (today + "T10:00:00+00:00",),
    )
    conn.commit()
    page = client.get("/").text
    for chart in ("tempo", "vocab", "cobertura"):
        assert f'id="chart-{chart}"' in page


class FakeRenshuu:
    configured = True

    def test_connection(self):
        return {"today": 5, "total": 314, "usage": {}}

    def sync(self, conn, threshold):
        from app import db, renshuu

        now = db.now_iso()
        conn.execute(
            "INSERT OR REPLACE INTO renshuu_profile_cache (id, fetched_at, today_all, total_studied, streak_days) "
            "VALUES (1, ?, 5, 314, 3)",
            (now,),
        )
        conn.execute(
            "INSERT OR REPLACE INTO renshuu_usage_cache (id, fetched_at, calls_today, daily_allowance) "
            "VALUES (1, ?, 10, 500)",
            (now,),
        )
        conn.execute(
            "INSERT OR REPLACE INTO renshuu_schedule_cache (schedule_id, name, booktype, reviews_today, new_today, updated_at) "
            "VALUES (1, 'Vocab', 'vocab', 12, 2, ?)",
            (now,),
        )
        conn.executemany(
            "INSERT OR REPLACE INTO renshuu_terms_cache (term_id, kanji, hiragana, mastery, term_type, updated_at) "
            "VALUES (?, ?, ?, ?, 'vocab', ?)",
            [(1, "猫", "ねこ", 90, now), (2, "犬", "いぬ", 40, now)],
        )
        renshuu.rebuild_knowledge(conn, threshold, now)
        for key, value in {
            "renshuu_last_sync": now,
            "renshuu_last_error": "",
            "renshuu_enabled": "1",
        }.items():
            db.set_setting(conn, key, value)
        conn.commit()
        return {"known": 1}


class BadRenshuu:
    configured = True

    def test_connection(self):
        from app.renshuu import RenshuuError

        raise RenshuuError("auth", "Chave inválida.")

    def sync(self, conn, threshold):
        from app.renshuu import RenshuuError

        raise RenshuuError("auth", "Chave inválida.")


def test_renshuu_sem_token(client, monkeypatch):
    monkeypatch.delenv("RENSHUU_API_KEY", raising=False)
    assert "Renshuu" in client.get("/configuracoes").text
    response = client.post("/configuracoes/renshuu/sincronizar", follow_redirects=True)
    assert "Nenhuma chave configurada" in response.text


def test_renshuu_sync_threshold_disconnect(client, app):
    client.app.state.renshuu = FakeRenshuu()
    response = client.post("/configuracoes/renshuu/sincronizar", follow_redirects=True)
    assert "Renshuu sincronizado" in response.text
    assert "conectado" in response.text
    assert "hoje 5 · total 314" in client.get("/").text

    client.post("/configuracoes/renshuu/limiar", data={"mastery": 30}, follow_redirects=True)
    conn = sqlite3.connect(app.state.paths.real_db)
    known = {
        row[0] for row in conn.execute("SELECT lemma_norm FROM word_knowledge WHERE origin = 'renshuu'")
    }
    assert known == {"猫", "犬"}
    conn.close()

    client.post("/configuracoes/renshuu/desconectar", follow_redirects=True)
    conn = sqlite3.connect(app.state.paths.real_db)
    assert conn.execute("SELECT COUNT(*) FROM word_knowledge WHERE origin = 'renshuu'").fetchone()[0] == 0
    conn.close()
    assert "desconectado" in client.get("/configuracoes").text


def test_renshuu_auth_error(client):
    client.app.state.renshuu = BadRenshuu()
    response = client.post("/configuracoes/renshuu/sincronizar", follow_redirects=True)
    assert "Chave inválida" in response.text


def test_card_actions_keep_filters_and_swap_feed(client):
    client.post("/descobrir/manual", data={"texto": T1, "titulo": "Mat HTMX"})
    page = client.get("/descobrir?ordem=coverage").text
    assert 'hx-select="#feed"' in page
    assert 'name="voltar" value="/descobrir?ordem=coverage"' in page


def test_secondary_filters_are_grouped(client):
    page = client.get("/descobrir").text
    assert "Mais filtros" in page
    assert 'name="dur_max"' in page
    assert 'name="legenda"' in page


def test_feedback_muda_ordem(client, app):
    from app import discovery

    client.post("/descobrir/manual", data={"texto": T1, "titulo": "Mat A"})
    client.post("/descobrir/manual", data={"texto": T2, "titulo": "Mat B"})
    conn = sqlite3.connect(app.state.paths.real_db)
    conn.row_factory = sqlite3.Row
    mid = conn.execute("SELECT id FROM materials WHERE title='Mat B'").fetchone()[0]
    before = [c["material"]["title"] for c in discovery.feed(conn)["analyzed"]]
    assert before == ["Mat B", "Mat A"]
    client.post(f"/materiais/{mid}/feedback", data={"feedback": "hard", "voltar": "/descobrir"})
    after = [c["material"]["title"] for c in discovery.feed(conn)["analyzed"]]
    assert after == ["Mat A", "Mat B"]
    assert conn.execute("SELECT feedback FROM materials WHERE id=?", (mid,)).fetchone()[0] == "hard"
    conn.close()


def test_config_pagina_conhecidas(client):
    for i in range(12):
        client.post("/configuracoes/conhecidas", data={"palavra": f"w{i:02d}"})
    page = client.get("/configuracoes").text
    assert page.count('action="/configuracoes/conhecidas/remover"') == 10
    assert "página 1 de 2" in page
    page2 = client.get("/configuracoes?pg_conhecidas=2").text
    assert page2.count('action="/configuracoes/conhecidas/remover"') == 2
    assert "página 2 de 2" in page2
    response = client.post(
        "/configuracoes/conhecidas/remover",
        data={"lemma": "w00", "voltar": "/configuracoes?pg_conhecidas=2#conhecimento"},
        follow_redirects=False,
    )
    assert response.headers["location"] == "/configuracoes?pg_conhecidas=2#conhecimento"
