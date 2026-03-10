"""Web frontend for the ex-libris REST API — page server only.

This process serves HTML shells. All data operations are performed
client-side by Alpine.js, which calls the REST API directly.

Run with:
    uv run uvicorn main:app --reload --port 3000

Or directly:
    uv run python main.py

Environment variables:
    EX_LIBRIS_API_URL   URL the *browser* uses to reach the REST API.
                        Defaults to http://localhost:8000.
"""

import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

app = FastAPI(title="ex-libris web")

_HERE = Path(__file__).parent
app.mount("/components", StaticFiles(directory=str(_HERE / "components")), name="components")
app.mount("/static", StaticFiles(directory=str(_HERE / "static")), name="static")
templates = Jinja2Templates(directory=str(_HERE / "templates"))

# Injected into every template so client-side JS knows where the API lives.
templates.env.globals["api_url"] = os.environ.get(
    "EX_LIBRIS_API_URL", "http://localhost:8000"
).rstrip("/")


@app.get("/login", response_class=HTMLResponse)
async def login_page(request: Request) -> HTMLResponse:
    """Login / first-run setup page."""
    return templates.TemplateResponse("login.html", {"request": request})


@app.get("/", response_class=HTMLResponse)
async def index(request: Request) -> HTMLResponse:
    """Full library — book list rendered client-side."""
    return templates.TemplateResponse("index.html", {"request": request})


@app.get("/add", response_class=HTMLResponse)
async def add_page(request: Request) -> HTMLResponse:
    """Add book form — submission goes directly to the REST API."""
    return templates.TemplateResponse("add.html", {"request": request})


@app.get("/admin", response_class=HTMLResponse)
async def admin_page(request: Request) -> HTMLResponse:
    """Admin landing page."""
    return templates.TemplateResponse("admin.html", {"request": request})


@app.get("/admin/categories", response_class=HTMLResponse)
async def admin_categories_page(request: Request) -> HTMLResponse:
    """Admin — category management."""
    return templates.TemplateResponse("admin_categories.html", {"request": request})


@app.get("/admin/tags", response_class=HTMLResponse)
async def admin_tags_page(request: Request) -> HTMLResponse:
    """Admin — tag management."""
    return templates.TemplateResponse("admin_tags.html", {"request": request})


@app.get("/admin/data", response_class=HTMLResponse)
async def admin_data_page(request: Request) -> HTMLResponse:
    """Admin — library export and import."""
    return templates.TemplateResponse("admin_data.html", {"request": request})


@app.get("/books/{book_id}", response_class=HTMLResponse)
async def book_detail(request: Request, book_id: int) -> HTMLResponse:
    """Book detail — data fetched client-side using the book_id."""
    return templates.TemplateResponse(
        "detail.html", {"request": request, "book_id": book_id}
    )


def main() -> None:
    """Start the development page server."""
    import uvicorn

    uvicorn.run("main:app", host="0.0.0.0", port=3000, reload=True)


if __name__ == "__main__":
    main()
