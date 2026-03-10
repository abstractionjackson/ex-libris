/**
 * <admin-data> — library export and import.
 *
 * Export: GET /export — downloads a dated .json file.
 * Import: reads a .json file, POSTs to /export/import, shows results.
 *
 * No shadow DOM — inherits Pico CSS and Alpine.js from the page.
 * Reads window.API_URL for the API base.
 */

window.adminData = function adminData() {
  return {
    // Export state
    exporting: false,
    exportError: null,

    // Import state
    importFile: null,
    importing: false,
    importError: null,
    importResult: null,

    async exportLibrary() {
      this.exporting    = true;
      this.exportError  = null;
      try {
        const resp = await authFetch(`${API_URL}/export`);
        if (!resp.ok) throw new Error((await resp.json()).detail || 'Export failed.');
        const data     = await resp.json();
        const blob     = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
        const url      = URL.createObjectURL(blob);
        const date     = new Date().toISOString().split('T')[0];
        const a        = document.createElement('a');
        a.href         = url;
        a.download     = `ex-libris-${date}.json`;
        a.click();
        URL.revokeObjectURL(url);
      } catch (e) {
        this.exportError = e.message || 'Export failed.';
      } finally {
        this.exporting = false;
      }
    },

    onFileChange(event) {
      this.importFile   = event.target.files[0] || null;
      this.importResult = null;
      this.importError  = null;
    },

    async importLibrary() {
      if (!this.importFile) return;
      this.importing    = true;
      this.importError  = null;
      this.importResult = null;
      try {
        const text = await this.importFile.text();
        const payload = JSON.parse(text);
        const resp = await authFetch(`${API_URL}/export/import`, {
          method:  'POST',
          headers: { 'Content-Type': 'application/json' },
          body:    JSON.stringify(payload),
        });
        if (!resp.ok) {
          const err = await resp.json().catch(() => ({}));
          throw new Error(err.detail || `Server error ${resp.status}.`);
        }
        this.importResult = await resp.json();
        this.importFile   = null;
        // Reset the file input
        const input = this.querySelector?.('input[type="file"]')
          || document.querySelector('admin-data input[type="file"]');
        if (input) input.value = '';
      } catch (e) {
        this.importError = e.message || 'Import failed.';
      } finally {
        this.importing = false;
      }
    },
  };
};

class AdminData extends HTMLElement {
  connectedCallback() {
    this.innerHTML = `
<div x-data="adminData()">

  <h2>Data</h2>

  <!-- ── Export ─────────────────────────────────────────────── -->
  <article>
    <header><strong>Export Library</strong></header>
    <p>Download your entire library — books, tags, categories, and status history — as a portable JSON file.</p>

    <button @click="exportLibrary()" :aria-busy="exporting" :disabled="exporting">
      <i class="mdi mdi-download"></i> Download export
    </button>

    <p x-show="exportError" x-text="exportError" role="alert"
       style="color:var(--pico-del-color); margin:.75rem 0 0; font-size:.875rem;"></p>
  </article>

  <!-- ── Import ─────────────────────────────────────────────── -->
  <article>
    <header><strong>Import Library</strong></header>
    <p>
      Upload a JSON export file. Existing books are skipped (matched by ISBN, then title + author).
      Missing categories, tags, and status history are created automatically.
    </p>

    <label>
      Export file (.json)
      <input type="file" accept=".json" @change="onFileChange($event)" />
    </label>

    <button @click="importLibrary()"
            :disabled="!importFile || importing"
            :aria-busy="importing"
            style="margin-top:.5rem;">
      <i class="mdi mdi-upload"></i> Import
    </button>

    <!-- Error -->
    <p x-show="importError" x-text="importError" role="alert"
       style="color:var(--pico-del-color); margin:.75rem 0 0; font-size:.875rem;"></p>

    <!-- Result summary -->
    <template x-if="importResult">
      <div style="margin-top:1rem; padding:.75rem 1rem; border-radius:var(--pico-border-radius);
                  border:1px solid var(--pico-muted-border-color); background:var(--pico-card-background-color);">
        <p style="margin:0 0 .4rem;"><strong>Import complete</strong></p>
        <p style="margin:0; font-size:.875rem; color:var(--pico-color);">
          <span x-text="importResult.imported"></span> imported
          &nbsp;·&nbsp;
          <span x-text="importResult.skipped"></span> skipped
        </p>
        <template x-if="importResult.errors.length > 0">
          <details style="margin-top:.6rem;">
            <summary style="font-size:.875rem; cursor:pointer;">
              <span x-text="importResult.errors.length"></span> error(s)
            </summary>
            <ul style="font-size:.8rem; margin:.4rem 0 0; padding-left:1.2rem;">
              <template x-for="err in importResult.errors" :key="err">
                <li x-text="err"></li>
              </template>
            </ul>
          </details>
        </template>
      </div>
    </template>
  </article>

</div>
`;
  }
}

customElements.define('admin-data', AdminData);
