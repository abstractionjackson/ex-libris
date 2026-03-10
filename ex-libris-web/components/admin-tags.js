/**
 * <admin-tags> — manage book tags (create, view, delete).
 *
 * No shadow DOM — inherits Pico CSS and Alpine.js from the page.
 * Reads window.API_URL for the API base.
 */

window.adminTags = function adminTags() {
  return {
    tags: [],
    loading: true,
    error: null,

    newName: '',
    creating: false,
    createError: null,

    async init() {
      await this.load();
    },

    async load() {
      this.loading = true;
      this.error   = null;
      try {
        const resp = await authFetch(`${API_URL}/tags`);
        if (!resp.ok) throw new Error();
        this.tags = await resp.json();
      } catch {
        this.error = 'Could not load tags.';
      } finally {
        this.loading = false;
      }
    },

    async create() {
      if (!this.newName.trim()) return;
      this.creating    = true;
      this.createError = null;
      try {
        const resp = await authFetch(`${API_URL}/tags`, {
          method:  'POST',
          headers: { 'Content-Type': 'application/json' },
          body:    JSON.stringify({ name: this.newName.trim() }),
        });
        if (!resp.ok) throw new Error((await resp.json()).detail || 'Failed to create.');
        this.newName = '';
        await this.load();
      } catch (e) {
        this.createError = e.message || 'Failed to create tag.';
      } finally {
        this.creating = false;
      }
    },

    async remove(tag) {
      if (!confirm(`Delete "${tag.name}"? It will be removed from all books.`)) return;
      const resp = await authFetch(`${API_URL}/tags/${tag.id}`, { method: 'DELETE' });
      if (resp.ok || resp.status === 204) {
        await this.load();
      } else {
        this.error = 'Failed to delete tag.';
      }
    },
  };
};

class AdminTags extends HTMLElement {
  connectedCallback() {
    this.innerHTML = `
<div x-data="adminTags()" x-init="init()">

  <h2>Tags</h2>

  <p x-show="error" x-text="error" role="alert"
     style="color:var(--pico-del-color);"></p>

  <!-- Create form -->
  <article>
    <header><strong>New Tag</strong></header>
    <div style="display:flex; gap:.5rem; align-items:flex-end;">
      <label style="flex:1; margin:0;">
        Name
        <input type="text" x-model="newName" placeholder="e.g. sci-fi" @keydown.enter="create()" />
      </label>
      <button :aria-busy="creating" :disabled="creating || !newName.trim()"
              @click="create()" style="margin-bottom:var(--pico-spacing);">
        + Add
      </button>
    </div>
    <p x-show="createError" x-text="createError"
       style="color:var(--pico-del-color); font-size:.875rem; margin:.5rem 0 0;"></p>
  </article>

  <!-- Tag list -->
  <p x-show="loading" aria-busy="true" style="color:var(--pico-muted-color);">Loading…</p>

  <template x-if="!loading && tags.length === 0 && !error">
    <p style="color:var(--pico-muted-color);">No tags yet.</p>
  </template>

  <template x-if="!loading && tags.length > 0">
    <div style="display:flex; flex-wrap:wrap; gap:.5rem;">
      <template x-for="tag in tags" :key="tag.id">
        <span style="display:inline-flex; align-items:center; gap:.35rem; padding:.3em .7em;
                      border:1px solid var(--pico-muted-border-color); border-radius:2rem;
                      font-size:.85rem; background:var(--pico-card-background-color);">
          <i class="mdi mdi-tag-outline" style="font-size:.9em; color:var(--pico-muted-color);"></i>
          <span x-text="tag.name"></span>
          <button @click="remove(tag)" title="Delete tag"
                  style="background:none; border:none; margin:0; padding:0; cursor:pointer;
                         font-size:.85em; line-height:1; color:var(--pico-muted-color);">
            <i class="mdi mdi-close-circle"></i>
          </button>
        </span>
      </template>
    </div>
  </template>

</div>
`;
  }
}

customElements.define('admin-tags', AdminTags);
