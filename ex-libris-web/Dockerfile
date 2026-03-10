# syntax=docker/dockerfile:1
FROM python:3.12-slim

# Install uv
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /usr/local/bin/

WORKDIR /app

# Install dependencies from the root pyproject.toml (shared with API)
COPY pyproject.toml uv.lock ./
RUN uv sync --no-dev --frozen

# Copy the web frontend
COPY ex-libris-web/ ./ex-libris-web/

WORKDIR /app/ex-libris-web

EXPOSE 3000

CMD ["uv", "run", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "3000"]
