"""Typer CLI entry point for ex-libris."""

import webbrowser
from typing import Optional

import typer
from rich.console import Console
from rich.table import Table

from ex_libris import __version__
from ex_libris.crud import add_book, get_book, list_books, remove_book, search_books, set_status
from ex_libris.database import get_session, init_db
from ex_libris.exceptions import BookLookupError
from ex_libris.lookup import fetch_work_details, lookup_book, validate_open_library_url
from ex_libris.models import ReadingStatus

app = typer.Typer(help="ex-libris — personal book catalog manager")
console = Console()


@app.callback()
def startup() -> None:
    """Ensure the database is initialized before any command runs."""
    init_db()


@app.command()
def version() -> None:
    """Print the current version."""
    console.print(f"ex-libris v{__version__}")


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
    console.print(f"[dim]Searching Open Library for '{title}' by {author}…[/dim]")

    try:
        results = lookup_book(title, author)
    except BookLookupError as exc:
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
        # User supplied a custom URL — validate format and reachability.
        try:
            resolved_url = validate_open_library_url(response)
        except BookLookupError as exc:
            console.print(f"[red]Invalid URL:[/red] {exc}")
            raise typer.Exit(1) from exc

        console.print(f"\n  Custom record: [link={resolved_url}]{resolved_url}[/link]")
        if not typer.confirm("Use this URL?", default=False):
            console.print("[yellow]Aborted.[/yellow]")
            raise typer.Exit(0)

    resolved_isbn = isbn or match.isbn
    console.print("[dim]Fetching canonical data from Open Library…[/dim]")
    try:
        work = fetch_work_details(resolved_url)
    except BookLookupError as exc:
        console.print(f"[red]Could not fetch work details:[/red] {exc}")
        raise typer.Exit(1) from exc

    with get_session() as session:
        book = add_book(
            session,
            title=work.title or title,
            author=work.author or author,
            isbn=isbn or work.isbn or match.isbn,
            open_library_url=resolved_url,
            published_year=work.published_year,
            page_count=work.page_count,
        )
    console.print(f"\n[green]Added:[/green] {book.title} by {book.author}")


@app.command()
def view(
    title: str = typer.Argument(..., help="Book title"),
    author: str = typer.Option(..., "--author", "-a", help="Author name"),
    open_library: bool = typer.Option(
        False, "--open-library", help="Open the stored Open Library record in your browser"
    ),
) -> None:
    """View details for a book, or open its Open Library record."""
    with get_session() as session:
        book = get_book(session, title=title, author=author)

    if not book:
        console.print(f"[red]Not found:[/red] '{title}' by {author}")
        raise typer.Exit(1)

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
    table.add_row("Title", book.title)
    table.add_row("Author", book.author)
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
    with get_session() as session:
        books = list_books(session)
    _render_table(books)


@app.command()
def search(query: str = typer.Argument(..., help="Search term (title or author)")) -> None:
    """Search books by title or author."""
    with get_session() as session:
        books = search_books(session, query)
    _render_table(books)


@app.command()
def status(
    title: str = typer.Argument(..., help="Book title"),
    new_status: ReadingStatus = typer.Argument(..., help="New reading status"),
) -> None:
    """Update the reading status of a book."""
    with get_session() as session:
        book = set_status(session, title=title, status=new_status)
    if book:
        console.print(f"[green]Updated:[/green] '{book.title}' → {book.status}")
    else:
        console.print(f"[red]Not found:[/red] '{title}'")
        raise typer.Exit(1)


@app.command()
def remove(title: str = typer.Argument(..., help="Book title to remove")) -> None:
    """Remove a book from your catalog."""
    with get_session() as session:
        deleted = remove_book(session, title=title)
    if deleted:
        console.print(f"[green]Removed:[/green] '{title}'")
    else:
        console.print(f"[red]Not found:[/red] '{title}'")
        raise typer.Exit(1)


def _render_table(books: object) -> None:
    """Render a list of books as a Rich table."""
    table = Table(title="Your Library")
    table.add_column("Title", style="cyan")
    table.add_column("Author")
    table.add_column("Status", style="magenta")
    table.add_column("Rating")
    for book in books:  # type: ignore[union-attr]
        table.add_row(book.title, book.author, book.status, str(book.rating or "—"))
    console.print(table)
