from __future__ import annotations

import os
import sqlite3
import uuid
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import urlsplit

import httpx
from fastapi import BackgroundTasks, Depends, FastAPI, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sudachipy import dictionary as sudachi_dictionary

from . import config, db, discovery, progress, ranking, renshuu, service, wanikani
from .analyze import analyze_text
from .dictionary import Lookup, NullDictionary, open_dictionary
from .jobs import run_jobs
from .knowledge import Knowledge
from .renshuu import RenshuuClient, RenshuuError, RenshuuStatus
from .subtitles import SubtitleUnavailable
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
               wanikani_client=None, renshuu_client=None, job_runner=None,
               http_client: httpx.Client | None = None) -> FastAPI:
    paths = paths or config.AppPaths()
    real_conn = db.connect(paths.real_db)
    db.init_db(real_conn)
    demo_conn = db.connect(paths.demo_db)
    db.init_db(demo_conn)
    demo_conn.close()
    discovery.seed_curated_sources(real_conn, paths.base_words.parent / "curated_sources.json")

    base = base_terms if base_terms is not None else config.load_base_terms(paths.base_words)
    lookup = lookup if lookup is not None else open_dictionary(paths.dictionary_db)
    tok = tokenizer or sudachi_dictionary.Dictionary(dict="core").tokenizer()

    app = FastAPI(title="kotoba", docs_url=None, redoc_url=None)

    @app.middleware("http")
    async def same_origin(request: Request, call_next):
        if request.method not in ("GET", "HEAD", "OPTIONS"):
            origin = request.headers.get("origin")
            if origin and urlsplit(origin).netloc != request.headers.get("host"):
                return Response(status_code=403)
        return await call_next(request)

    app.state.paths = paths
    app.state.real_conn = real_conn
    app.state.lookup = lookup
    app.state.tokenizer = tok
    app.state.base_terms = base
    app.state.wanikani = wanikani_client
    app.state.renshuu = renshuu_client
    app.state.job_runner = job_runner or run_jobs
    app.state.http = http_client or httpx.Client(timeout=30)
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

    def rs(request: Request):
        if request.app.state.renshuu is not None:
            return request.app.state.renshuu
        return RenshuuClient(os.environ.get("RENSHUU_API_KEY", ""))

    def content_path(request: Request) -> Path:
        return request.app.state.paths.demo_db if demo_on(request) else request.app.state.paths.real_db

    def safe_back(value: str | None) -> str:
        if value and value.startswith("/") and not value.startswith("//"):
            return value
        return "/descobrir"

    def schedule_jobs(request: Request, background: BackgroundTasks, job_ids: list[int]) -> None:
        if job_ids:
            background.add_task(
                request.app.state.job_runner,
                content_path(request),
                request.app.state.paths.dictionary_db,
                request.app.state.paths.base_words,
                job_ids,
                band_limits(request),
            )

    def base_ctx(request: Request, active: str, **extra):
        preview = request.query_params.get("tema")
        theme = preview if preview in ("light", "dark") else request.cookies.get(config.THEME_COOKIE, "dark")
        connection_count = sum((
            bool(request.app.state.wanikani.configured)
            if request.app.state.wanikani is not None
            else bool(os.environ.get("WANIKANI_TOKEN", "").strip()),
            bool(request.app.state.renshuu.configured)
            if request.app.state.renshuu is not None
            else bool(os.environ.get("RENSHUU_API_KEY", "").strip()),
        ))
        connection_summary = (
            "Nenhuma conexão configurada" if connection_count == 0
            else ("1 conexão configurada" if connection_count == 1
                  else f"{connection_count} conexões configuradas")
        )
        ctx = {
            "request": request,
            "theme": theme,
            "connection_count": connection_count,
            "connection_summary": connection_summary,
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
    def hoje(
        request: Request,
        conn: sqlite3.Connection = Depends(get_conn),
        erro: str | None = None,
        registro: dict | None = None,
    ):
        today = date.today()
        meta = int(db.get_setting(request.app.state.real_conn, "weekly_goal", "150") or 150)
        logs = progress.logs_for(conn, today)
        analyses = conn.execute("SELECT COUNT(*) AS n FROM analyses").fetchone()["n"]
        return templates.TemplateResponse(
            request=request, name="hoje.html",
            context=base_ctx(
                request, "hoje",
                meta=meta,
                semana_minutos=progress.week_minutes(conn, today),
                streak=progress.streak(conn, today),
                resumo=progress.summary(conn, request.app.state.base_terms),
                logs=logs,
                categorias=progress.CATEGORIES,
                categoria_label=dict(progress.CATEGORIES),
                charts={
                    "tempo": progress.weekly_minutes(conn, 12, today),
                    "vocab": progress.vocab_timeline(conn, request.app.state.base_terms),
                    "cobertura": progress.coverage_weeks(conn),
                },
                onboarding=(analyses == 0 and not logs) or request.query_params.get("intro") == "1",
                hoje_iso=today.isoformat(),
                min_date=(today - timedelta(days=30)).isoformat(),
                erro=erro or request.query_params.get("erro"),
                registro=registro or {},
                wanikani=WaniKaniStatus.from_db(conn, wk(request).configured),
                renshuu=RenshuuStatus.from_db(conn, rs(request).configured),
            ),
        )

    @app.post("/hoje/registrar")
    def hoje_registrar(
        request: Request,
        categoria: str = Form("reading"), minutos: int = Form(...), nota: str = Form(""),
        dia: str = Form(""), conn: sqlite3.Connection = Depends(get_conn),
    ):
        valid = {key for key, _ in progress.CATEGORIES}
        values = {"categoria": categoria, "minutos": minutos, "dia": dia, "nota": nota}
        try:
            day = date.fromisoformat(dia) if dia else date.today()
        except ValueError:
            return hoje(request, conn, erro="registro", registro=values)
        if (
            categoria not in valid or not 1 <= minutos <= 600
            or day > date.today() or day < date.today() - timedelta(days=30)
        ):
            return hoje(request, conn, erro="registro", registro=values)
        progress.add_log(conn, day, categoria, minutos, nota)
        return RedirectResponse("/#registro", status_code=303)

    @app.post("/hoje/registrar/{log_id}/excluir")
    def hoje_excluir(log_id: int, conn: sqlite3.Connection = Depends(get_conn)):
        progress.delete_log(conn, log_id)
        return RedirectResponse("/#registro", status_code=303)

    @app.get("/descobrir", response_class=HTMLResponse)
    def descobrir(request: Request, conn: sqlite3.Connection = Depends(get_conn)):
        q = request.query_params

        def num(name: str):
            try:
                return float(q.get(name)) if q.get(name) else None
            except ValueError:
                return None

        filters = {
            "fonte": int(q["fonte"]) if (q.get("fonte") or "").isdigit() else None,
            "cob_min": num("cob_min"),
            "cob_max": num("cob_max"),
            "dur_max": num("dur_max"),
            "legenda": q.get("legenda") or None,
            "salvos": q.get("salvos") == "1",
            "assistidos": q.get("assistidos") == "1",
            "sem_analise": q.get("sem_analise") == "1",
            "ordem": q.get("ordem") or "ranking",
        }
        cards = discovery.feed(
            conn,
            source_id=filters["fonte"],
            coverage_min=filters["cob_min"],
            coverage_max=filters["cob_max"],
            duration_max=int(filters["dur_max"] * 60) if filters["dur_max"] else None,
            subtitle=filters["legenda"],
            saved=filters["salvos"],
            watched=filters["assistidos"],
            no_analysis=filters["sem_analise"],
            band_limits=band_limits(request),
            sort=filters["ordem"],
        )
        band_min, band_max = band_limits(request)
        return templates.TemplateResponse(
            request=request, name="descobrir.html",
            context=base_ctx(
                request, "descobrir", feed=cards, sources=discovery.list_sources(conn),
                jobs=discovery.job_counts(conn), filters=filters,
                band_min=band_min, band_max=band_max, max_chars=config.MAX_TEXT_CHARS,
            ),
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
                context={
                    "request": request, "result": result, "analysis_id": analysis_id,
                    "error": error, "history": service.list_analyses(conn),
                    "history_oob": True,
                },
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
        voltar: str = Form(""), conn: sqlite3.Connection = Depends(get_conn),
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
        if is_htmx(request) and not voltar:
            return templates.TemplateResponse(
                request=request, name="partials/analysis_result.html",
                context={
                    "request": request, "result": result, "analysis_id": analysis_id,
                    "history": service.list_analyses(conn), "history_oob": True,
                },
            )
        return RedirectResponse(
            safe_back(voltar) if voltar else f"/analisar/historico/{analysis_id}", status_code=303
        )

    @app.post("/analisar/historico/{analysis_id}/excluir")
    def analisar_excluir(
        request: Request, analysis_id: int, conn: sqlite3.Connection = Depends(get_conn)
    ):
        service.delete_analysis(conn, analysis_id)
        return RedirectResponse("/analisar", status_code=303)

    @app.get("/configuracoes", response_class=HTMLResponse)
    def configuracoes(request: Request, conn: sqlite3.Connection = Depends(get_conn)):
        page_size = 10

        def page_number(name: str, total: int) -> int:
            try:
                value = int(request.query_params.get(name, "1"))
            except ValueError:
                value = 1
            pages = max(1, (total + page_size - 1) // page_size)
            return max(1, min(value, pages))

        known_total = service.knowledge_count(conn, "known")
        ignored_total = service.knowledge_count(conn, "ignored")
        pg_known = page_number("pg_conhecidas", known_total)
        pg_ignored = page_number("pg_ignoradas", ignored_total)
        return templates.TemplateResponse(
            request=request, name="configuracoes.html",
            context=base_ctx(
                request, "config",
                known=service.knowledge_page(conn, "known", page_size, (pg_known - 1) * page_size),
                ignored=service.knowledge_page(conn, "ignored", page_size, (pg_ignored - 1) * page_size),
                known_total=known_total,
                ignored_total=ignored_total,
                pg_conhecidas=pg_known,
                pg_ignoradas=pg_ignored,
                paginas_conhecidas=max(1, (known_total + page_size - 1) // page_size),
                paginas_ignoradas=max(1, (ignored_total + page_size - 1) // page_size),
                base_count=len(request.app.state.base_terms),
                dictionary_ready=not isinstance(request.app.state.lookup, NullDictionary),
                band_min=db.get_setting(request.app.state.real_conn, "band_min", "88"),
                band_max=db.get_setting(request.app.state.real_conn, "band_max", "96"),
                weekly_goal=db.get_setting(request.app.state.real_conn, "weekly_goal", "150"),
                wanikani=WaniKaniStatus.from_db(conn, wk(request).configured),
                renshuu=RenshuuStatus.from_db(conn, rs(request).configured),
                renshuu_terms=conn.execute(
                    "SELECT COUNT(*) AS n FROM renshuu_terms_cache"
                ).fetchone()["n"],
                wanikani_guru=conn.execute(
                    "SELECT COUNT(*) AS n FROM word_knowledge WHERE origin='wanikani' AND status='known'"
                ).fetchone()["n"],
                sources=discovery.list_sources(conn),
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

    @app.post("/configuracoes/meta")
    def mudar_meta(request: Request, minutos: int = Form(...)):
        if not 0 <= minutos <= 10080:
            return RedirectResponse("/configuracoes?erro=meta", status_code=303)
        db.set_setting(request.app.state.real_conn, "weekly_goal", str(minutos))
        return RedirectResponse("/configuracoes", status_code=303)

    @app.post("/configuracoes/tema")
    def mudar_tema(tema: str = Form("dark")):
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
        lemma: str = Form(...), voltar: str = Form("/configuracoes"),
        conn: sqlite3.Connection = Depends(get_conn),
    ):
        service.remove_knowledge(conn, lemma)
        return RedirectResponse(safe_back(voltar), status_code=303)

    @app.post("/configuracoes/ignoradas/remover")
    def remover_ignorada(
        lemma: str = Form(...), voltar: str = Form("/configuracoes"),
        conn: sqlite3.Connection = Depends(get_conn),
    ):
        service.remove_knowledge(conn, lemma)
        return RedirectResponse(safe_back(voltar), status_code=303)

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
        now = db.now_iso()
        for row in conn.execute("SELECT lemma_norm FROM word_knowledge WHERE origin = 'wanikani'").fetchall():
            conn.execute(
                "INSERT INTO knowledge_events (lemma_norm, status, origin, created_at) "
                "VALUES (?, 'removed', 'wanikani', ?)",
                (row["lemma_norm"], now),
            )
        conn.execute("DELETE FROM word_knowledge WHERE origin = 'wanikani'")
        conn.commit()
        db.set_setting(conn, "wanikani_enabled", "0")
        db.set_setting(conn, "wanikani_last_error", "")
        return RedirectResponse("/configuracoes?wanikani=desconectado", status_code=303)

    @app.post("/configuracoes/renshuu/testar")
    def renshuu_testar(request: Request, conn: sqlite3.Connection = Depends(get_conn)):
        client = rs(request)
        if not client.configured:
            return RedirectResponse("/configuracoes?renshuu=sem_token", status_code=303)
        try:
            client.test_connection()
        except RenshuuError as exc:
            db.set_setting(conn, "renshuu_last_error", exc.code)
            return RedirectResponse(f"/configuracoes?renshuu={exc.code}", status_code=303)
        db.set_setting(conn, "renshuu_last_error", "")
        return RedirectResponse("/configuracoes?renshuu=testado", status_code=303)

    @app.post("/configuracoes/renshuu/sincronizar")
    def renshuu_sincronizar(request: Request, conn: sqlite3.Connection = Depends(get_conn)):
        client = rs(request)
        if not client.configured:
            return RedirectResponse("/configuracoes?renshuu=sem_token", status_code=303)
        threshold = int(
            db.get_setting(request.app.state.real_conn, "renshuu_mastery", "70") or 70
        )
        try:
            client.sync(conn, threshold)
        except RenshuuError as exc:
            db.set_setting(conn, "renshuu_last_error", exc.code)
            return RedirectResponse(f"/configuracoes?renshuu={exc.code}", status_code=303)
        return RedirectResponse("/configuracoes?renshuu=ok", status_code=303)

    @app.post("/configuracoes/renshuu/desconectar")
    def renshuu_desconectar(request: Request, conn: sqlite3.Connection = Depends(get_conn)):
        now = db.now_iso()
        for row in conn.execute(
            "SELECT lemma_norm FROM word_knowledge WHERE origin = 'renshuu'"
        ).fetchall():
            conn.execute(
                "INSERT INTO knowledge_events (lemma_norm, status, origin, created_at) "
                "VALUES (?, 'removed', 'renshuu', ?)",
                (row["lemma_norm"], now),
            )
        conn.execute("DELETE FROM word_knowledge WHERE origin = 'renshuu'")
        try:
            wanikani.rebuild_known_words(conn, now)
        except sqlite3.Error:
            pass
        conn.commit()
        db.set_setting(conn, "renshuu_enabled", "0")
        db.set_setting(conn, "renshuu_last_error", "")
        return RedirectResponse("/configuracoes?renshuu=desconectado", status_code=303)

    @app.post("/configuracoes/renshuu/limiar")
    def renshuu_limiar(
        request: Request, mastery: int = Form(...), conn: sqlite3.Connection = Depends(get_conn)
    ):
        if not 0 <= mastery <= 100:
            return RedirectResponse("/configuracoes?renshuu=limiar_invalido", status_code=303)
        db.set_setting(request.app.state.real_conn, "renshuu_mastery", str(mastery))
        renshuu.rebuild_knowledge(conn, mastery)
        conn.commit()
        return RedirectResponse("/configuracoes?renshuu=limiar", status_code=303)

    @app.post("/descobrir/atualizar")
    def descobrir_atualizar(
        request: Request, background: BackgroundTasks, conn: sqlite3.Connection = Depends(get_conn)
    ):
        summary = discovery.fetch_all(conn, request.app.state.http)
        job_ids = discovery.enqueue_analysis(conn)
        schedule_jobs(request, background, job_ids)
        return RedirectResponse(
            f"/descobrir?atualizado={summary['materials']}&erros={summary['errors']}", status_code=303
        )

    @app.get("/descobrir/progresso", response_class=HTMLResponse)
    def descobrir_progresso(request: Request, conn: sqlite3.Connection = Depends(get_conn)):
        counts = discovery.job_counts(conn)
        current = urlsplit(request.headers.get("HX-Current-URL") or "/descobrir")
        voltar = current.path + (f"?{current.query}" if current.query else "")
        return templates.TemplateResponse(
            request=request, name="partials/progress.html",
            context={"request": request, "counts": counts, "voltar": voltar},
        )

    @app.post("/descobrir/manual")
    def descobrir_manual(
        request: Request, background: BackgroundTasks, url: str = Form(""), texto: str = Form(""),
        titulo: str = Form(""), conn: sqlite3.Connection = Depends(get_conn),
    ):
        if texto.strip():
            text = texto.strip()
            if len(text) > config.MAX_TEXT_CHARS:
                return RedirectResponse("/descobrir?erro=limite", status_code=303)
            item = {
                "url": f"urn:manual:{uuid.uuid4()}", "external_id": None,
                "title": titulo.strip() or text[:48], "author": "colado",
                "thumbnail": None, "published_at": None, "text": text,
            }
            material_id = discovery.upsert_material(conn, None, "text", item)
            knowledge = Knowledge.from_db(conn, request.app.state.base_terms)
            result = analyze_text(
                text, request.app.state.tokenizer, request.app.state.lookup, knowledge,
                band_limits(request),
            )
            service.save_analysis(conn, result, material_id)
            return RedirectResponse(f"/materiais/{material_id}", status_code=303)
        if url.strip():
            link = url.strip()
            if not link.startswith("http://") and not link.startswith("https://"):
                return RedirectResponse("/descobrir?erro=url", status_code=303)
            video_id = discovery.youtube_video_id(link)
            item = {
                "url": link, "external_id": video_id,
                "title": titulo.strip() or link, "author": None,
                "thumbnail": None, "published_at": None, "text": "",
            }
            material_id = discovery.upsert_material(conn, None, "video" if video_id else "text", item)
            conn.commit()
            if video_id:
                schedule_jobs(request, background, discovery.enqueue_analysis(conn, material_id))
            return RedirectResponse(f"/materiais/{material_id}", status_code=303)
        return RedirectResponse("/descobrir?erro=manual", status_code=303)

    @app.get("/materiais/{material_id}", response_class=HTMLResponse)
    def material_view(
        request: Request, material_id: int, conn: sqlite3.Connection = Depends(get_conn)
    ):
        data = discovery.material_detail(conn, material_id)
        if not data:
            raise HTTPException(status_code=404, detail="Material não encontrado.")
        subtitle = data["subtitle"]
        text = subtitle["text"] if subtitle and subtitle["text"].strip() else ""
        if not text and data["analysis"]:
            text = data["analysis"]["text"]
        if text.strip():
            knowledge = Knowledge.from_db(conn, request.app.state.base_terms)
            result = analyze_text(
                text, request.app.state.tokenizer, request.app.state.lookup,
                knowledge, band_limits(request),
            )
            if data["analysis"]:
                service.update_analysis(conn, data["analysis"]["id"], result)
            else:
                service.save_analysis(conn, result, material_id)
            data = discovery.material_detail(conn, material_id)
        rank = None
        if data["analysis"]:
            rank = ranking.score(
                conn, data["material"], data["analysis"]["id"],
                data["analysis"]["coverage_pct"], band_limits(request),
            )
        return templates.TemplateResponse(
            request=request, name="material.html",
            context=base_ctx(
                request, "descobrir", **data, erro=request.query_params.get("erro"),
                max_chars=config.MAX_TEXT_CHARS, rank=rank,
            ),
        )

    @app.post("/materiais/{material_id}/salvar")
    def material_salvar(
        material_id: int, voltar: str = Form("/descobrir"),
        conn: sqlite3.Connection = Depends(get_conn),
    ):
        discovery.toggle_saved(conn, material_id)
        return RedirectResponse(safe_back(voltar), status_code=303)

    @app.post("/materiais/{material_id}/assistido")
    def material_assistido(
        material_id: int, watched: str = Form("1"), voltar: str = Form("/descobrir"),
        conn: sqlite3.Connection = Depends(get_conn),
    ):
        discovery.mark_watched(conn, material_id, watched == "1")
        return RedirectResponse(safe_back(voltar), status_code=303)

    @app.post("/materiais/{material_id}/feedback")
    def material_feedback(
        material_id: int, feedback: str = Form(...), voltar: str = Form("/descobrir"),
        conn: sqlite3.Connection = Depends(get_conn),
    ):
        row = conn.execute("SELECT feedback FROM materials WHERE id = ?", (material_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Material não encontrado.")
        if feedback not in ("hard", "good", "easy"):
            return RedirectResponse(safe_back(voltar), status_code=303)
        new_value = None if row["feedback"] == feedback else feedback
        conn.execute(
            "UPDATE materials SET feedback = ?, updated_at = ? WHERE id = ?",
            (new_value, db.now_iso(), material_id),
        )
        conn.commit()
        return RedirectResponse(safe_back(voltar), status_code=303)

    @app.post("/materiais/{material_id}/legenda")
    def material_legenda(
        request: Request, material_id: int, texto: str = Form(""),
        conn: sqlite3.Connection = Depends(get_conn),
    ):
        if not texto.strip():
            return RedirectResponse(f"/materiais/{material_id}?erro=vazio", status_code=303)
        if len(texto) > config.MAX_TEXT_CHARS:
            return RedirectResponse(f"/materiais/{material_id}?erro=limite", status_code=303)
        discovery.save_subtitle(conn, material_id, texto, "pasted")
        knowledge = Knowledge.from_db(conn, request.app.state.base_terms)
        result = analyze_text(
            texto, request.app.state.tokenizer, request.app.state.lookup, knowledge,
            band_limits(request),
        )
        service.save_analysis(conn, result, material_id)
        return RedirectResponse(f"/materiais/{material_id}", status_code=303)

    @app.post("/materiais/{material_id}/reanalisar")
    def material_reanalisar(
        request: Request, background: BackgroundTasks, material_id: int,
        conn: sqlite3.Connection = Depends(get_conn),
    ):
        schedule_jobs(request, background, discovery.enqueue_analysis(conn, material_id, force=True))
        return RedirectResponse(f"/materiais/{material_id}", status_code=303)

    @app.post("/configuracoes/fontes")
    def fonte_adicionar(
        request: Request, kind: str = Form("youtube_channel"), name: str = Form(""),
        url: str = Form(""), conn: sqlite3.Connection = Depends(get_conn),
    ):
        try:
            discovery.add_source(conn, kind, name, url, request.app.state.http)
        except ValueError:
            return RedirectResponse("/configuracoes?fonte=erro#fontes", status_code=303)
        return RedirectResponse("/configuracoes?fonte=ok#fontes", status_code=303)

    @app.post("/configuracoes/fontes/{source_id}/alternar")
    def fonte_alternar(source_id: int, conn: sqlite3.Connection = Depends(get_conn)):
        discovery.toggle_source(conn, source_id)
        return RedirectResponse("/configuracoes#fontes", status_code=303)

    @app.post("/configuracoes/fontes/{source_id}/remover")
    def fonte_remover(source_id: int, conn: sqlite3.Connection = Depends(get_conn)):
        discovery.remove_source(conn, source_id)
        return RedirectResponse("/configuracoes#fontes", status_code=303)

    @app.exception_handler(404)
    def not_found(request: Request, exc):
        return templates.TemplateResponse(
            request=request, name="erro.html",
            context=base_ctx(request, "", code=404, message="Página não encontrada."),
            status_code=404,
        )

    return app
