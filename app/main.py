from __future__ import annotations

import os
import sqlite3
from datetime import date
from pathlib import Path

from fastapi import Depends, FastAPI, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sudachipy import dictionary as sudachi_dictionary

from . import config, db, service
from .analyze import analyze_text
from .dictionary import Lookup, NullDictionary, open_dictionary
from .knowledge import Knowledge
from .wanikani import WaniKaniClient, WaniKaniError, WaniKaniStatus

BASE_DIR = Path(__file__).resolve().parent
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))

MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho",
         "agosto", "setembro", "outubro", "novembro", "dezembro"]
DIAS = ["segunda-feira", "terça-feira", "quarta-feira", "quinta-feira",
        "sexta-feira", "sábado", "domingo"]


def pt_date(day: date) -> str:
    return f"{DIAS[day.weekday()]}, {day.day} de {MESES[day.month - 1]}"


def create_app(paths: config.AppPaths | None = None, lookup: Lookup | None = None,
               tokenizer=None, base_terms: set[str] | None = None,
               wanikani_client=None) -> FastAPI:
    paths = paths or config.AppPaths()
    real_conn = db.connect(paths.real_db)
    db.init_db(real_conn)
    demo_conn = db.connect(paths.demo_db)
    db.init_db(demo_conn)
    demo_conn.close()

    base = base_terms if base_terms is not None else config.load_base_terms(paths.base_words)
    lookup = lookup if lookup is not None else open_dictionary(paths.dictionary_db)
    tok = tokenizer or sudachi_dictionary.Dictionary(dict="core").tokenizer()

    app = FastAPI(title="kotoba", docs_url=None, redoc_url=None)
    app.state.paths = paths
    app.state.real_conn = real_conn
    app.state.lookup = lookup
    app.state.tokenizer = tok
    app.state.base_terms = base
    app.state.wanikani = wanikani_client
    app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")

    def demo_on(request: Request) -> bool:
        return db.get_setting(request.app.state.real_conn, "demo_mode", "0") == "1"

    def band_limits(request: Request) -> tuple[float, float]:
        conn = request.app.state.real_conn
        low = float(db.get_setting(conn, "band_min", "88") or 88)
        high = float(db.get_setting(conn, "band_max", "96") or 96)
        return low, high

    def get_conn(request: Request):
        path = request.app.state.paths.demo_db if demo_on(request) else request.app.state.paths.real_db
        conn = db.connect(path)
        try:
            yield conn
        finally:
            conn.close()

    def wk(request: Request):
        if request.app.state.wanikani is not None:
            return request.app.state.wanikani
        return WaniKaniClient(os.environ.get("WANIKANI_TOKEN", ""))

    def base_ctx(request: Request, active: str, **extra):
        preview = request.query_params.get("tema")
        theme = preview if preview in ("light", "dark") else request.cookies.get(config.THEME_COOKIE, "light")
        ctx = {
            "request": request,
            "theme": theme,
            "demo": demo_on(request),
            "today": pt_date(date.today()),
            "nav": [
                {"href": "/", "label": "Hoje", "active": active == "hoje"},
                {"href": "/descobrir", "label": "Descobrir", "active": active == "descobrir"},
                {"href": "/analisar", "label": "Analisar", "active": active == "analisar"},
                {"href": "/configuracoes", "label": "Configurações", "active": active == "config"},
            ],
        }
        ctx.update(extra)
        return ctx

    def is_htmx(request: Request) -> bool:
        return request.headers.get("HX-Request") == "true"

    @app.get("/", response_class=HTMLResponse)
    def hoje(request: Request, conn: sqlite3.Connection = Depends(get_conn)):
        stats = {
            "analyses": conn.execute("SELECT COUNT(*) AS n FROM analyses").fetchone()["n"],
            "known": service.knowledge_count(conn, "known"),
            "ignored": service.knowledge_count(conn, "ignored"),
            "base": len(request.app.state.base_terms),
        }
        return templates.TemplateResponse(
            request=request, name="hoje.html",
            context=base_ctx(request, "hoje", stats=stats,
                             intro=request.query_params.get("intro") == "1",
                             wanikani=WaniKaniStatus.from_db(conn, wk(request).configured)),
        )

    @app.get("/descobrir", response_class=HTMLResponse)
    def descobrir(request: Request):
        return templates.TemplateResponse(
            request=request, name="descobrir.html", context=base_ctx(request, "descobrir")
        )

    @app.get("/analisar", response_class=HTMLResponse)
    def analisar_form(request: Request, conn: sqlite3.Connection = Depends(get_conn)):
        return templates.TemplateResponse(
            request=request,
            name="analisar.html",
            context=base_ctx(
                request, "analisar", result=None, analysis_id=None, error=None, text="",
                history=service.list_analyses(conn), max_chars=config.MAX_TEXT_CHARS,
            ),
        )

    @app.post("/analisar", response_class=HTMLResponse)
    def analisar(request: Request, text: str = Form(""), conn: sqlite3.Connection = Depends(get_conn)):
        error = None
        result = None
        analysis_id = None
        if not text.strip():
            error = "Cole um texto para analisar."
        elif len(text) > config.MAX_TEXT_CHARS:
            error = f"Texto com {len(text):,} caracteres; o limite é {config.MAX_TEXT_CHARS:,}."
        else:
            knowledge = Knowledge.from_db(conn, request.app.state.base_terms)
            result = analyze_text(
                text, request.app.state.tokenizer, request.app.state.lookup, knowledge,
                band_limits(request),
            )
            analysis_id = service.save_analysis(conn, result)

        if is_htmx(request):
            return templates.TemplateResponse(
                request=request, name="partials/analysis_result.html",
                context={"request": request, "result": result, "analysis_id": analysis_id, "error": error},
            )
        return templates.TemplateResponse(
            request=request, name="analisar.html",
            context=base_ctx(
                request, "analisar", result=result, analysis_id=analysis_id, error=error,
                text=text, history=service.list_analyses(conn), max_chars=config.MAX_TEXT_CHARS,
            ),
        )

    @app.get("/analisar/historico/{analysis_id}", response_class=HTMLResponse)
    def analisar_historico(
        request: Request, analysis_id: int, conn: sqlite3.Connection = Depends(get_conn)
    ):
        row = service.get_analysis(conn, analysis_id)
        if not row:
            raise HTTPException(status_code=404, detail="Análise não encontrada.")
        knowledge = Knowledge.from_db(conn, request.app.state.base_terms)
        result = analyze_text(
            row["text"], request.app.state.tokenizer, request.app.state.lookup, knowledge,
            band_limits(request),
        )
        service.update_analysis(conn, analysis_id, result)
        return templates.TemplateResponse(
            request=request, name="analisar.html",
            context=base_ctx(
                request, "analisar", result=result, analysis_id=analysis_id, error=None,
                text=row["text"], history=service.list_analyses(conn),
                max_chars=config.MAX_TEXT_CHARS,
            ),
        )

    @app.post("/analisar/{analysis_id}/palavra", response_class=HTMLResponse)
    def analisar_palavra(
        request: Request, analysis_id: int,
        lemma: str = Form(...), display: str = Form(...), action: str = Form(...),
        conn: sqlite3.Connection = Depends(get_conn),
    ):
        row = service.get_analysis(conn, analysis_id)
        if not row:
            raise HTTPException(status_code=404, detail="Análise não encontrada.")
        entry = request.app.state.lookup.lookup(lemma)
        service.mark_word(conn, lemma, display, entry.reading if entry else None, action)
        knowledge = Knowledge.from_db(conn, request.app.state.base_terms)
        result = analyze_text(
            row["text"], request.app.state.tokenizer, request.app.state.lookup, knowledge,
            band_limits(request),
        )
        service.update_analysis(conn, analysis_id, result)
        if is_htmx(request):
            return templates.TemplateResponse(
                request=request, name="partials/analysis_result.html",
                context={"request": request, "result": result, "analysis_id": analysis_id},
            )
        return RedirectResponse(f"/analisar/historico/{analysis_id}", status_code=303)

    @app.post("/analisar/historico/{analysis_id}/excluir")
    def analisar_excluir(
        request: Request, analysis_id: int, conn: sqlite3.Connection = Depends(get_conn)
    ):
        service.delete_analysis(conn, analysis_id)
        return RedirectResponse("/analisar", status_code=303)

    @app.get("/configuracoes", response_class=HTMLResponse)
    def configuracoes(request: Request, conn: sqlite3.Connection = Depends(get_conn)):
        return templates.TemplateResponse(
            request=request, name="configuracoes.html",
            context=base_ctx(
                request, "config",
                known=service.knowledge_list(conn, "known"),
                ignored=service.knowledge_list(conn, "ignored"),
                base_count=len(request.app.state.base_terms),
                dictionary_ready=not isinstance(request.app.state.lookup, NullDictionary),
                band_min=db.get_setting(request.app.state.real_conn, "band_min", "88"),
                band_max=db.get_setting(request.app.state.real_conn, "band_max", "96"),
                wanikani=WaniKaniStatus.from_db(conn, wk(request).configured),
                wanikani_guru=conn.execute(
                    "SELECT COUNT(*) AS n FROM word_knowledge WHERE origin='wanikani' AND status='known'"
                ).fetchone()["n"],
            ),
        )

    @app.post("/configuracoes/faixa")
    def mudar_faixa(
        request: Request, band_min: float = Form(...), band_max: float = Form(...)
    ):
        if not (0 <= band_min < band_max <= 100):
            return RedirectResponse("/configuracoes?erro=faixa", status_code=303)
        db.set_setting(request.app.state.real_conn, "band_min", f"{band_min:g}")
        db.set_setting(request.app.state.real_conn, "band_max", f"{band_max:g}")
        return RedirectResponse("/configuracoes", status_code=303)

    @app.post("/configuracoes/tema")
    def mudar_tema(tema: str = Form("light")):
        response = RedirectResponse("/configuracoes", status_code=303)
        response.set_cookie(
            config.THEME_COOKIE, "dark" if tema == "dark" else "light",
            max_age=60 * 60 * 24 * 365, samesite="lax",
        )
        return response

    @app.post("/configuracoes/demo")
    def mudar_demo(request: Request):
        real = request.app.state.real_conn
        current = db.get_setting(real, "demo_mode", "0") == "1"
        db.set_setting(real, "demo_mode", "0" if current else "1")
        if not current:
            demo_conn = db.connect(request.app.state.paths.demo_db)
            try:
                service.seed_demo(
                    demo_conn, request.app.state.base_terms,
                    request.app.state.tokenizer, request.app.state.lookup,
                )
            finally:
                demo_conn.close()
        return RedirectResponse("/configuracoes", status_code=303)

    @app.post("/configuracoes/conhecidas")
    def adicionar_conhecida(
        request: Request, palavra: str = Form(...), conn: sqlite3.Connection = Depends(get_conn)
    ):
        service.add_known(conn, palavra, request.app.state.lookup)
        return RedirectResponse("/configuracoes", status_code=303)

    @app.post("/configuracoes/conhecidas/remover")
    def remover_conhecida(
        lemma: str = Form(...), conn: sqlite3.Connection = Depends(get_conn)
    ):
        service.remove_knowledge(conn, lemma)
        return RedirectResponse("/configuracoes", status_code=303)

    @app.post("/configuracoes/ignoradas/remover")
    def remover_ignorada(
        lemma: str = Form(...), conn: sqlite3.Connection = Depends(get_conn)
    ):
        service.remove_knowledge(conn, lemma)
        return RedirectResponse("/configuracoes", status_code=303)

    @app.post("/configuracoes/importar")
    def importar_conhecidas(
        request: Request, linhas: str = Form(""), conn: sqlite3.Connection = Depends(get_conn)
    ):
        service.import_known(conn, linhas, request.app.state.lookup)
        return RedirectResponse("/configuracoes", status_code=303)

    @app.post("/configuracoes/wanikani/testar")
    def wanikani_testar(request: Request, conn: sqlite3.Connection = Depends(get_conn)):
        client = wk(request)
        if not client.configured:
            return RedirectResponse("/configuracoes?wanikani=sem_token", status_code=303)
        try:
            user = client.test_connection()
        except WaniKaniError as exc:
            db.set_setting(conn, "wanikani_last_error", exc.code)
            return RedirectResponse(f"/configuracoes?wanikani={exc.code}", status_code=303)
        db.set_setting(conn, "wanikani_username", str(user.get("username") or ""))
        db.set_setting(conn, "wanikani_level", str(user.get("level") or ""))
        db.set_setting(conn, "wanikani_last_error", "")
        return RedirectResponse("/configuracoes?wanikani=testado", status_code=303)

    @app.post("/configuracoes/wanikani/sincronizar")
    def wanikani_sincronizar(request: Request, conn: sqlite3.Connection = Depends(get_conn)):
        client = wk(request)
        if not client.configured:
            return RedirectResponse("/configuracoes?wanikani=sem_token", status_code=303)
        try:
            client.sync(conn)
        except WaniKaniError as exc:
            db.set_setting(conn, "wanikani_last_error", exc.code)
            return RedirectResponse(f"/configuracoes?wanikani={exc.code}", status_code=303)
        return RedirectResponse("/configuracoes?wanikani=ok", status_code=303)

    @app.post("/configuracoes/wanikani/desconectar")
    def wanikani_desconectar(request: Request, conn: sqlite3.Connection = Depends(get_conn)):
        conn.execute("DELETE FROM word_knowledge WHERE origin = 'wanikani'")
        conn.commit()
        db.set_setting(conn, "wanikani_enabled", "0")
        db.set_setting(conn, "wanikani_last_error", "")
        return RedirectResponse("/configuracoes?wanikani=desconectado", status_code=303)

    @app.exception_handler(404)
    def not_found(request: Request, exc):
        return templates.TemplateResponse(
            request=request, name="erro.html",
            context=base_ctx(request, "", code=404, message="Página não encontrada."),
            status_code=404,
        )

    return app
