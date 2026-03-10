# ex-libris

> *"From the library of..."* — a personal book catalog and collection manager.

**ex-libris** is a personal book catalog with a REST API, a browser-based web frontend, and a CLI. Track what you're reading, what you've read, and what's next.

## Features

- Add, search, and remove books by title or author
- Look up books from [Open Library](https://openlibrary.org) — auto-fills title, author, ISBN, year, page count, and cover image
- Track reading status: `to-read`, `reading`, `read` with full change history
- Edit book metadata: title, author, ISBN, rating, notes, cover image, format, and category
- Cover image thumbnails downloaded from Open Library and stored locally; served at `/covers/{filename}`
- Format tracking: `Book` or `Audiobook`
- Flat categories — organize books into user-defined categories
- Tag books with freeform labels via a dedicated `tags` table (many-to-many)
- Add personal notes and ratings (1–5 stars)
- Currently Reading dashboard — books in progress ordered by time in that state
- Admin interface at `/admin` for managing categories (create, view, edit, delete)
- SQLite-backed local storage — no account required

## Architecture

```
ex-libris/
├── src/ex_libris/        # REST API + shared domain logic
│   ├── api/
│   │   ├── routes/       # FastAPI routers: books, authors, categories, tags, lookup
│   │   ├── schemas.py    # Pydantic request/response models
│   │   └── main.py       # App factory, CORS, router registration
│   ├── cli/              # Typer CLI (separate from the API)
│   ├── models.py         # SQLModel ORM models (Book, Author, Category, Tag, BookTag, StatusUpdate)
│   ├── crud.py           # Database operations
│   ├── covers.py         # Cover image download and local file storage
│   └── lookup.py         # Open Library integration
├── ex-libris-web/        # Browser frontend (page server only)
│   ├── main.py           # FastAPI page server (no data logic)
│   ├── templates/        # Jinja2 pages (base, library, reading, detail, add, admin)
│   └── components/       # Web Components (book-card, book-detail, admin-categories)
├── tests/                # pytest suite
└── migrations/           # Alembic migrations
```

The web frontend is an HTML shell server. All data operations are performed client-side by Alpine.js calling the REST API directly.
UI is built with **Web Components** (custom elements) — new UI markup should follow this pattern.

## Data Model

| Model | Description |
|---|---|
| `Book` | Core entity — title, author, status, format, rating, notes, category, tags |
| `Author` | Structured name (last / first / middle); one author per book |
| `Category` | Flat user-defined category; one per book |
| `Tag` | Freeform label; many-to-many with Book via `BookTag` |
| `StatusUpdate` | Audit log of every reading-status change |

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
uv run ex-libris-server
# or: uv run uvicorn ex_libris.api.main:app --reload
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

## API Endpoints

| Method | Path | Description |
|---|---|---|
| `GET/POST` | `/books` | List all books / create a book |
| `GET/PATCH/DELETE` | `/books/{id}` | Get, update, or delete a book |
| `PATCH` | `/books/{id}/status` | Update reading status |
| `GET` | `/books/{id}/status-history` | Full status change log |
| `GET` | `/books/currently-reading` | Books with status `reading` |
| `GET` | `/export` | Export full library as a portable JSON document |
| `POST` | `/export/import` | Import a library JSON export (idempotent) |
| `GET` | `/covers/{filename}` | Serve a stored cover image (public) |
| `GET/POST` | `/categories` | List / create categories |
| `GET/PATCH/DELETE` | `/categories/{id}` | Manage a category |
| `GET/POST` | `/tags` | List / create tags |
| `DELETE` | `/tags/{id}` | Delete a tag |
| `GET` | `/lookup` | Search Open Library |
| `GET` | `/lookup/work` | Fetch full work details from Open Library |

## Environment Variables

| Variable | Default | Description |
|---|---|---|
| `EX_LIBRIS_API_URL` | `http://localhost:8000` | API URL the *browser* uses (set in web frontend env) |
| `CORS_ORIGINS` | `http://localhost:3000,http://127.0.0.1:3000` | Comma-separated list of allowed CORS origins (set in API env) |
| `DATABASE_URL` | `sqlite:///ex_libris.db` | SQLAlchemy database URL |
| `COVERS_DIR` | `covers/` | Directory where cover images are stored and served from |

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

# Generate a new migration after model changes
uv run alembic revision --autogenerate -m "describe_change"
```

## License
MIT
