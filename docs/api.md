# ex-libris API Documentation

**Version:** 0.1.0  
**Base URL:** `http://localhost:8000`  
**Description:** RESTful backend for the ex-libris personal book catalog.

The API is served by the `ex-libris-server` console script (backed by FastAPI + Uvicorn). Interactive docs are available at `http://localhost:8000/docs` (Swagger UI) and `http://localhost:8000/redoc` (ReDoc) when the server is running.

---

## Table of Contents

- [Running the Server](#running-the-server)
- [Data Models](#data-models)
  - [ReadingStatus](#readingstatus)
  - [Author](#author)
  - [Book](#book)
- [Schemas](#schemas)
  - [AuthorCreate](#authorcreate)
  - [AuthorRead](#authorread)
  - [BookCreate](#bookcreate)
  - [BookStatusUpdate](#bookstatusupdate)
  - [BookRead](#bookread)
  - [LookupResult](#lookupresult)
  - [WorkDetailsRead](#workdetailsread)
  - [ValidateUrlRequest](#validateurlrequest)
  - [ValidateUrlResponse](#validateurlresponse)
- [Endpoints](#endpoints)
  - [Books — `/books`](#books----books)
  - [Authors — `/authors`](#authors----authors)
  - [Lookup — `/lookup`](#lookup----lookup)
- [Error Responses](#error-responses)

---

## Running the Server

```bash
# Install dependencies
uv sync

# Start the API server (default: http://0.0.0.0:8000)
uv run ex-libris-server
```

The database is initialized automatically on startup.

---

## Data Models

### ReadingStatus

An enumeration of reading states. Used as the `status` field on `Book`.

| Value | Description |
|-------|-------------|
| `"to-read"` | Book has not been started |
| `"reading"` | Book is currently being read |
| `"read"` | Book has been finished |

---

### Author

Represents an author with structured name components.

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `id` | `integer` | auto | Primary key |
| `last_name` | `string` | ✓ | Author's last name (indexed) |
| `first_name` | `string` | — | Author's first name |
| `middle_name` | `string` | — | Author's middle name |

The combination of `(last_name, first_name, middle_name)` is unique — duplicate authors are deduplicated automatically.

---

### Book

Represents a book in the catalog.

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `id` | `integer` | auto | Primary key |
| `title` | `string` | ✓ | Book title (indexed) |
| `author_id` | `integer` | — | Foreign key → `Author.id` |
| `isbn` | `string` | — | ISBN (unique) |
| `open_library_url` | `string` | — | Open Library work URL |
| `published_year` | `integer` | — | Year of publication |
| `page_count` | `integer` | — | Number of pages |
| `status` | `ReadingStatus` | — | Reading status (default: `"to-read"`) |
| `rating` | `integer` | — | Personal rating, 1–5 |
| `notes` | `string` | — | Free-form personal notes |
| `tags` | `string` | — | Comma-separated tags |

---

## Schemas

### AuthorCreate

Request body for creating an author.

```json
{
  "last_name": "Herbert",
  "first_name": "Frank",
  "middle_name": null
}
```

| Field | Type | Required |
|-------|------|----------|
| `last_name` | `string` | ✓ |
| `first_name` | `string` | — |
| `middle_name` | `string` | — |

---

### AuthorRead

Author representation returned by all author endpoints.

```json
{
  "id": 1,
  "last_name": "Herbert",
  "first_name": "Frank",
  "middle_name": null,
  "display_name": "Frank Herbert"
}
```

| Field | Type | Description |
|-------|------|-------------|
| `id` | `integer` | Database ID |
| `last_name` | `string` | Last name |
| `first_name` | `string \| null` | First name |
| `middle_name` | `string \| null` | Middle name |
| `display_name` | `string` | Human-readable formatted name |

---

### BookCreate

Request body for adding a new book. `author_name` is a free-form string — the API parses it into structured components automatically (supports both `"Frank Herbert"` and `"Herbert, Frank"` formats).

```json
{
  "title": "Dune",
  "author_name": "Frank Herbert",
  "isbn": "9780441013593",
  "open_library_url": "https://openlibrary.org/works/OL18689728W",
  "published_year": 1965,
  "page_count": 412
}
```

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `title` | `string` | ✓ | Book title |
| `author_name` | `string` | ✓ | Author name (free-form) |
| `isbn` | `string` | — | ISBN |
| `open_library_url` | `string` | — | Open Library work URL |
| `published_year` | `integer` | — | Publication year |
| `page_count` | `integer` | — | Number of pages |

---

### BookStatusUpdate

Request body for updating a book's reading status.

```json
{
  "status": "reading"
}
```

| Field | Type | Required |
|-------|------|----------|
| `status` | `ReadingStatus` | ✓ |

---

### BookRead

Book representation returned by all book endpoints.

```json
{
  "id": 1,
  "title": "Dune",
  "author": {
    "id": 1,
    "last_name": "Herbert",
    "first_name": "Frank",
    "middle_name": null,
    "display_name": "Frank Herbert"
  },
  "isbn": "9780441013593",
  "status": "to-read",
  "rating": null,
  "notes": null,
  "tags": null,
  "open_library_url": "https://openlibrary.org/works/OL18689728W",
  "published_year": 1965,
  "page_count": 412
}
```

| Field | Type | Description |
|-------|------|-------------|
| `id` | `integer` | Database ID |
| `title` | `string` | Book title |
| `author` | `AuthorRead \| null` | Nested author object |
| `isbn` | `string \| null` | ISBN |
| `status` | `ReadingStatus` | Reading status |
| `rating` | `integer \| null` | Rating (1–5) |
| `notes` | `string \| null` | Personal notes |
| `tags` | `string \| null` | Comma-separated tags |
| `open_library_url` | `string \| null` | Open Library URL |
| `published_year` | `integer \| null` | Publication year |
| `page_count` | `integer \| null` | Page count |

---

### LookupResult

A single Open Library search candidate.

```json
{
  "title": "Dune",
  "author": "Frank Herbert",
  "isbn": "9780441013593",
  "url": "https://openlibrary.org/works/OL18689728W"
}
```

| Field | Type | Description |
|-------|------|-------------|
| `title` | `string` | Book title |
| `author` | `string` | Author name |
| `isbn` | `string \| null` | ISBN (if available) |
| `url` | `string` | Open Library work URL |

---

### WorkDetailsRead

Detailed metadata for a specific Open Library work.

```json
{
  "title": "Dune",
  "author": "Frank Herbert",
  "isbn": "9780441013593",
  "published_year": 1965,
  "page_count": 412,
  "url": "https://openlibrary.org/works/OL18689728W"
}
```

| Field | Type | Description |
|-------|------|-------------|
| `title` | `string` | Book title |
| `author` | `string` | Author name |
| `isbn` | `string \| null` | ISBN |
| `published_year` | `integer \| null` | Publication year |
| `page_count` | `integer \| null` | Page count |
| `url` | `string` | Open Library work URL |

---

### ValidateUrlRequest

Request body for URL validation.

```json
{
  "url": "https://openlibrary.org/works/OL18689728W"
}
```

| Field | Type | Required |
|-------|------|----------|
| `url` | `string` | ✓ |

---

### ValidateUrlResponse

Response from URL validation.

```json
{
  "url": "https://openlibrary.org/works/OL18689728W"
}
```

| Field | Type | Description |
|-------|------|-------------|
| `url` | `string` | The validated (normalized) URL |

---

## Endpoints

### Books — `/books`

#### `GET /books`

List all books. Optionally filter by title and/or author last name.

**Query Parameters**

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `title` | `string` | — | Exact title match |
| `author` | `string` | — | Author last name (exact match) |

**Response** `200 OK` — `BookRead[]`

```bash
# All books
curl http://localhost:8000/books

# Filter by title
curl "http://localhost:8000/books?title=Dune"

# Filter by author last name
curl "http://localhost:8000/books?author=Herbert"
```

---

#### `POST /books`

Add a new book to the catalog. Automatically resolves or creates the author.

**Request Body** — `BookCreate`

**Response** `201 Created` — `BookRead`

```bash
curl -X POST http://localhost:8000/books \
  -H "Content-Type: application/json" \
  -d '{"title": "Dune", "author_name": "Frank Herbert", "published_year": 1965}'
```

---

#### `GET /books/search`

Fuzzy search across book titles and author names. Uses token-set ratio scoring so word order doesn't matter and minor typos are tolerated. Results are ranked by relevance (highest score first).

**Query Parameters**

| Parameter | Type | Required | Default | Description |
|-----------|------|----------|---------|-------------|
| `q` | `string` | ✓ | — | Search term |
| `min_score` | `integer` | — | `60` | Minimum fuzzy-match score (0–100). Lower values return more (less precise) results. |

**Response** `200 OK` — `BookRead[]` (sorted by relevance score, descending)

```bash
curl "http://localhost:8000/books/search?q=dune+hebert&min_score=50"
```

---

#### `GET /books/{book_id}`

Get a single book by its database ID.

**Path Parameters**

| Parameter | Type | Description |
|-----------|------|-------------|
| `book_id` | `integer` | Book ID |

**Response** `200 OK` — `BookRead`  
**Response** `404 Not Found` — book does not exist

```bash
curl http://localhost:8000/books/1
```

---

#### `PATCH /books/{book_id}/status`

Update the reading status of a book.

**Path Parameters**

| Parameter | Type | Description |
|-----------|------|-------------|
| `book_id` | `integer` | Book ID |

**Request Body** — `BookStatusUpdate`

**Response** `200 OK` — `BookRead`  
**Response** `404 Not Found` — book does not exist

```bash
curl -X PATCH http://localhost:8000/books/1/status \
  -H "Content-Type: application/json" \
  -d '{"status": "reading"}'
```

---

#### `DELETE /books/{book_id}`

Remove a book from the catalog.

**Path Parameters**

| Parameter | Type | Description |
|-----------|------|-------------|
| `book_id` | `integer` | Book ID |

**Response** `204 No Content`  
**Response** `404 Not Found` — book does not exist

```bash
curl -X DELETE http://localhost:8000/books/1
```

---

### Authors — `/authors`

#### `GET /authors`

Return all authors in the catalog.

**Response** `200 OK` — `AuthorRead[]`

```bash
curl http://localhost:8000/authors
```

---

#### `POST /authors`

Get or create an author by structured name components. If an author with the same `(last_name, first_name, middle_name)` combination already exists, the existing record is returned.

**Request Body** — `AuthorCreate`

**Response** `201 Created` — `AuthorRead`

```bash
curl -X POST http://localhost:8000/authors \
  -H "Content-Type: application/json" \
  -d '{"last_name": "Herbert", "first_name": "Frank"}'
```

---

#### `GET /authors/{author_id}`

Get a single author by ID.

**Path Parameters**

| Parameter | Type | Description |
|-----------|------|-------------|
| `author_id` | `integer` | Author ID |

**Response** `200 OK` — `AuthorRead`  
**Response** `404 Not Found` — author does not exist

```bash
curl http://localhost:8000/authors/1
```

---

#### `GET /authors/{author_id}/books`

Return all books by a given author.

**Path Parameters**

| Parameter | Type | Description |
|-----------|------|-------------|
| `author_id` | `integer` | Author ID |

**Response** `200 OK` — `BookRead[]`  
**Response** `404 Not Found` — author does not exist

```bash
curl http://localhost:8000/authors/1/books
```

---

### Lookup — `/lookup`

These endpoints proxy Open Library to search for and validate book metadata before adding entries to the catalog.

#### `GET /lookup`

Search Open Library for books matching a title and author. Returns a ranked list of candidates.

**Query Parameters**

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `title` | `string` | ✓ | Book title to search for |
| `author` | `string` | ✓ | Author name to search for |

**Response** `200 OK` — `LookupResult[]`  
**Response** `502 Bad Gateway` — Open Library is unreachable

```bash
curl "http://localhost:8000/lookup?title=Dune&author=Frank+Herbert"
```

---

#### `GET /lookup/work`

Fetch detailed metadata for a specific Open Library work URL.

**Query Parameters**

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `url` | `string` | ✓ | Open Library work URL |

**Response** `200 OK` — `WorkDetailsRead`  
**Response** `400 Bad Request` — URL is not a valid Open Library works URL  
**Response** `502 Bad Gateway` — Open Library is unreachable

```bash
curl "http://localhost:8000/lookup/work?url=https://openlibrary.org/works/OL18689728W"
```

---

#### `POST /lookup/validate-url`

Validate that a URL is a properly-formatted Open Library work URL.

**Request Body** — `ValidateUrlRequest`

**Response** `200 OK` — `ValidateUrlResponse` (contains the validated/normalized URL)  
**Response** `400 Bad Request` — URL fails format validation or is unreachable

```bash
curl -X POST http://localhost:8000/lookup/validate-url \
  -H "Content-Type: application/json" \
  -d '{"url": "https://openlibrary.org/works/OL18689728W"}'
```

---

## Error Responses

All error responses follow FastAPI's standard format:

```json
{
  "detail": "Human-readable error message"
}
```

| Status Code | Meaning |
|-------------|---------|
| `400 Bad Request` | Invalid input (e.g. malformed Open Library URL) |
| `404 Not Found` | Requested resource does not exist |
| `502 Bad Gateway` | Upstream Open Library request failed |
