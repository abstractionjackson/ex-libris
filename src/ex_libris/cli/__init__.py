"""Typer CLI entry point for ex-libris.

All commands communicate with the ex-libris REST API.  Set the
``EX_LIBRIS_API_URL`` environment variable to point at a non-default server
(default: http://localhost:8000).  Use the ``serve`` command to start the API.
"""

import webbrowser
from typing import Optional

import typer
from rich.console import Console
from rich.table import Table

from ex_libris import __version__
from ex_libris.api.schemas import AuthorRead, BookRead
from ex_libris.cli.client import ExLibrisClient
from ex_libris.exceptions import ExLibrisError
from ex_libris.models import ReadingStatus

app = typer.Typer(help="ex-libris — personal book catalog manager")
console = Console()


def _client() -> ExLibrisClient:
    """Return a configured API client."""
    return ExLibrisClient()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _author_display(author: Optional[AuthorRead]) -> str:
    if not author:
        return "—"
    parts = [p for p in (author.first_name, author.middle_name, author.last_name) if p]
    return " ".join(parts)


def _render_table(books: list[BookRead]) -> None:
    """Render a list of books as a Rich table."""
    table = Table(title="Your Library")
    table.add_column("ID", style="dim")
    table.add_column("Title", style="cyan")
    table.add_column("Author")
    table.add_column("Status", style="magenta")
    table.add_column("Rating")
    for book in books:
        table.add_row(
            str(book.id),
            book.title,
            _author_display(book.author),
            book.status,
            str(book.rating or "—"),
        )
    console.print(table)


# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------


@app.command()
def version() -> None:
    """Print the current version."""
    console.print(f"ex-libris v{__version__}")


@app.command()
def serve(
    host: str = typer.Option("0.0.0.0", "--host", help="Bind host"),
    port: int = typer.Option(8000, "--port", help="Bind port"),
    reload: bool = typer.Option(False, "--reload", help="Auto-reload on code changes"),
) -> None:
    """Start the ex-libris REST API server."""
    import uvicorn

    console.print(f"[green]Starting ex-libris API on {host}:{port}[/green]")
    uvicorn.run("ex_libris.api.main:app", host=host, port=port, reload=reload)


@app.command()
def add(
    title: str = typer.Argument(..., help="Book title"),
    author: str = typer.Option(..., "--author", "-a", help="Author name"),
    isbn: Optional[str] = typer.Option(None, "--isbn", help="ISBN (optional)"),
) -> None:
    """Add a book to your catalog.

    Validates the title and author against the Open Library catalog before
    adding. Presents the best matching record for confirmation.
    """
    client = _client()
    console.print(f"[dim]Searching Open Library for '{title}' by {author}…[/dim]")

    try:
        results = client.lookup_books(title, author)
    except ExLibrisError as exc:
        console.print(f"[red]Lookup failed:[/red] {exc}")
        raise typer.Exit(1) from exc

    if not results:
        console.print(
            f"[red]No results found[/red] for '[bold]{title}[/bold]' by [bold]{author}[/bold]. "
            "Please verify the title and author, then try again."
        )
        raise typer.Exit(1)

    match = results[0]
    console.print(f"\n[bold]Best match:[/bold] {match.title}")
    console.print(f"  Author : {match.author}")
    if match.isbn:
        console.print(f"  ISBN   : {match.isbn}")
    console.print(f"  Record : [link={match.url}]{match.url}[/link]\n")

    console.print("  [bold]Y[/bold]    Use this record")
    console.print("  [bold]n[/bold]    Abort")
    console.print("  [bold]url[/bold]  Paste a custom Open Library work URL\n")
    response = typer.prompt("Choice", default="y").strip()

    if response.lower() == "n":
        console.print("[yellow]Aborted.[/yellow]")
        raise typer.Exit(0)

    if response.lower() in ("y", ""):
        resolved_url: str = match.url
    else:
        try:
            resolved_url = client.validate_url(response)
        except ExLibrisError as exc:
            console.print(f"[red]Invalid URL:[/red] {exc}")
            raise typer.Exit(1) from exc

        console.print(f"\n  Custom record: [link={resolved_url}]{resolved_url}[/link]")
        if not typer.confirm("Use this URL?", default=False):
            console.print("[yellow]Aborted.[/yellow]")
            raise typer.Exit(0)

    console.print("[dim]Fetching canonical data from Open Library…[/dim]")
    try:
        work = client.get_work_details(resolved_url)
    except ExLibrisError as exc:
        console.print(f"[red]Could not fetch work details:[/red] {exc}")
        raise typer.Exit(1) from exc

    try:
        book = client.create_book(
            title=work.title or title,
            author_name=work.author or author,
            isbn=isbn or work.isbn or match.isbn,
            open_library_url=resolved_url,
            cover_image_url=work.cover_image_url or match.cover_image_url,
            published_year=work.published_year,
            page_count=work.page_count,
        )
    except ExLibrisError as exc:
        console.print(f"[red]Could not add book:[/red] {exc}")
        raise typer.Exit(1) from exc

    console.print(f"\n[green]Added:[/green] {book.title} by {_author_display(book.author)}")


@app.command()
def view(
    title: str = typer.Argument(..., help="Book title"),
    author: str = typer.Option(..., "--author", "-a", help="Author name"),
    open_library: bool = typer.Option(
        False, "--open-library", help="Open the stored Open Library record in your browser"
    ),
) -> None:
    """View details for a book, or open its Open Library record."""
    client = _client()

    try:
        books = client.find_books(title=title, author=author)
    except ExLibrisError as exc:
        console.print(f"[red]Error:[/red] {exc}")
        raise typer.Exit(1) from exc

    if not books:
        console.print(f"[red]Not found:[/red] '{title}' by {author}")
        raise typer.Exit(1)

    book = books[0]

    if open_library:
        if not book.open_library_url:
            console.print(
                f"[yellow]No Open Library URL stored for '[/yellow]{book.title}[yellow]'.[/yellow]"
            )
            raise typer.Exit(1)
        webbrowser.open(book.open_library_url)
        console.print(f"[green]Opening:[/green] {book.open_library_url}")
        return

    table = Table(title=f"{book.title} — Details")
    table.add_column("Field", style="dim")
    table.add_column("Value", style="cyan")
    table.add_row("ID", str(book.id))
    table.add_row("Title", book.title)
    table.add_row("Author", _author_display(book.author))
    table.add_row("ISBN", book.isbn or "—")
    table.add_row("Published", str(book.published_year) if book.published_year else "—")
    table.add_row("Pages", str(book.page_count) if book.page_count else "—")
    table.add_row("Status", book.status)
    table.add_row("Rating", str(book.rating) if book.rating else "—")
    table.add_row("Notes", book.notes or "—")
    table.add_row("Tags", book.tags or "—")
    table.add_row("Open Library", book.open_library_url or "—")
    console.print(table)


@app.command(name="list")
def list_cmd() -> None:
    """List all books in your catalog."""
    client = _client()
    try:
        books = client.list_books()
    except ExLibrisError as exc:
        console.print(f"[red]Error:[/red] {exc}")
        raise typer.Exit(1) from exc
    _render_table(books)


@app.command()
def search(
    query: str = typer.Argument(..., help="Search term (title or author)"),
    min_score: int = typer.Option(
        60, "--min-score", "-s", min=0, max=100, help="Minimum fuzzy-match score (0–100)"
    ),
) -> None:
    """Search books by title or author (fuzzy — typos tolerated)."""
    client = _client()
    try:
        books = client.search_books(query, min_score=min_score)
    except ExLibrisError as exc:
        console.print(f"[red]Error:[/red] {exc}")
        raise typer.Exit(1) from exc
    _render_table(books)


@app.command()
def status(
    title: str = typer.Argument(..., help="Book title"),
    new_status: ReadingStatus = typer.Argument(..., help="New reading status"),
) -> None:
    """Update the reading status of a book."""
    client = _client()

    # Resolve the book ID from title
    try:
        books = client.find_books(title=title)
    except ExLibrisError as exc:
        console.print(f"[red]Error:[/red] {exc}")
        raise typer.Exit(1) from exc

    if not books:
        console.print(f"[red]Not found:[/red] '{title}'")
        raise typer.Exit(1)

    book = books[0]
    try:
        updated = client.update_status(book.id, new_status)  # type: ignore[arg-type]
    except ExLibrisError as exc:
        console.print(f"[red]Error:[/red] {exc}")
        raise typer.Exit(1) from exc

    console.print(f"[green]Updated:[/green] '{updated.title}' → {updated.status}")


@app.command()
def remove(title: str = typer.Argument(..., help="Book title to remove")) -> None:
    """Remove a book from your catalog."""
    client = _client()

    try:
        books = client.find_books(title=title)
    except ExLibrisError as exc:
        console.print(f"[red]Error:[/red] {exc}")
        raise typer.Exit(1) from exc

    if not books:
        console.print(f"[red]Not found:[/red] '{title}'")
        raise typer.Exit(1)

    book = books[0]
    try:
        client.delete_book(book.id)  # type: ignore[arg-type]
    except ExLibrisError as exc:
        console.print(f"[red]Error:[/red] {exc}")
        raise typer.Exit(1) from exc

    console.print(f"[green]Removed:[/green] '{title}'")
