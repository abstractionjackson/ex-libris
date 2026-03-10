/**
 * <book-detail> — full detail view for a single book.
 *
 * Attributes:
 *   book-id  {string}  Numeric book ID passed from the server.
 *
 * No shadow DOM — Alpine.js and Pico CSS apply normally.
 */

// Alpine component logic (must be defined before Alpine initialises).
window.bookDetail = function bookDetail(bookId) {
  const STATUS_LABELS = { 'to-read': 'Want to Read', reading: 'Reading', read: 'Read' };

  return {
    book:           null,
    loading:        true,
    error:          null,
    statusError:    null,
    saveError:      null,
    saving:         false,
    editing:        false,
    draft:          {},
    categories:     [],
    allTags:        [],
    draftTagIds:    [],
    history:        [],
    historyLoaded:  false,
    historyLoading: false,

    async init() {
      try {
        const [bookResp, catResp, tagResp] = await Promise.all([
          authFetch(`${API_URL}/books/${bookId}`),
          authFetch(`${API_URL}/categories`),
          authFetch(`${API_URL}/tags`),
        ]);
        if (bookResp.status === 404) { this.error = 'Book not found.'; return; }
        if (!bookResp.ok) throw new Error();
        this.book = await bookResp.json();
        if (catResp.ok) this.categories = await catResp.json();
        if (tagResp.ok) this.allTags = await tagResp.json();
      } catch {
        this.error = 'Could not load book — is the API server running?';
      } finally {
        this.loading = false;
      }
    },

    categoryName(id) {
      return this.categories.find(c => c.id === id)?.name ?? '—';
    },

    startEdit() {
      this.draft = {
        title:            this.book.title,
        author_name:      this.book.author ? this.book.author.display_name : '',
        isbn:             this.book.isbn             ?? '',
        published_year:   this.book.published_year   ?? null,
        page_count:       this.book.page_count       ?? null,
        rating:           this.book.rating           ?? null,
        notes:            this.book.notes            ?? '',
        open_library_url: this.book.open_library_url ?? '',
        cover_image_url:  this.book.cover_image_url  ?? '',
        format:           this.book.format           ?? 'Book',
        category_id:      this.book.category_id      ?? '',
      };
      this.draftTagIds = this.book.tags ? this.book.tags.map(t => t.id) : [];
      this.saveError = null;
      this.editing   = true;
    },

    cancelEdit() {
      this.editing   = false;
      this.saveError = null;
    },

    async save() {
      this.saving    = true;
      this.saveError = null;
      const body = {};
      for (const [k, v] of Object.entries(this.draft)) {
        if (k === 'category_id') {
          body[k] = v === '' || v === null ? null : parseInt(v);
        } else {
          body[k] = (v === '') ? null : v;
        }
      }
      body.tag_ids = this.draftTagIds;
      try {
        const resp = await authFetch(`${API_URL}/books/${bookId}`, {
          method:  'PATCH',
          headers: { 'Content-Type': 'application/json' },
          body:    JSON.stringify(body),
        });
        if (!resp.ok) throw new Error(await resp.text());
        this.book    = await resp.json();
        this.editing = false;
      } catch {
        this.saveError = 'Failed to save changes.';
      } finally {
        this.saving = false;
      }
    },

    async updateStatus() {
      this.statusError = null;
      try {
        const resp = await authFetch(`${API_URL}/books/${this.book.id}/status`, {
          method:  'PATCH',
          headers: { 'Content-Type': 'application/json' },
          body:    JSON.stringify({ status: this.book.status }),
        });
        if (!resp.ok) throw new Error();
      } catch {
        this.statusError = 'Failed to update status.';
      }
    },

    async loadHistory() {
      this.historyLoading = true;
      try {
        const resp = await authFetch(`${API_URL}/books/${bookId}/status-history`);
        if (resp.ok) {
          const raw = await resp.json();
          this.history = raw.map(e => ({ ...e, _editing: false, _saving: false, _draft: {}, _saveError: null }));
        }
      } finally {
        this.historyLoading = false;
        this.historyLoaded  = true;
      }
    },

    _toLocalInput(iso) {
      try {
        const d = new Date(iso.endsWith('Z') ? iso : iso + 'Z');
        const pad = n => String(n).padStart(2, '0');
        return `${d.getFullYear()}-${pad(d.getMonth()+1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
      } catch { return ''; }
    },

    startEditEntry(entry) {
      entry._draft = {
        before:     entry.before,
        after:      entry.after,
        changed_at: this._toLocalInput(entry.changed_at),
      };
      entry._saveError = null;
      entry._editing   = true;
    },

    cancelEditEntry(entry) {
      entry._editing   = false;
      entry._saveError = null;
    },

    async saveEntry(entry) {
      entry._saving    = true;
      entry._saveError = null;
      const changed_at = entry._draft.changed_at
        ? new Date(entry._draft.changed_at).toISOString()
        : undefined;
      const body = { before: entry._draft.before, after: entry._draft.after };
      if (changed_at) body.changed_at = changed_at;
      try {
        const resp = await authFetch(
          `${API_URL}/books/${bookId}/status-history/${entry.id}`,
          { method: 'PATCH', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }
        );
        if (!resp.ok) throw new Error();
        const updated = await resp.json();
        Object.assign(entry, updated, { _editing: false, _saving: false, _draft: {}, _saveError: null });
      } catch {
        entry._saveError = 'Failed to save.';
        entry._saving    = false;
      }
    },

    async deleteEntry(entry) {
      if (!confirm('Delete this status update?')) return;
      const resp = await authFetch(
        `${API_URL}/books/${bookId}/status-history/${entry.id}`,
        { method: 'DELETE' }
      );
      if (resp.ok || resp.status === 204) {
        this.history = this.history.filter(e => e.id !== entry.id);
      } else {
        this.error = 'Failed to delete status update.';
      }
    },

    async remove() {
      if (!confirm(`Remove "${this.book.title}" from your library?`)) return;
      const resp = await authFetch(`${API_URL}/books/${this.book.id}`, { method: 'DELETE' });
      if (resp.ok || resp.status === 204) {
        window.location.href = '/';
      } else {
        this.error = 'Failed to remove book.';
      }
    },

    statusLabel(s) { return STATUS_LABELS[s] || s; },

    formatDate(iso) {
      try {
        return new Date(iso).toLocaleDateString(undefined, {
          year: 'numeric', month: 'short', day: 'numeric',
        });
      } catch { return iso; }
    },
  };
};

// Custom element — injects Alpine-powered markup on upgrade.
class BookDetail extends HTMLElement {
  connectedCallback() {
    const bookId = this.getAttribute('book-id');
    this.innerHTML = `
<div x-data="bookDetail(${bookId})" x-init="init()">

  <p x-show="loading" aria-busy="true" style="margin-top:2rem; color:var(--pico-muted-color);">
    Loading…
  </p>

  <p x-show="error" x-text="error" role="alert"
     style="color:var(--pico-del-color); margin-top:1rem;"></p>

  <template x-if="book">
    <div>
      <div style="margin-top:1rem; margin-bottom:1.5rem; display:flex; gap:1.25rem; align-items:flex-start;">
        <img x-show="!editing && book.cover_image_url" :src="book.cover_image_url || ''" :alt="book.title + ' cover'"
             style="display:block; width:80px; height:120px; object-fit:cover; border-radius:.375rem; flex-shrink:0;" />
        <div style="flex:1; min-width:0;">
          <h1 x-show="!editing" x-text="book.title" style="margin-bottom:.25rem;"></h1>
          <input x-show="editing" type="text" x-model="draft.title"
                 style="font-size:1.75rem; font-weight:700; margin-bottom:.25rem;"
                 aria-label="Title" />
          <p x-show="!editing" x-text="book.author ? 'by ' + book.author.display_name : 'Unknown author'" style="margin:0;"></p>
          <input x-show="editing" type="text" x-model="draft.author_name"
                 placeholder="Author name" aria-label="Author" />
        </div>
      </div>

      <div style="display:flex; gap:.5rem; margin-bottom:1.5rem; flex-wrap:wrap;">
        <button x-show="!editing" class="outline action-btn" @click="startEdit()"><i class="mdi mdi-pencil"></i> Edit</button>
        <button x-show="editing" :aria-busy="saving" :disabled="saving" @click="save()">Save</button>
        <button x-show="editing" class="outline secondary" :disabled="saving" @click="cancelEdit()">Cancel</button>
        <p x-show="saveError" x-text="saveError"
           style="color:var(--pico-del-color); font-size:.875rem; margin:0; align-self:center;"></p>
      </div>

      <div class="grid">

        <article>
          <header><strong>Details</strong></header>

          <dl x-show="!editing">
            <dt>Format</dt>
            <dd x-text="book.format || 'Book'"></dd>
            <dt>Category</dt>
            <dd x-text="book.category_id ? categoryName(book.category_id) : 'Uncategorized'"></dd>
            <dt>ISBN</dt>
            <dd x-text="book.isbn || '—'"></dd>
            <dt>Published</dt>
            <dd x-text="book.published_year || '—'"></dd>
            <dt>Pages</dt>
            <dd x-text="book.page_count || '—'"></dd>
            <dt>Rating</dt>
            <dd x-html="book.rating ? Array.from({length: book.rating}).map(() => '<i class=\'mdi mdi-star\' style=\'color:#d97706\'></i>').join('') + ' (' + book.rating + '/5)' : '—'"></dd>
            <dt>Tags</dt>
            <dd>
              <template x-if="!book.tags || book.tags.length === 0">
                <span>—</span>
              </template>
              <template x-if="book.tags && book.tags.length > 0">
                <span style="display:inline-flex; flex-wrap:wrap; gap:.3rem;">
                  <template x-for="tag in book.tags" :key="tag.id">
                    <span style="display:inline-flex; align-items:center; gap:.2rem; padding:.15em .5em;
                                  border:1px solid var(--pico-muted-border-color); border-radius:2rem;
                                  font-size:.82rem; background:var(--pico-card-background-color);">
                      <i class="mdi mdi-tag-outline" style="font-size:.85em; color:var(--pico-muted-color);"></i>
                      <span x-text="tag.name"></span>
                    </span>
                  </template>
                </span>
              </template>
            </dd>
            <dt>Notes</dt>
            <dd x-text="book.notes || '—'"></dd>
            <template x-if="book.open_library_url">
              <div>
                <dt>Open Library</dt>
                <dd><a :href="book.open_library_url" target="_blank" rel="noopener">View record <i class="mdi mdi-open-in-new"></i></a></dd>
              </div>
            </template>
          </dl>

          <div x-show="editing">
            <label>
              ISBN
              <input type="text" x-model="draft.isbn" placeholder="978-…" />
            </label>
            <div class="grid">
              <label>
                Format
                <select x-model="draft.format">
                  <option value="Book">Book</option>
                  <option value="Audiobook">Audiobook</option>
                </select>
              </label>
              <label>
                Category
                <select x-model="draft.category_id">
                  <option value="">Uncategorized</option>
                  <template x-for="cat in categories" :key="cat.id">
                    <option :value="cat.id" x-text="cat.name"></option>
                  </template>
                </select>
              </label>
            </div>
            <div class="grid">
              <label>
                Published year
                <input type="number" x-model.number="draft.published_year" min="1" max="2100" placeholder="e.g. 1965" />
              </label>
              <label>
                Page count
                <input type="number" x-model.number="draft.page_count" min="1" placeholder="e.g. 412" />
              </label>
            </div>
            <label>
              Rating (1–5)
              <select x-model.number="draft.rating">
                <option :value="null">—</option>
                <option value="1">1 star</option>
                <option value="2">2 stars</option>
                <option value="3">3 stars</option>
                <option value="4">4 stars</option>
                <option value="5">5 stars</option>
              </select>
            </label>
            <label>
              Notes
              <textarea x-model="draft.notes" rows="3" placeholder="Any notes…"></textarea>
            </label>
            <label>
              Tags
            </label>
            <div style="display:flex; flex-wrap:wrap; gap:.4rem; margin-bottom:var(--pico-spacing);">
              <template x-if="allTags.length === 0">
                <span style="font-size:.82rem; color:var(--pico-muted-color);">
                  No tags yet — <a href="/admin/tags" target="_blank">create some</a>.
                </span>
              </template>
              <template x-for="tag in allTags" :key="tag.id">
                <label style="display:inline-flex; align-items:center; gap:.25rem; margin:0;
                              padding:.2em .55em; border:1px solid var(--pico-muted-border-color);
                              border-radius:2rem; font-size:.82rem; cursor:pointer; white-space:nowrap;
                              user-select:none;"
                       :style="draftTagIds.includes(tag.id) ? 'background:var(--pico-primary);color:#fff;border-color:var(--pico-primary)' : ''">
                  <input type="checkbox" :value="tag.id"
                         :checked="draftTagIds.includes(tag.id)"
                         @change="$event.target.checked
                           ? draftTagIds.push(tag.id)
                           : (draftTagIds = draftTagIds.filter(id => id !== tag.id))"
                         style="display:none;" />
                  <i class="mdi" :class="draftTagIds.includes(tag.id) ? 'mdi-tag' : 'mdi-tag-outline'"
                     style="font-size:.9em;"></i>
                  <span x-text="tag.name"></span>
                </label>
              </template>
            </div>
            <label>
              Open Library URL
              <input type="url" x-model="draft.open_library_url" placeholder="https://openlibrary.org/works/…" />
            </label>
            <label>
              Cover image URL
              <input type="url" x-model="draft.cover_image_url" placeholder="https://…" />
            </label>
            <img x-show="draft.cover_image_url" :src="draft.cover_image_url || ''" alt="Cover preview"
                 style="display:block; height:120px; margin-top:.5rem; border-radius:.375rem; object-fit:cover;" />
          </div>
        </article>

        <div>
          <article>
            <header><strong>Reading Status</strong></header>
            <p>
              Current:
              <span class="badge" :data-status="book.status" x-text="statusLabel(book.status)"></span>
            </p>
            <select x-model="book.status" @change="updateStatus()" aria-label="Reading status">
              <option value="to-read">Want to Read</option>
              <option value="reading">Reading</option>
              <option value="read">Read</option>
            </select>
            <p x-show="statusError" x-text="statusError"
               style="color:var(--pico-del-color); font-size:.875rem;"></p>
          </article>

          <article>
            <details @toggle="if ($event.target.open && !historyLoaded) loadHistory()">
              <summary><strong>Status History</strong></summary>
              <div style="margin-top:.75rem;">
                <p x-show="historyLoading" aria-busy="true"
                   style="font-size:.875rem; color:var(--pico-muted-color);">Loading…</p>

                <template x-if="historyLoaded && history.length > 0">
                  <ol style="padding-left:0; margin:0; list-style:none;">
                    <template x-for="entry in history" :key="entry.id">
                      <li style="margin-bottom:.75rem; padding:.5rem; border:1px solid var(--pico-muted-border-color); border-radius:.375rem;">
                        <div x-show="entry._editing !== true"
                             style="display:flex; align-items:center; gap:.5rem; flex-wrap:wrap; font-size:.9em;">
                          <span class="badge" :data-status="entry.before" x-text="statusLabel(entry.before)"></span>
                          <span style="color:var(--pico-muted-color);"><i class="mdi mdi-arrow-right"></i></span>
                          <span class="badge" :data-status="entry.after" x-text="statusLabel(entry.after)"></span>
                          <span style="color:var(--pico-muted-color); font-size:.85em; flex:1;"
                                x-text="formatDate(entry.changed_at)"></span>
                          <button class="outline action-btn" title="Edit" @click="startEditEntry(entry)"><i class="mdi mdi-pencil"></i></button>
                          <button class="outline contrast action-btn" title="Delete" @click="deleteEntry(entry)"><i class="mdi mdi-delete"></i></button>
                        </div>
                        <div x-show="entry._editing === true" style="font-size:.9em;">
                          <div class="grid" style="margin-bottom:.5rem;">
                            <label style="margin:0;">
                              Before
                              <select x-model="entry._draft.before" style="margin-bottom:0;">
                                <option value="to-read">Want to Read</option>
                                <option value="reading">Reading</option>
                                <option value="read">Read</option>
                              </select>
                            </label>
                            <label style="margin:0;">
                              After
                              <select x-model="entry._draft.after" style="margin-bottom:0;">
                                <option value="to-read">Want to Read</option>
                                <option value="reading">Reading</option>
                                <option value="read">Read</option>
                              </select>
                            </label>
                          </div>
                          <label style="margin-bottom:.5rem;">
                            Date &amp; time
                            <input type="datetime-local" x-model="entry._draft.changed_at"
                                   style="margin-bottom:0;" />
                          </label>
                          <p x-show="entry._saveError" x-text="entry._saveError"
                             style="color:var(--pico-del-color); font-size:.82em; margin:.25rem 0 0;"></p>
                          <div style="display:flex; gap:.5rem; margin-top:.5rem;">
                            <button :aria-busy="entry._saving" :disabled="entry._saving"
                                    @click="saveEntry(entry)" style="margin:0; padding:.3em .8em;">Save</button>
                            <button class="outline secondary" :disabled="entry._saving"
                                    @click="cancelEditEntry(entry)" style="margin:0; padding:.3em .8em;">Cancel</button>
                          </div>
                        </div>
                      </li>
                    </template>
                  </ol>
                </template>

                <p x-show="historyLoaded && history.length === 0"
                   style="color:var(--pico-muted-color); font-size:.875rem; margin:0;">
                  No status changes recorded yet.
                </p>
              </div>
            </details>
          </article>

          <article>
            <header><strong>Danger Zone</strong></header>
            <button class="contrast outline" @click="remove()" style="width:100%;">
              <i class="mdi mdi-delete"></i> Remove Book
            </button>
          </article>
        </div>

      </div>
    </div>
  </template>

</div>
`;
  }
}

customElements.define('book-detail', BookDetail);
