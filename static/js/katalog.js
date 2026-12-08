/**
 * Escape karakter HTML untuk mencegah XSS dari data JSON.
 * @param {string} str
 * @returns {string}
 */
function escapeHtml(str) {
  if (str === null || str === undefined) return '';
  return String(str)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

/**
 * Debounce: tunda eksekusi fungsi selama `delay` ms setelah pemanggilan terakhir.
 * @param {Function} fn
 * @param {number} delay
 */
function debounce(fn, delay) {
  let timer;
  return function (...args) {
    clearTimeout(timer);
    timer = setTimeout(() => fn.apply(this, args), delay);
  };
}

const MAX_FOTO_SIZE_BYTES = 5 * 1024 * 1024; // 5 MB
const MAX_HARGA_VALUE = 2000000000;

const STATUS_LABELS = {
  tersedia: 'Tersedia',
  dalam_proses: 'Dalam Proses',
  selesai: 'Selesai',
};

let currentFetchController = null;
// Render Kartu Barang

function renderKartuBarang(b) {
  const fotoHtml = b.foto_url
    ? `<img src="${escapeHtml(b.foto_url)}" alt="${escapeHtml(b.nama)}" loading="lazy">`
    : `<div class="card-img-placeholder" aria-hidden="true">
         <svg width="32" height="32" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" class="placeholder-icon">
           <rect width="18" height="18" x="3" y="3" rx="2" ry="2"/>
           <circle cx="9" cy="9" r="2"/>
           <path d="m21 15-3.086-3.086a2 2 0 0 0-2.828 0L6 21"/>
         </svg>
       </div>`;

  const statusLabel = b.status_label || b.status_display || STATUS_LABELS[b.status] || b.status;
  const statusBadge = b.status !== 'tersedia'
    ? `<span class="badge badge-status badge-status-${escapeHtml(b.status)}">
         ${escapeHtml(statusLabel)}
       </span>`
    : '';

  return `
    <a href="${escapeHtml(b.detail_url)}" class="barang-card" aria-label="${escapeHtml(b.nama)}">
      <div class="card-img-wrap">
        ${fotoHtml}
        <div class="card-badges">
          <span class="badge badge-${escapeHtml(b.jenis)}">${escapeHtml(b.jenis_label)}</span>
          ${statusBadge}
        </div>
      </div>
      <div class="card-body">
        <span class="card-kategori">${escapeHtml(b.kategori)}</span>
        <h3 class="card-nama">${escapeHtml(b.nama)}</h3>
        <span class="card-kondisi">${escapeHtml(b.kondisi)}</span>
        <div class="card-footer">
          <span class="card-harga">${escapeHtml(b.harga_display)}</span>
          <span class="card-penjual">
            <svg width="12" height="12" viewBox="0 0 24 24" fill="none"
                 stroke="currentColor" stroke-width="2" aria-hidden="true">
              <path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/>
              <circle cx="12" cy="7" r="4"/>
            </svg>
            ${escapeHtml(b.penjual.username)}
          </span>
        </div>
      </div>
    </a>`;
}

// Fetch & Render Grid (AJAX)

function getCurrentFilterParams() {
  return {
    q: document.getElementById('search-input')?.value.trim() || '',
    kategori: document.getElementById('filter-kategori')?.value || '',
    jenis: document.getElementById('filter-jenis')?.value || '',
    sort: document.getElementById('sort-select')?.value || '-dibuat_pada',
  };
}

async function fetchBarang(params = null) {
  const grid = document.getElementById('barang-grid');
  if (!grid) return;

  if (currentFetchController) {
    currentFetchController.abort();
  }
  currentFetchController = new AbortController();
  const { signal } = currentFetchController;

  const filterParams = params || getCurrentFilterParams();
  const endpoint = window.KATALOG_JSON_URL || '/katalog/json/';
  const url = new URL(endpoint, window.location.origin);

  Object.entries(filterParams).forEach(([k, v]) => {
    if (v) url.searchParams.set(k, v);
  });

  try {
    grid.innerHTML = '<div class="empty-state" style="grid-column:1/-1"><p>Memuat daftar barang…</p></div>';
    const res = await fetch(url.toString(), {
      headers: { 'X-Requested-With': 'XMLHttpRequest' },
      signal,
    });

    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();

    const barangList = Array.isArray(data) ? data : (data.barang || []);

    if (barangList.length === 0) {
      grid.innerHTML = `
        <div class="empty-state" style="grid-column:1/-1">
          <svg width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" class="empty-state-svg" style="margin: 0 auto 12px; color: var(--color-secondary);">
            <circle cx="11" cy="11" r="8"/><path d="m21 21-4.35-4.35"/>
          </svg>
          <h2>Barang tidak ditemukan</h2>
          <p>Coba ubah kata kunci atau bersihkan filter pencarianmu.</p>
          <button type="button" class="btn btn-ghost" style="margin-top:16px" onclick="document.getElementById('btn-reset-filter').click()">
            Reset Filter
          </button>
        </div>`;
    } else {
      grid.innerHTML = barangList.map(renderKartuBarang).join('');
    }

    const counter = document.querySelector('.katalog-count strong');
    if (counter) {
      counter.textContent = Array.isArray(data) ? data.length : (data.total || barangList.length);
    }

    if (window.history.replaceState) {
      const searchParams = new URLSearchParams();
      if (filterParams.q) searchParams.set('q', filterParams.q);
      if (filterParams.kategori) searchParams.set('kategori', filterParams.kategori);
      if (filterParams.jenis) searchParams.set('jenis', filterParams.jenis);
      if (filterParams.sort && filterParams.sort !== '-dibuat_pada') {
        searchParams.set('sort', filterParams.sort);
      }
      const newQuery = searchParams.toString();
      const newPath = newQuery ? `${window.location.pathname}?${newQuery}` : window.location.pathname;
      window.history.replaceState({}, '', newPath);
    }
  } catch (err) {
    if (err.name === 'AbortError') return;
    console.error('[katalog.js] fetchBarang error:', err);
    grid.innerHTML = '<div class="empty-state" style="grid-column:1/-1"><p>Gagal memuat data. Silakan muat ulang halaman.</p></div>';
  }
}

// Live Search, Dropdown Filter, & Reset

function initToolbarControls() {
  const searchInput = document.getElementById('search-input');
  const filterForm = document.getElementById('katalog-filter-form');
  const resetBtn = document.getElementById('btn-reset-filter');

  if (searchInput) {
    const debouncedSearch = debounce(() => {
      fetchBarang(getCurrentFilterParams());
    }, 300);
    searchInput.addEventListener('input', debouncedSearch);
  }

  ['filter-kategori', 'filter-jenis', 'sort-select'].forEach((id) => {
    const el = document.getElementById(id);
    if (el) {
      el.addEventListener('change', () => {
        fetchBarang(getCurrentFilterParams());
      });
    }
  });

  if (filterForm) {
    filterForm.addEventListener('submit', (e) => {
      e.preventDefault();
      fetchBarang(getCurrentFilterParams());
    });
  }

  if (resetBtn) {
    resetBtn.addEventListener('click', () => {
      if (searchInput) searchInput.value = '';

      const filterKategori = document.getElementById('filter-kategori');
      if (filterKategori) filterKategori.value = '';

      const filterJenis = document.getElementById('filter-jenis');
      if (filterJenis) filterJenis.value = '';

      const sortSelect = document.getElementById('sort-select');
      if (sortSelect) sortSelect.value = '-dibuat_pada';

      fetchBarang({ q: '', kategori: '', jenis: '', sort: '-dibuat_pada' });
    });
  }
}

// Modal Upload Barang (AJAX)

function initTambahBarangModal() {
  const modal = document.getElementById('modal-tambah-barang');
  const closeBtn = document.getElementById('btn-close-modal-tambah');
  const form = document.getElementById('form-tambah-barang-ajax');
  const errBox = document.getElementById('ajax-form-errors');

  if (!modal || !form) return;

  const jenisSelect = form.querySelector('#ajax-jenis');
  const hargaInput = form.querySelector('#ajax-harga');
  const defaultHargaPlaceholder = hargaInput ? hargaInput.placeholder : '';

  const syncHargaField = () => {
    if (!jenisSelect || !hargaInput) return;
    const isGratis = jenisSelect.value === 'donasi' || jenisSelect.value === 'pinjam';
    hargaInput.disabled = isGratis;
    if (isGratis) {
      hargaInput.value = '';
      hargaInput.placeholder = 'Tidak diperlukan untuk donasi atau pinjam';
    } else {
      hargaInput.placeholder = defaultHargaPlaceholder;
    }
  };

  if (jenisSelect) {
    jenisSelect.addEventListener('change', syncHargaField);
  }

  const openModal = (e) => {
    if (e) e.preventDefault();
    modal.style.display = 'flex';
    document.body.style.overflow = 'hidden';
    if (errBox) errBox.innerHTML = '';
    syncHargaField();
    const firstInput = modal.querySelector('#ajax-nama');
    if (firstInput) firstInput.focus();
  };

  const closeModal = () => {
    modal.style.display = 'none';
    document.body.style.overflow = '';
    form.reset();
    syncHargaField();
    if (errBox) errBox.innerHTML = '';
  };

  const openButtons = document.querySelectorAll('#btn-open-modal-tambah, .btn-open-modal-tambah');
  openButtons.forEach((btn) => btn.addEventListener('click', openModal));

  if (closeBtn) closeBtn.addEventListener('click', closeModal);
  modal.addEventListener('click', (e) => { if (e.target === modal) closeModal(); });
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && modal.style.display === 'flex') closeModal();
  });

  const renderClientErrors = (items) => {
    if (!errBox) return;
    const html = items
      .map(([field, msg]) => `<li><strong>${escapeHtml(field)}:</strong> ${escapeHtml(msg)}</li>`)
      .join('');
    errBox.innerHTML = `<ul class="ajax-error-list">${html}</ul>`;
  };

  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    if (errBox) errBox.innerHTML = '';

    // Pre-check sisi klien sebelum upload
    const clientErrors = [];
    const namaInput = form.querySelector('#ajax-nama');
    const fotoInput = form.querySelector('input[type="file"][name="foto"]');
    const jenisVal = jenisSelect ? jenisSelect.value : 'jual';

    if (!namaInput || !namaInput.value.trim()) {
      clientErrors.push(['Nama', 'Nama barang tidak boleh kosong.']);
    }
    if (jenisVal === 'jual') {
      const hargaNum = Number(hargaInput?.value);
      if (!hargaInput?.value || Number.isNaN(hargaNum) || hargaNum <= 0) {
        clientErrors.push(['Harga', 'Barang yang dijual wajib mencantumkan harga lebih dari Rp 0.']);
      } else if (hargaNum > MAX_HARGA_VALUE) {
        clientErrors.push(['Harga', 'Harga barang maksimal Rp 2.000.000.000.']);
      }
    }
    if (!fotoInput || !fotoInput.files || fotoInput.files.length === 0) {
      clientErrors.push(['Foto', 'Foto barang wajib diunggah.']);
    } else if (fotoInput.files[0].size > MAX_FOTO_SIZE_BYTES) {
      clientErrors.push(['Foto', 'Ukuran berkas foto tidak boleh melebihi 5 MB.']);
    }

    if (clientErrors.length > 0) {
      renderClientErrors(clientErrors);
      return;
    }

    const submitBtn = form.querySelector('[type="submit"]');
    const originalText = submitBtn.textContent;
    submitBtn.disabled = true;
    submitBtn.textContent = 'Mengunggah…';

    try {
      const formData = new FormData(form);
      const res = await fetch(form.action, {
        method: 'POST',
        body: formData,
        headers: {
          'X-CSRFToken': formData.get('csrfmiddlewaretoken'),
          'X-Requested-With': 'XMLHttpRequest',
        },
      });

      // Sesi habis: Django @login_required mengembalikan redirect ke halaman login
      if (res.redirected && res.url.includes('/login')) {
        if (errBox) {
          errBox.innerHTML =
            '<p class="form-error">Sesi login telah berakhir. Silakan muat ulang halaman dan masuk kembali.</p>';
        }
        return;
      }

      if (res.status === 201) {
        closeModal();
        const ctaBar = document.querySelector('.katalog-cta-bar');
        if (ctaBar) ctaBar.remove();
        await fetchBarang(getCurrentFilterParams());
        showNotification('Barang berhasil diunggah!', 'success');
        return;
      }

      const contentType = res.headers.get('content-type') || '';
      if (contentType.includes('application/json')) {
        const data = await res.json();
        if (errBox && data.errors) {
          const msgs = Object.entries(data.errors)
            .flatMap(([field, errs]) =>
              errs.map((err) => `<li><strong>${escapeHtml(field)}:</strong> ${escapeHtml(err)}</li>`)
            )
            .join('');
          errBox.innerHTML = `<ul class="ajax-error-list">${msgs}</ul>`;
        } else if (errBox) {
          errBox.innerHTML = '<p class="form-error">Periksa kembali isian formulir Anda.</p>';
        }
      } else if (res.status === 401 || res.status === 403) {
        if (errBox) {
          errBox.innerHTML =
            '<p class="form-error">Sesi atau token keamanan tidak valid. Silakan muat ulang halaman.</p>';
        }
      } else if (res.status === 413) {
        if (errBox) {
          errBox.innerHTML =
            '<p class="form-error">Ukuran berkas foto terlalu besar. Maksimum 5 MB.</p>';
        }
      } else if (errBox) {
        errBox.innerHTML = '<p class="form-error">Terjadi kesalahan pada server. Coba lagi.</p>';
      }
    } catch (err) {
      console.error('[katalog.js] submit error:', err);
      if (errBox) {
        errBox.innerHTML = '<p class="form-error">Gagal terhubung ke server. Periksa koneksimu dan coba lagi.</p>';
      }
    } finally {
      submitBtn.disabled = false;
      submitBtn.textContent = originalText;
    }
  });
}

// Notification Toast

function showNotification(message, type = 'info') {
  const toast = document.createElement('div');
  toast.className = `toast toast-${type}`;
  toast.textContent = message;
  document.body.appendChild(toast);

  requestAnimationFrame(() => toast.classList.add('toast-show'));
  setTimeout(() => {
    toast.classList.remove('toast-show');
    setTimeout(() => toast.remove(), 400);
  }, 3000);
}

// Initialization
document.addEventListener('DOMContentLoaded', () => {
  initToolbarControls();
  initTambahBarangModal();
});

// Sinkronisasi ulang grid jika halaman dipulihkan dari browser bfcache (mis. setelah hapus barang & tekan Back)
window.addEventListener('pageshow', (e) => {
  if (e.persisted) {
    fetchBarang(getCurrentFilterParams());
  }
});