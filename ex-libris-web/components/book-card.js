/**
 * <book-card> — preview card for a single book entry.
 *
 * Attributes:
 *   book-id    {string}  Book ID used to build the detail link.
 *   title      {string}  Book title.
 *   author     {string}  Author display name.
 *   cover      {string}  Cover image URL (optional).
 *   notes      {string}  Reader notes (optional).
 *   started-at {string}  ISO-8601 date the book entered "reading" status (optional).
 *
 * Events dispatched:
 *   mark-read  Fired (bubbles, composed) when the user clicks "Mark as Read".
 */
class BookCard extends HTMLElement {
  static observedAttributes = ['book-id', 'title', 'author', 'cover', 'notes', 'started-at'];

  connectedCallback() {
    this._shadow = this.attachShadow({ mode: 'open' });
    this._render();
  }

  attributeChangedCallback() {
    if (this._shadow) this._render();
  }

  // ── Helpers ────────────────────────────────────────────────────────────────

  _esc(str) {
    return String(str ?? '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  _sinceLabel(isoDate) {
    if (!isoDate) return 'started recently';
    const ts  = isoDate.endsWith('Z') ? isoDate : isoDate + 'Z';
    const ms  = Date.now() - new Date(ts).getTime();
    const days = Math.floor(ms / 86_400_000);
    if (days === 0) return 'started today';
    if (days === 1) return 'started 1 day ago';
    if (days < 7)  return `started ${days} days ago`;
    const weeks = Math.floor(days / 7);
    if (weeks === 1) return 'started 1 week ago';
    if (weeks < 5)  return `started ${weeks} weeks ago`;
    const months = Math.floor(days / 30);
    if (months === 1) return 'started 1 month ago';
    return `started ${months} months ago`;
  }

  // ── Render ─────────────────────────────────────────────────────────────────

  _render() {
    const id        = this.getAttribute('book-id')    ?? '';
    const title     = this.getAttribute('title')      ?? '';
    const author    = this.getAttribute('author')     ?? '—';
    const cover     = this.getAttribute('cover')      ?? '';
    const notes     = this.getAttribute('notes')      ?? '';
    const startedAt = this.getAttribute('started-at') ?? '';

    this._shadow.innerHTML = `
      <style>
        /* CSS custom properties (Pico) inherit through the shadow boundary. */
        :host {
          display: block;
          margin-bottom: 1.5rem;
        }

        article {
          padding: 1rem 1.25rem;
          border: 1px solid var(--pico-muted-border-color, #e0e0e0);
          border-radius: var(--pico-border-radius, .375rem);
          background: var(--pico-card-background-color, #fff);
        }

        header {
          display: flex;
          justify-content: space-between;
          align-items: flex-start;
          gap: 1rem;
          flex-wrap: wrap;
          margin-bottom: 0;
        }

        .book-meta {
          display: flex;
          gap: 1rem;
          align-items: flex-start;
        }

        .cover {
          width: 56px;
          height: 80px;
          object-fit: cover;
          border-radius: .25rem;
          flex-shrink: 0;
        }

        .title {
          display: block;
          font-size: 1.15rem;
          font-weight: 600;
          color: var(--pico-primary, #1b6ef3);
          text-decoration: none;
        }
        .title:hover { text-decoration: underline; }

        .author {
          color: var(--pico-muted-color, #6b7280);
          font-size: .9rem;
          margin-top: .15rem;
        }

        .actions {
          display: flex;
          gap: .5rem;
          align-items: center;
          flex-shrink: 0;
        }

        .since {
          color: var(--pico-muted-color, #6b7280);
          font-size: .875rem;
        }

        footer {
          font-size: .85rem;
          color: var(--pico-muted-color, #6b7280);
          margin-top: .5rem;
        }
      </style>

      <article>
        <header>
          <div class="book-meta">
            ${cover ? `<img class="cover" src="${this._esc(cover)}" alt="${this._esc(title)} cover" />` : ''}
            <div>
              <a class="title" href="/books/${this._esc(id)}">${this._esc(title)}</a>
              <div class="author">${this._esc(author)}</div>
            </div>
          </div>
          <div class="actions">
            <small class="since">${this._esc(this._sinceLabel(startedAt))}</small>
          </div>
        </header>
        ${notes ? `<footer><em>${this._esc(notes)}</em></footer>` : ''}
      </article>
    `;

    this._shadow.getElementById('mark-read-btn')?.addEventListener('click', () => {
      this.dispatchEvent(new CustomEvent('mark-read', { bubbles: true, composed: true }));
    });
  }
}

customElements.define('book-card', BookCard);
