# Copilot Instructions — ex-libris

## Project Overview
**ex-libris** is a Python application for cataloging and managing personal book collections. It allows users to track books, authors, reading status, tags, and notes.

## Tech Stack
- **Language:** Python 3.12+
- **Package manager:** `uv` (preferred) or `pip`
- **Project config:** `pyproject.toml` (PEP 517/518)
- **Testing:** `pytest` with `pytest-cov`
- **Linting / formatting:** `ruff` (replaces flake8 + isort + black)
- **Type checking:** `mypy` (strict mode)
- **CLI:** `typer` for command-line interface
- **Database:** SQLite via `SQLModel` (combines SQLAlchemy + Pydantic)

## Project Structure
```
ex-libris/
├── src/
│   └── ex_libris/
│       ├── __init__.py
│       ├── cli.py          # Typer CLI entry point
│       ├── models.py       # SQLModel data models
│       ├── database.py     # DB session / engine setup
│       ├── crud.py         # CRUD operations
│       └── utils.py        # Shared helpers
├── tests/
│   ├── conftest.py
│   └── test_*.py
├── pyproject.toml
├── .gitignore
└── README.md
```

## Coding Conventions
- Use **type annotations** on all functions and class attributes — mypy strict must pass.
- Prefer **dataclasses / Pydantic models / SQLModel** over raw dicts for structured data.
- Keep functions **small and single-purpose**; avoid side effects in pure logic.
- Use **snake_case** for variables and functions, **PascalCase** for classes.
- Raise domain-specific exceptions (defined in `ex_libris/exceptions.py`) rather than bare `Exception`.
- All public functions and classes must have **docstrings**.

## Testing
- Every new feature must include tests in `tests/`.
- Use `pytest` fixtures defined in `conftest.py` for shared state (e.g., in-memory DB).
- Aim for **>90% coverage**; run `pytest --cov=src/ex_libris` to check.
- Use `pytest-mock` (via `mocker` fixture) for mocking external dependencies.

## Git & Workflow
- Branch naming: `feature/<short-description>`, `fix/<short-description>`, `chore/<short-description>`
- Commit messages follow [Conventional Commits](https://www.conventionalcommits.org/): `feat:`, `fix:`, `docs:`, `chore:`, `test:`, `refactor:`
- PRs must include a description of the change and how to test it.

## Dev Environment Setup
```bash
# Install uv (if not already installed)
curl -LsSf https://astral.sh/uv/install.sh | sh

# Create virtual environment and install dependencies
uv sync --dev

# Run the app
uv run ex-libris --help

# Run tests
uv run pytest

# Lint & format
uv run ruff check .
uv run ruff format .

# Type check
uv run mypy src/
```
