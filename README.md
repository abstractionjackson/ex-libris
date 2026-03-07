# ex-libris

> *"From the library of..."* — a personal book catalog and collection manager.

**ex-libris** is a command-line tool for tracking your personal book collection: what you own, what you've read, what you want to read next, and notes along the way.

## Features
- Add, search, and remove books by title, author, or ISBN
- Track reading status: `to-read`, `reading`, `read`
- Tag books and filter by tag
- Add personal notes and ratings
- SQLite-backed local storage — no account required

## Requirements
- Python 3.12+
- [`uv`](https://docs.astral.sh/uv/) (recommended) or `pip`

## Installation

```bash
# Clone the repo
git clone <repo-url>
cd ex-libris

# Install with uv
uv sync --dev
```

## Usage

```bash
# Show help
uv run ex-libris --help

# Add a book
uv run ex-libris add "The Name of the Wind" --author "Patrick Rothfuss"

# List all books
uv run ex-libris list

# Search by title or author
uv run ex-libris search "Rothfuss"

# Mark a book as read
uv run ex-libris status "The Name of the Wind" read
```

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
```

## License
MIT
