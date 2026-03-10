/**
 * <admin-categories> — manage book categories (create, view, edit, delete).
 *
 * No shadow DOM — inherits Pico CSS and Alpine.js from the page.
 * Reads window.API_URL for the API base.
 */

window.adminCategories = function adminCategories() {
  return {
    categories: [],
    loading: true,
    error: null,

    // Create form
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
        const resp = await authFetch(`${API_URL}/categories`);
        if (!resp.ok) throw new Error();
        this.categories = await resp.json();
      } catch {
        this.error = 'Could not load categories.';
      } finally {
        this.loading = false;
      }
    },

    async create() {
      if (!this.newName.trim()) return;
      this.creating    = true;
      this.createError = null;
      try {
        const resp = await authFetch(`${API_URL}/categories`, {
          method:  'POST',
          headers: { 'Content-Type': 'application/json' },
          body:    JSON.stringify({ name: this.newName.trim() }),
        });
        if (!resp.ok) throw new Error((await resp.json()).detail || 'Failed to create.');
        this.newName = '';
        await this.load();
      } catch (e) {
        this.createError = e.message || 'Failed to create category.';
      } finally {
        this.creating = false;
      }
    },

    async remove(cat) {
      if (!confirm(`Delete "${cat.name}"? Books in this category will become uncategorized.`)) return;
      const resp = await authFetch(`${API_URL}/categories/${cat.id}`, { method: 'DELETE' });
      if (resp.ok || resp.status === 204) {
        await this.load();
      } else {
        this.error = 'Failed to delete category.';
      }
    },
  };
};

class AdminCategories extends HTMLElement {
  connectedCallback() {
    this.innerHTML = `
<div x-data="adminCategories()" x-init="init()">

  <h2>Categories</h2>

  <p x-show="error" x-text="error" role="alert"
     style="color:var(--pico-del-color);"></p>

  <!-- Create form -->
  <article>
    <header><strong>New Category</strong></header>
    <div style="display:flex; gap:.5rem; align-items:flex-end;">
      <label style="flex:1; margin:0;">
        Name
        <input type="text" x-model="newName" placeholder="e.g. Fiction" @keydown.enter="create()" />
      </label>
      <button :aria-busy="creating" :disabled="creating || !newName.trim()"
              @click="create()" style="margin-bottom:var(--pico-spacing);">
        + Add
      </button>
    </div>
    <p x-show="createError" x-text="createError"
       style="color:var(--pico-del-color); font-size:.875rem; margin:.5rem 0 0;"></p>
  </article>

  <!-- Category list -->
  <p x-show="loading" aria-busy="true" style="color:var(--pico-muted-color);">Loading…</p>

  <template x-if="!loading && categories.length === 0 && !error">
    <p style="color:var(--pico-muted-color);">No categories yet.</p>
  </template>

  <template x-if="!loading && categories.length > 0">
    <div>
      <template x-for="cat in categories" :key="cat.id">
        <div style="margin-bottom:.5rem; border:1px solid var(--pico-muted-border-color); border-radius:var(--pico-border-radius); padding:.6rem .9rem; background:var(--pico-card-background-color);">

          <!-- View row -->
          <div style="display:flex; align-items:center; gap:.75rem;">
            <span x-text="cat.name" style="flex:1;"></span>
            <button class="outline contrast action-btn" @click="remove(cat)"><i class="mdi mdi-delete"></i></button>
          </div>

        </div>
      </template>
    </div>
  </template>

</div>
`;
  }
}

customElements.define('admin-categories', AdminCategories);
