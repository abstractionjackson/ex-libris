# ex-libris

> *"From the library of..."* — a personal book catalog and collection manager.

**ex-libris** is a personal book catalog with a REST API, a browser-based web frontend, and a CLI. Track what you're reading, what you've read, and what's next.

## Features

- Add, search, and remove books by title or author
- Look up books from [Open Library](https://openlibrary.org) — auto-fills title, author, ISBN, year, page count, and cover image
- Track reading status: `to-read`, `reading`, `read` with full change history
- Edit book metadata: title, author, ISBN, rating, notes, tags, cover image
- Cover image thumbnails fetched automatically from Open Library
- Tag books and add personal notes and ratings (1–5 stars)
- Currently Reading dashboard — books in progress ordered by time in that state
- SQLite-backed local storage — no account required

## Architecture

```
ex-libris/
├── src/ex_libris/        # REST API + shared domain logic
│   ├── api/              # FastAPI app, routes, schemas
│   ├── cli/              # Typer CLI (separate from the API)
│   ├── models.py         # SQLModel ORM models
│   ├── crud.py           # Database operations
│   └── lookup.py         # Open Library integration
├── ex-libris-web/        # Browser frontend (page server only)
│   ├── main.py           # FastAPI page server (no data logic)
│   └── templates/        # Jinja2 + Alpine.js + HTMX + PicoCSS
├── tests/                # pytest suite
└── migrations/           # Alembic migrations
```

The web frontend is an HTML shell server. All data operations are performed client-side by Alpine.js calling the REST API directly.

## Requirements

- Python 3.12+
- [`uv`](https://docs.astral.sh/uv/) (recommended) or `pip`

## Installation

```bash
git clone <repo-url>
cd ex-libris
uv sync --dev
```

## Running

**API server** (required for both web and CLI):
```bash
uv run uvicorn ex_libris.api.main:app --reload
# Listens on http://localhost:8000
# Interactive docs at http://localhost:8000/docs
```

**Web frontend**:
```bash
cd ex-libris-web
uv run uvicorn main:app --reload --port 3000
# Open http://localhost:3000
```

**CLI**:
```bash
uv run ex-libris --help
uv run ex-libris add "Dune" --author "Frank Herbert"
uv run ex-libris list
uv run ex-libris search "Herbert"
uv run ex-libris status "Dune" reading
```

## Environment Variables

| Variable | Default | Description |
|---|---|---|
| `EX_LIBRIS_API_URL` | `http://localhost:8000` | API URL the *browser* uses (set in web frontend env) |
| `CORS_ORIGINS` | `http://localhost:3000` | Comma-separated list of allowed CORS origins (set in API env) |

## Development

```bash
# Run tests
uv run pytest

# Lint
uv run ruff check .

# Format
uv run ruff format .

# Type check
uv run mypy src/

# Apply DB migrations
uv run alembic upgrade head
```

## License
MIT
