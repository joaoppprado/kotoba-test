# Kotoba

**A local-first Japanese study companion.** Kotoba measures how much of a Japanese text you already understand, helps you find material at your level, and keeps your study progress in one quiet place.

![Kotoba home screen](docs/screenshot.png)

## Why I built it

Kotoba is my first vibe-coded project. I built it around a real difficulty from my own Japanese studies: it is hard to know whether a video or article is actually at my level, and even harder to keep track of what I already know across different tools. I used AI to build the app and test the idea end to end.

It runs locally on my PC, keeps my study data in a local database, and leaves API tokens outside the project folder.

## What it does

### Hoje (Today)
- A study route with independent choices: register study time, discover material, analyze text, or check your progress.
- Weekly goal, streak, and WaniKani / Renshuu revision counts when those sources are connected.
- A progress summary and three charts: study time per week, known vocabulary over time, and average coverage of the material you consumed.

### Descobrir (Discover)
- Pulls material from the YouTube channels and RSS feeds you add.
- Ranks material by how well it fits your current level.
- Filters by source, coverage, duration, subtitle type, saved, watched, or not yet analyzed.
- Lets you save material, mark it as watched, and give feedback: difficult, good, or easy.

### Analisar (Analyze)
- Paste Japanese text or a subtitle.
- Get an estimated coverage percentage, the text colored by known / new / ignored words, and a list of the new words.
- Mark words as known or ignored and see the estimate update immediately.

### Configurações (Settings)
- Light and dark themes (dark is the default).
- Target coverage band and weekly goal.
- Demo mode with fictional data in a separate database.
- WaniKani and Renshuu connections, sources, manual known-word lists, and ignored words.

## Running it locally

You need Python 3.14 (the version this project was developed with).

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.asgi:app --reload
```

Open http://127.0.0.1:8000.

Optionally, set `WANIKANI_TOKEN`, `RENSHUU_API_KEY`, and `YOUTUBE_API_KEY` as environment variables (the app also reads a `.env` file kept outside the project). Everything works without them; the connected sources just add more context.

## Privacy

- Study data stays in a local SQLite database.
- API tokens are read from environment variables and are never displayed in the interface.
- Demo mode uses a separate database, so exploring it cannot touch your real data.
- Interface assets are served by the app itself; only material thumbnails load from YouTube.

## Credits

Kotoba would not exist without these projects and communities:

- [WaniKani](https://www.wanikani.com/) - vocabulary and review data. Kotoba is an unofficial WaniKani tool and is not affiliated with WaniKani.
- [Renshuu](https://www.renshuu.org/) - review and study data. Not affiliated with Renshuu.
- [JMdict / EDRDG](https://www.edrdg.org/) - Japanese dictionary data, licensed CC BY-SA 4.0.
- [SudachiPy](https://github.com/WorksApplications/SudachiPy) and [SudachiDict](https://github.com/WorksApplications/SudachiDict) - Japanese tokenization, Apache-2.0.
- [FastAPI](https://fastapi.tiangolo.com/), [Jinja2](https://jinja.palletsprojects.com/), and [Uvicorn](https://www.uvicorn.org/) - the Python web stack.
- [HTMX](https://htmx.org/), [Tailwind CSS](https://tailwindcss.com/), and [Chart.js](https://www.chartjs.org/) - interface behavior, styling, and charts.
- [SQLite](https://sqlite.org/) and [python-dotenv](https://github.com/theskumar/python-dotenv) - local storage and configuration.
- Impeccable - design direction, critique, and documentation.
- [YouTube](https://www.youtube.com/) - material sources. Kotoba is not affiliated with YouTube.
