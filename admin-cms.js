/**
 * OCCASIOS CMS Admin Controller (admin-cms.js)
 * Handles:
 * - Dashboard stats, recent updates, last published time, shortcuts
 * - Site Content & SEO editor (Save as Draft, Preview Changes, Publish, Unpublish)
 * - Client-side image compression + direct-to-Supabase Storage signed uploads
 * - Gallery multi-image upload, video upload, categories CRUD, reorder, featured, publish/unpublish, preview
 * - Portfolio / Projects CRUD + publish workflow
 * - Testimonials CRUD + publish workflow
 * - Services publish/unpublish & reorder helpers
 */
(function () {
  'use strict';

  const esc = (s) => String(s == null ? '' : s)
    .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;').replace(/'/g, '&#39;');

  const fmtTime = (iso) => {
    if (!iso) return '—';
    try {
      const d = new Date(iso);
      return isNaN(d.getTime()) ? String(iso) : d.toLocaleString('en-IN', {
        day: '2-digit', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit'
      });
    } catch { return String(iso); }
  };

  function toast(msg, isError) {
    const container = document.getElementById('toast-container');
    if (!container) return;
    const t = document.createElement('div');
    t.className = 'toast-msg';
    if (isError) t.style.borderColor = '#E63946';
    t.textContent = msg;
    container.appendChild(t);
    setTimeout(() => {
      t.style.opacity = '0';
      setTimeout(() => t.remove(), 300);
    }, 3800);
  }
  window.cmsToast = toast;

  async function api(url, opts = {}) {
    const res = await fetch(url, {
      credentials: 'same-origin',
      headers: opts.body && !(opts.body instanceof FormData)
        ? { 'Content-Type': 'application/json', ...(opts.headers || {}) }
        : (opts.headers || {}),
      ...opts,
    });
    if (res.status === 401) {
      window.location.href = '/admin/login';
      throw new Error('Unauthorized');
    }
    const data = await res.json().catch(() => ({ success: false, error: 'Invalid server response' }));
    if (!res.ok || !data.success) {
      const detail = Array.isArray(data.errors) && data.errors.length ? data.errors.join(' ') : (data.error || 'Request failed');
      throw new Error(detail);
    }
    return data;
  }

  // ---------------------------------------------------------------------------
  // Client-side image optimisation + Direct-to-Supabase signed upload
  // ---------------------------------------------------------------------------
  function compressImage(file, maxWidth = 1920, quality = 0.84) {
    return new Promise((resolve) => {
      if (!file.type || !file.type.startsWith('image/') || file.type === 'image/svg+xml' || file.type === 'image/gif') {
        return resolve(file);
      }
      const img = new Image();
      const objUrl = URL.createObjectURL(file);
      img.onload = () => {
        URL.revokeObjectURL(objUrl);
        let w = img.naturalWidth, h = img.naturalHeight;
        if (w > maxWidth) {
          h = Math.round((h * maxWidth) / w);
          w = maxWidth;
        }
        const canvas = document.createElement('canvas');
        canvas.width = w;
        canvas.height = h;
        const ctx = canvas.getContext('2d');
        ctx.drawImage(img, 0, 0, w, h);
        const outType = file.type === 'image/png' ? 'image/webp' : 'image/webp';
        canvas.toBlob((blob) => {
          if (!blob || blob.size >= file.size) return resolve(file);
          const base = file.name.replace(/\.[^.]+$/, '');
          resolve(new File([blob], base + '.webp', { type: outType }));
        }, outType, quality);
      };
      img.onerror = () => { URL.revokeObjectURL(objUrl); resolve(file); };
      img.src = objUrl;
    });
  }

  function fileToDataUrl(file) {
    return new Promise((resolve, reject) => {
      const r = new FileReader();
      r.onload = (e) => resolve(e.target.result);
      r.onerror = reject;
      r.readAsDataURL(file);
    });
  }

  async function uploadMediaFile(rawFile) {
    const file = await compressImage(rawFile);
    const b64 = await fileToDataUrl(file);
    const up = await api('/api/admin/upload', {
      method: 'POST',
      body: JSON.stringify({ file_data: b64, filename: file.name })
    });
    return { url: up.url, storage_path: up.url.replace(/^\/api\/media\//, '') };
  }
  window.cmsUploadMediaFile = uploadMediaFile;

  // Helper to switch active tab programmatically
  function switchTab(tabId) {
    const btn = document.querySelector(`.nav-tab-btn[data-tab="${tabId}"]`);
    if (btn) btn.click();
  }
  window.cmsSwitchTab = switchTab;

  // ---------------------------------------------------------------------------
  // 1. DASHBOARD OVERVIEW
  // ---------------------------------------------------------------------------
  async function loadDashboard() {
    try {
      const { stats } = await api('/api/admin/stats');
      const set = (id, val) => { const el = document.getElementById(id); if (el) el.textContent = val; };
      set('stat-gallery-total', stats.gallery ?? 0);
      set('stat-gallery-sub', `${stats.gallery_published ?? 0} published · ${stats.gallery_draft ?? 0} draft`);
      set('stat-projects-pub', stats.projects_published ?? 0);
      set('stat-projects-sub', `${stats.projects_total ?? 0} total projects`);
      set('stat-services-total', stats.services ?? 0);
      set('stat-testimonials-total', stats.testimonials_published ?? stats.testimonials ?? 0);
      set('stat-testimonials-sub', `${stats.testimonials ?? 0} total reviews`);
      set('stat-drafts-total', stats.drafts ?? 0);
      set('stat-enquiries-total', stats.enquiries ?? 0);
      const warn = document.getElementById('persistence-warning');
      if (warn) warn.hidden = stats.storage_mode === 'supabase';
      if (stats.last_published && stats.last_published.created_at) {
        set('stat-last-published', fmtTime(stats.last_published.created_at));
        set('stat-last-pub-entity', `Section: ${stats.last_published.entity || 'site'}`);
      } else {
        set('stat-last-published', 'Not yet logged');
        set('stat-last-pub-entity', 'Click Publish in any section');
      }

      const tbody = document.getElementById('dashboard-recent-body');
      if (tbody) {
        const recent = stats.recent || [];
        if (!recent.length) {
          tbody.innerHTML = '<tr><td colspan="4" style="text-align:center;padding:1.5rem;color:var(--color-text-faint);">No recent updates yet.</td></tr>';
        } else {
          tbody.innerHTML = recent.map(r => `
            <tr>
              <td><span class="has-image-badge">${esc(r.type)}</span></td>
              <td style="color:var(--color-gold-light);font-weight:600;">${esc(r.title || '—')}</td>
              <td>${r.status === 'draft'
                ? '<span class="needs-image-badge">DRAFT</span>'
                : '<span class="has-image-badge">PUBLISHED</span>'}</td>
              <td style="color:var(--color-text-faint);font-size:0.82rem;">${esc(fmtTime(r.updated_at))}</td>
            </tr>
          `).join('');
        }
      }
    } catch (e) {
      console.error('Dashboard load error:', e);
    }
  }
  window.cmsLoadDashboard = loadDashboard;

  // ---------------------------------------------------------------------------
  // 2. SITE CONTENT & SEO EDITOR
  // ---------------------------------------------------------------------------
  const CONTENT_GROUPS = [
    {
      id: 'hero', title: 'Hero Section', desc: 'Main headline, subheading and preloader text on the homepage.',
      fields: [
        { key: 'hero.headline', label: 'Hero Headline *', type: 'text', required: true },
        { key: 'hero.subhead', label: 'Hero Subheading *', type: 'textarea', required: true },
        { key: 'hero.loader_text', label: 'Preloader Text', type: 'text' },
      ]
    },
    {
      id: 'promo', title: 'Announcements & Website Banner', desc: 'Top announcement bar and promotional banner above Services.',
      fields: [
        { key: 'announcement.enabled', label: 'Show Announcement Bar on Live Site', type: 'select', options: [['false', 'Hidden (Off)'], ['true', 'Visible (On)']] },
        { key: 'announcement.text', label: 'Announcement Text', type: 'text', placeholder: 'e.g. Booking open for Winter 2026–27 Bengali Weddings!' },
        { key: 'announcement.link', label: 'Announcement Link URL (optional)', type: 'text', placeholder: 'https://occasios.in/#contact or /#contact' },
        { key: 'banner.image', label: 'Promotional Banner Image', type: 'image' },
        { key: 'banner.image_alt', label: 'Banner Alt Text', type: 'text' },
        { key: 'banner.link', label: 'Banner Click URL (optional)', type: 'text', placeholder: '/#contact' },
      ]
    },
    {
      id: 'about', title: 'About Us Section', desc: 'Shown between the Hero and Services when About Text is non-empty.',
      fields: [
        { key: 'about.label', label: 'Section Label', type: 'text' },
        { key: 'about.title', label: 'Section Heading', type: 'text' },
        { key: 'about.text', label: 'About Us Description', type: 'textarea', placeholder: 'Write your brand story here to display the About Us section...' },
        { key: 'about.image', label: 'About Us Photo (optional)', type: 'image' },
      ]
    },
    {
      id: 'sections', title: 'Homepage Section Headings & 4-Step Process', desc: 'Customize headings and descriptions across Services, Gallery, Portfolio, Process, Testimonials and Service Area.',
      fields: [
        { key: 'services.label', label: 'Services Label', type: 'text' },
        { key: 'services.title', label: 'Services Heading', type: 'text' },
        { key: 'services.description', label: 'Services Description', type: 'textarea' },
        { key: 'gallery.label', label: 'Gallery Label', type: 'text' },
        { key: 'gallery.title', label: 'Gallery Heading', type: 'text' },
        { key: 'gallery.description', label: 'Gallery Description', type: 'textarea' },
        { key: 'projects.title', label: 'Portfolio / Projects Heading', type: 'text' },
        { key: 'projects.description', label: 'Portfolio / Projects Description', type: 'textarea' },
        { key: 'process.label', label: 'Process Label', type: 'text' },
        { key: 'process.title', label: 'Process Heading', type: 'text' },
        { key: 'process.description', label: 'Process Description', type: 'textarea' },
        { key: 'process.step1_title', label: 'Step 1 Title', type: 'text' },
        { key: 'process.step1_text', label: 'Step 1 Summary', type: 'textarea' },
        { key: 'process.step2_title', label: 'Step 2 Title', type: 'text' },
        { key: 'process.step2_text', label: 'Step 2 Summary', type: 'textarea' },
        { key: 'process.step3_title', label: 'Step 3 Title', type: 'text' },
        { key: 'process.step3_text', label: 'Step 3 Summary', type: 'textarea' },
        { key: 'process.step4_title', label: 'Step 4 Title', type: 'text' },
        { key: 'process.step4_text', label: 'Step 4 Summary', type: 'textarea' },
        { key: 'testimonials.label', label: 'Testimonials Label', type: 'text' },
        { key: 'testimonials.title', label: 'Testimonials Heading', type: 'text' },
        { key: 'testimonials.description', label: 'Testimonials Description', type: 'textarea' },
        { key: 'area.label', label: 'Service Area Label', type: 'text' },
        { key: 'area.title', label: 'Service Area Heading', type: 'text' },
        { key: 'area.lead', label: 'Service Area Lead Text', type: 'textarea' },
        { key: 'area.note', label: 'Service Area Footer Note', type: 'textarea' },
      ]
    },
    {
      id: 'contact', title: 'Contact, WhatsApp, Social Links & Footer', desc: 'Phone numbers, WhatsApp pre-filled message, email, studio address, Instagram/Facebook URLs and footer copy.',
      fields: [
        { key: 'contact.label', label: 'Contact Section Label', type: 'text' },
        { key: 'contact.title', label: 'Contact Heading', type: 'text' },
        { key: 'contact.description', label: 'Contact Description', type: 'textarea' },
        { key: 'contact.phone_number', label: 'Phone / WhatsApp Digits (with country code, e.g. 916297194589) *', type: 'text' },
        { key: 'contact.phone_display', label: 'Displayed Phone Number *', type: 'text' },
        { key: 'contact.whatsapp_message', label: 'WhatsApp Pre-filled Message', type: 'text' },
        { key: 'contact.email', label: 'Contact Email *', type: 'text' },
        { key: 'contact.address', label: 'Studio Address', type: 'text' },
        { key: 'contact.confirmation_text', label: 'Enquiry Form Confirmation Message', type: 'textarea' },
        { key: 'social.instagram', label: 'Instagram URL', type: 'text' },
        { key: 'social.facebook', label: 'Facebook URL', type: 'text' },
        { key: 'footer.tagline', label: 'Footer Tagline', type: 'text' },
        { key: 'footer.location_line', label: 'Footer Location Line', type: 'text' },
        { key: 'footer.sub_credit', label: 'Footer Sub-Credit Line', type: 'text' },
      ]
    },
    {
      id: 'seo', title: 'SEO Metadata', desc: 'Browser title, meta description, Open Graph & keywords for search engines.',
      fields: [
        { key: 'seo.title', label: 'SEO Page Title (max 120 chars) *', type: 'text' },
        { key: 'seo.description', label: 'SEO Meta Description (max 320 chars) *', type: 'textarea' },
        { key: 'seo.keywords', label: 'SEO Keywords (comma-separated)', type: 'textarea' },
      ]
    }
  ];

  let contentRowsByKey = {};

  function renderContentEditor() {
    const host = document.getElementById('cms-content-groups');
    if (!host) return;
    let hasDrafts = false;
    let latestUpdate = '';

    Object.values(contentRowsByKey).forEach(r => {
      if (r.draft_value != null || r.status !== 'published') hasDrafts = true;
      if (r.updated_at && r.updated_at > latestUpdate) latestUpdate = r.updated_at;
    });

    const badge = document.getElementById('content-status-badge');
    if (badge) {
      badge.className = hasDrafts ? 'needs-image-badge' : 'has-image-badge';
      badge.textContent = hasDrafts ? 'UNPUBLISHED DRAFTS' : 'ALL PUBLISHED';
    }
    const updEl = document.getElementById('content-last-updated');
    if (updEl) updEl.textContent = latestUpdate ? 'Last updated: ' + fmtTime(latestUpdate) : 'Not saved yet';

    host.innerHTML = CONTENT_GROUPS.map(g => {
      const fieldsHtml = g.fields.map(f => {
        const row = contentRowsByKey[f.key] || {};
        const val = row.draft_value != null ? row.draft_value : (row.content_value || '');
        const isDraft = row.draft_value != null || (row.status && row.status !== 'published');
        const id = 'cms-field-' + f.key.replace(/\./g, '-');
        let inputHtml = '';
        if (f.type === 'textarea') {
          inputHtml = `<textarea id="${id}" data-cms-key="${f.key}" class="form-control" rows="2" placeholder="${esc(f.placeholder || '')}">${esc(val)}</textarea>`;
        } else if (f.type === 'select') {
          inputHtml = `<select id="${id}" data-cms-key="${f.key}" class="form-control">${f.options.map(([v, l]) => `<option value="${esc(v)}" ${val === v ? 'selected' : ''}>${esc(l)}</option>`).join('')}</select>`;
        } else if (f.type === 'image') {
          inputHtml = `
            <div style="display:flex;gap:0.65rem;align-items:center;flex-wrap:wrap;">
              <input type="text" id="${id}" data-cms-key="${f.key}" class="form-control" style="flex:1;min-width:220px;" value="${esc(val)}" placeholder="Upload image or paste URL (leave blank to hide)">
              <label class="btn btn-outline" style="cursor:pointer;white-space:nowrap;">
                Upload Image
                <input type="file" accept="image/jpeg,image/png,image/webp" style="display:none;" data-cms-upload-target="${id}">
              </label>
              ${val ? `<button type="button" class="btn btn-danger" style="padding:0.4rem 0.65rem;" onclick="document.getElementById('${id}').value='';">Clear</button>` : ''}
            </div>
            ${val ? `<img src="${esc(val)}" alt="Preview" style="margin-top:0.5rem;max-height:110px;border-radius:4px;border:1px solid var(--color-border);">` : ''}
          `;
        } else {
          inputHtml = `<input type="text" id="${id}" data-cms-key="${f.key}" class="form-control" value="${esc(val)}" placeholder="${esc(f.placeholder || '')}">`;
        }
        return `
          <div class="form-group">
            <label for="${id}" class="form-label" style="display:flex;justify-content:space-between;align-items:center;">
              <span>${esc(f.label)}</span>
              ${isDraft ? '<span class="needs-image-badge">DRAFT</span>' : ''}
            </label>
            ${inputHtml}
          </div>
        `;
      }).join('');

      return `
        <div class="dashboard-card" style="margin-bottom:1.5rem;" data-content-group="${g.id}">
          <div class="card-header-bar">
            <div>
              <h3 style="font-family:var(--font-display);font-size:1.3rem;color:var(--color-gold-light);">${esc(g.title)}</h3>
              <p style="font-size:0.82rem;color:var(--color-text-muted);">${esc(g.desc)}</p>
            </div>
            <div style="display:flex;gap:0.5rem;flex-wrap:wrap;">
              <button type="button" class="btn btn-outline" onclick="cmsSaveContent('draft','${g.id}')">Save Draft</button>
              <button type="button" class="btn btn-gold" onclick="cmsSaveContent('publish','${g.id}')">Publish Section</button>
            </div>
          </div>
          <div style="padding:1.25rem;display:grid;grid-template-columns:repeat(auto-fit,minmax(320px,1fr));gap:1rem;">
            ${fieldsHtml}
          </div>
        </div>
      `;
    }).join('');

    host.querySelectorAll('input[data-cms-upload-target]').forEach(inp => {
      inp.addEventListener('change', async () => {
        const file = inp.files[0];
        if (!file) return;
        const target = document.getElementById(inp.dataset.cmsUploadTarget);
        try {
          toast('Optimising & uploading image to Supabase Storage...');
          const up = await uploadMediaFile(file);
          if (target) target.value = up.url;
          toast('Image uploaded! Click Publish to make it live.');
        } catch (err) {
          toast('Upload failed: ' + err.message, true);
        } finally {
          inp.value = '';
        }
      });
    });
  }

  async function loadContent() {
    try {
      const data = await api('/api/admin/content');
      contentRowsByKey = {};
      (data.content || []).forEach(r => {
        contentRowsByKey[r.section + '.' + r.content_key] = r;
      });
      renderContentEditor();
    } catch (e) {
      console.error('Content load error:', e);
    }
  }

  window.cmsSaveContent = async function (action, groupId) {
    const scope = groupId
      ? document.querySelector(`[data-content-group="${groupId}"]`)
      : document.getElementById('cms-content-groups');
    if (!scope) return;
    const items = [];
    scope.querySelectorAll('[data-cms-key]').forEach(el => {
      items.push({ key: el.dataset.cmsKey, value: el.value });
    });
    if (!items.length) return;
    if (action === 'unpublish' && !confirm('Unpublish these content fields? The live site will fall back to its default text.')) return;
    try {
      const res = await api('/api/admin/content/save', {
        method: 'POST',
        body: JSON.stringify({ action, items })
      });
      toast(res.message || 'Saved!');
      await loadContent();
      loadDashboard();
    } catch (err) {
      toast(err.message, true);
    }
  };

  // ---------------------------------------------------------------------------
  // 3. GALLERY CATEGORIES + ENHANCED GALLERY MANAGER
  // ---------------------------------------------------------------------------
  let allCategories = [];
  let cmsGallery = [];

  async function loadGalleryCategories() {
    try {
      const data = await api('/api/admin/gallery-categories');
      allCategories = data.items || [];
      renderCategoriesBar();
      populateCategoryDropdowns();
    } catch (e) {
      allCategories = [];
    }
  }

  function renderCategoriesBar() {
    const box = document.getElementById('gallery-categories-list');
    if (!box) return;
    if (!allCategories.length) {
      box.innerHTML = '<span style="font-size:0.82rem;color:var(--color-text-faint);">No custom categories yet.</span>';
      return;
    }
    box.innerHTML = allCategories.map(c => `
      <span style="display:inline-flex;align-items:center;gap:0.4rem;padding:0.3rem 0.65rem;border:1px solid var(--color-border);border-radius:999px;background:rgba(212,175,55,0.08);font-size:0.8rem;">
        <span style="color:var(--color-gold-light);">${esc(c.name)}</span>
        <button type="button" title="Rename category" style="background:none;border:0;color:var(--color-gold-warm);cursor:pointer;font-size:0.8rem;" onclick="cmsEditCategory(${c.id})">&#9998;</button>
        <button type="button" title="Delete category" style="background:none;border:0;color:#E63946;cursor:pointer;font-size:0.9rem;" onclick="cmsDeleteCategory(${c.id})">&times;</button>
      </span>
    `).join('');
  }

  function populateCategoryDropdowns() {
    const dl = document.getElementById('gallery-category-options');
    if (dl) {
      dl.innerHTML = allCategories.map(c => `<option value="${esc(c.name)}"></option>`).join('');
    }
    const filter = document.getElementById('filter-gallery-category');
    if (filter) {
      const cur = filter.value || 'all';
      const names = [...new Set([...allCategories.map(c => c.name), ...cmsGallery.map(g => g.category).filter(Boolean)])];
      filter.innerHTML = '<option value="all">All Categories</option>' +
        names.map(n => `<option value="${esc(n)}" ${cur === n ? 'selected' : ''}>${esc(n)}</option>`).join('');
    }
    const bulk = document.getElementById('bulk-gallery-category');
    if (bulk && allCategories.length) {
      bulk.innerHTML = allCategories.map(c => `<option value="${esc(c.name)}">${esc(c.name)}</option>`).join('');
    }
  }

  window.cmsAddCategory = async function () {
    const name = prompt('Enter new gallery category name (e.g. Mehendi, Sangeet, Corporate):');
    if (!name || !name.trim()) return;
    try {
      await api('/api/admin/gallery-categories', {
        method: 'POST',
        body: JSON.stringify({ name: name.trim(), status: 'published', display_order: allCategories.length + 1 })
      });
      toast('Category created.');
      loadGalleryCategories();
    } catch (err) { toast(err.message, true); }
  };

  window.cmsEditCategory = async function (id) {
    const cat = allCategories.find(c => c.id === id);
    if (!cat) return;
    const name = prompt('Rename category:', cat.name);
    if (!name || !name.trim() || name.trim() === cat.name) return;
    try {
      await api(`/api/admin/gallery-categories/${id}`, {
        method: 'PUT',
        body: JSON.stringify({ name: name.trim() })
      });
      toast('Category updated.');
      loadGalleryCategories();
    } catch (err) { toast(err.message, true); }
  };

  window.cmsDeleteCategory = async function (id) {
    if (!confirm('Delete this gallery category? (Existing photos will keep their label.)')) return;
    try {
      await api(`/api/admin/gallery-categories/${id}`, { method: 'DELETE' });
      toast('Category deleted.');
      loadGalleryCategories();
    } catch (err) { toast(err.message, true); }
  };

  async function loadCmsGallery() {
    try {
      const data = await api('/api/admin/gallery');
      cmsGallery = (data.gallery || []).slice().sort((a, b) => (a.display_order || 0) - (b.display_order || 0) || a.id - b.id);
      populateCategoryDropdowns();
      renderCmsGallery();
      const counter = document.getElementById('counter-gallery');
      if (counter) counter.textContent = cmsGallery.length;
      const countLabel = document.getElementById('gallery-count-label');
      if (countLabel) countLabel.textContent = `Showing ${cmsGallery.length} items`;
    } catch (e) { console.error(e); }
  }
  window.cmsLoadGallery = loadCmsGallery;

  function renderCmsGallery() {
    const grid = document.getElementById('gallery-admin-grid');
    if (!grid) return;
    const typeF = (document.getElementById('filter-gallery-type') || {}).value || 'all';
    const catF = (document.getElementById('filter-gallery-category') || {}).value || 'all';
    const statusF = (document.getElementById('filter-gallery-status') || {}).value || 'all';

    let list = cmsGallery;
    if (typeF !== 'all') list = list.filter(x => x.type === typeF);
    if (catF !== 'all') list = list.filter(x => x.category === catF);
    if (statusF !== 'all') list = list.filter(x => (x.status || 'published') === statusF);

    if (!list.length) {
      grid.innerHTML = '<p style="padding:2.5rem;color:var(--color-text-muted);text-align:center;grid-column:1/-1;">No gallery items match the current filter.</p>';
      return;
    }

    grid.innerHTML = list.map((item, idx) => {
      const isVideo = item.type === 'video';
      const isDirect = isVideo && (/\.(mp4|webm|mov)(\?|$)/i.test(item.url) || item.url.includes('/videos/') || item.url.includes('assets/uploads/'));
      const isPub = (item.status || 'published') === 'published';
      const isFeat = !!item.is_featured;
      const mediaHtml = isVideo && isDirect
        ? `<video src="${esc(item.url)}" controls preload="metadata" style="width:100%;height:100%;object-fit:cover;"></video>`
        : isVideo
          ? `<div style="width:100%;height:100%;display:flex;flex-direction:column;align-items:center;justify-content:center;background:#180308;color:var(--color-gold);"><div style="font-size:2.2rem;">&#127916;</div><span style="font-size:0.78rem;color:var(--color-gold-light);">Video Link</span></div>`
          : `<img src="${esc(item.url)}" alt="${esc(item.title)}" loading="lazy" style="width:100%;height:100%;object-fit:cover;cursor:pointer;" onclick="cmsPreviewMedia('${esc(item.url)}','${esc(item.type)}','${esc(item.title)}')">`;

      return `
        <div class="gallery-admin-card" data-id="${item.id}" style="${!isPub ? 'opacity:0.78;border-style:dashed;' : ''}">
          <div class="gallery-thumb-wrapper" style="position:relative;aspect-ratio:4/3;background:#100204;overflow:hidden;">
            <span class="type-badge" style="top:0.5rem;left:0.5rem;">${isVideo ? 'VIDEO' : 'PHOTO'}</span>
            <span style="position:absolute;top:0.5rem;right:0.5rem;display:flex;gap:0.25rem;z-index:2;">
              ${isFeat ? '<span class="has-image-badge" style="background:rgba(212,175,55,0.9);color:#060205;">&#9733; FEATURED</span>' : ''}
              <span class="${isPub ? 'has-image-badge' : 'needs-image-badge'}">${isPub ? 'LIVE' : 'DRAFT'}</span>
            </span>
            ${mediaHtml}
          </div>
          <div class="gallery-card-details" style="padding:0.95rem;">
            <h4 style="font-family:var(--font-display);font-size:1.12rem;color:var(--color-gold-light);margin-bottom:0.15rem;">${esc(item.title)}</h4>
            <p style="font-size:0.82rem;color:var(--color-gold-warm);font-weight:600;">${esc(item.category)}</p>
            ${item.description ? `<p style="font-size:0.78rem;color:var(--color-text-muted);margin-top:0.25rem;">${esc(item.description)}</p>` : ''}
            <div style="display:flex;gap:0.35rem;flex-wrap:wrap;margin-top:0.75rem;">
              <button type="button" class="btn btn-outline" style="padding:0.25rem 0.5rem;font-size:0.75rem;" title="Move earlier" onclick="cmsMoveGallery(${item.id},-1)" ${idx === 0 ? 'disabled' : ''}>&#8593;</button>
              <button type="button" class="btn btn-outline" style="padding:0.25rem 0.5rem;font-size:0.75rem;" title="Move later" onclick="cmsMoveGallery(${item.id},1)" ${idx === list.length - 1 ? 'disabled' : ''}>&#8595;</button>
              <button type="button" class="btn btn-outline" style="padding:0.25rem 0.55rem;font-size:0.75rem;" title="Toggle featured" onclick="cmsToggleGalleryFeatured(${item.id})">${isFeat ? '&#9733; Unfeature' : '&#9734; Feature'}</button>
              <button type="button" class="btn ${isPub ? 'btn-outline' : 'btn-gold'}" style="padding:0.25rem 0.55rem;font-size:0.75rem;" onclick="cmsToggleGalleryStatus(${item.id})">${isPub ? 'Unpublish' : 'Publish'}</button>
            </div>
            <div style="display:flex;gap:0.45rem;margin-top:0.5rem;">
              <button type="button" class="btn btn-outline" style="flex:1;padding:0.3rem 0.5rem;font-size:0.8rem;" onclick="cmsEditGallery(${item.id})">Edit</button>
              <button type="button" class="btn btn-danger" style="flex:1;padding:0.3rem 0.5rem;font-size:0.8rem;" onclick="cmsDeleteGallery(${item.id})">Delete</button>
            </div>
          </div>
        </div>
      `;
    }).join('');
  }

  window.cmsPreviewMedia = function (url, type, title) {
    const modal = document.getElementById('media-preview-modal');
    const body = document.getElementById('media-preview-body');
    const head = document.getElementById('media-preview-title');
    if (!modal || !body) return;
    head.textContent = title || 'Media Preview';
    body.innerHTML = type === 'video'
      ? `<video src="${esc(url)}" controls autoplay style="max-width:100%;max-height:70vh;border-radius:6px;"></video>`
      : `<img src="${esc(url)}" alt="${esc(title)}" style="max-width:100%;max-height:70vh;border-radius:6px;object-fit:contain;">`;
    modal.removeAttribute('hidden');
  };

  window.cmsMoveGallery = async function (id, dir) {
    const idx = cmsGallery.findIndex(x => x.id === id);
    const swap = idx + dir;
    if (idx < 0 || swap < 0 || swap >= cmsGallery.length) return;
    [cmsGallery[idx], cmsGallery[swap]] = [cmsGallery[swap], cmsGallery[idx]];
    renderCmsGallery();
    try {
      await api('/api/admin/gallery/reorder', {
        method: 'PUT',
        body: JSON.stringify({ ids: cmsGallery.map(x => x.id) })
      });
      toast('Gallery order updated.');
    } catch (err) { toast(err.message, true); loadCmsGallery(); }
  };

  window.cmsToggleGalleryFeatured = async function (id) {
    const item = cmsGallery.find(x => x.id === id);
    if (!item) return;
    try {
      await api(`/api/admin/gallery/${id}`, {
        method: 'PUT',
        body: JSON.stringify({ is_featured: item.is_featured ? 0 : 1 })
      });
      toast(item.is_featured ? 'Removed from featured.' : 'Marked as featured!');
      loadCmsGallery();
    } catch (err) { toast(err.message, true); }
  };

  window.cmsToggleGalleryStatus = async function (id) {
    const item = cmsGallery.find(x => x.id === id);
    if (!item) return;
    const next = (item.status || 'published') === 'published' ? 'draft' : 'published';
    try {
      await api(`/api/admin/gallery/${id}`, {
        method: 'PUT',
        body: JSON.stringify({ status: next })
      });
      toast(next === 'published' ? 'Published to live gallery!' : 'Moved to draft (hidden from live site).');
      loadCmsGallery();
      loadDashboard();
    } catch (err) { toast(err.message, true); }
  };

  window.cmsDeleteGallery = async function (id) {
    if (!confirm('Delete this gallery item permanently (including cloud storage file)?')) return;
    try {
      await api(`/api/admin/gallery/${id}`, { method: 'DELETE' });
      toast('Gallery item deleted.');
      loadCmsGallery();
      loadDashboard();
    } catch (err) { toast(err.message, true); }
  };

  // Single-item Gallery Modal (enhanced with description, status, featured)
  window.cmsOpenAddGallery = function () {
    document.getElementById('gallery-edit-id').value = '';
    document.getElementById('gallery-current-url').value = '';
    document.getElementById('gallery-storage-path').value = '';
    document.getElementById('gallery-modal-title').textContent = 'Upload Photo or Video';
    document.getElementById('modal-gallery-type').value = 'photo';
    document.getElementById('modal-gallery-title').value = '';
    document.getElementById('modal-gallery-category').value = allCategories[0]?.name || 'Weddings';
    document.getElementById('modal-gallery-desc').value = '';
    document.getElementById('modal-gallery-status').value = 'published';
    document.getElementById('modal-gallery-featured').checked = false;
    const f = document.getElementById('modal-gallery-file'); if (f) f.value = '';
    const vf = document.getElementById('modal-gallery-video-file'); if (vf) vf.value = '';
    document.getElementById('modal-gallery-video-url').value = '';
    const ip = document.getElementById('gallery-img-preview'); if (ip) { ip.src = ''; ip.style.display = 'none'; }
    const vp = document.getElementById('gallery-video-preview'); if (vp) { vp.src = ''; vp.style.display = 'none'; }
    const pp = document.getElementById('gallery-upload-placeholder'); if (pp) pp.style.display = 'block';
    const vph = document.getElementById('gallery-video-placeholder'); if (vph) vph.style.display = 'block';
    document.getElementById('gallery-photo-group').style.display = 'block';
    document.getElementById('gallery-video-group').style.display = 'none';
    document.getElementById('gallery-modal').removeAttribute('hidden');
  };

  window.cmsEditGallery = function (id) {
    const item = cmsGallery.find(x => x.id === id);
    if (!item) return;
    document.getElementById('gallery-edit-id').value = item.id;
    document.getElementById('gallery-current-url').value = item.url;
    document.getElementById('gallery-storage-path').value = item.storage_path || '';
    document.getElementById('gallery-modal-title').textContent = 'Edit Gallery Item';
    document.getElementById('modal-gallery-type').value = item.type;
    document.getElementById('modal-gallery-title').value = item.title;
    document.getElementById('modal-gallery-category').value = item.category;
    document.getElementById('modal-gallery-desc').value = item.description || '';
    document.getElementById('modal-gallery-status').value = item.status || 'published';
    document.getElementById('modal-gallery-featured').checked = !!item.is_featured;
    if (item.type === 'photo') {
      document.getElementById('gallery-photo-group').style.display = 'block';
      document.getElementById('gallery-video-group').style.display = 'none';
      const ip = document.getElementById('gallery-img-preview');
      if (ip) { ip.src = item.url; ip.style.display = 'block'; }
      const pp = document.getElementById('gallery-upload-placeholder');
      if (pp) pp.style.display = 'none';
    } else {
      document.getElementById('gallery-photo-group').style.display = 'none';
      document.getElementById('gallery-video-group').style.display = 'block';
      document.getElementById('modal-gallery-video-url').value = item.url;
    }
    document.getElementById('gallery-modal').removeAttribute('hidden');
  };

  // Multi-image bulk uploader
  function initBulkGalleryUpload() {
    const btn = document.getElementById('btn-bulk-gallery');
    const modal = document.getElementById('bulk-gallery-modal');
    const input = document.getElementById('bulk-gallery-files');
    const form = document.getElementById('bulk-gallery-form');
    if (!btn || !modal || !input || !form) return;

    btn.addEventListener('click', () => {
      input.value = '';
      document.getElementById('bulk-gallery-preview').innerHTML = '';
      document.getElementById('bulk-gallery-progress').textContent = '';
      modal.removeAttribute('hidden');
    });

    input.addEventListener('change', () => {
      const box = document.getElementById('bulk-gallery-preview');
      box.innerHTML = '';
      Array.from(input.files).forEach(f => {
        const div = document.createElement('div');
        div.style.cssText = 'position:relative;aspect-ratio:4/3;border:1px solid var(--color-border);border-radius:4px;overflow:hidden;';
        const img = document.createElement('img');
        img.src = URL.createObjectURL(f);
        img.style.cssText = 'width:100%;height:100%;object-fit:cover;';
        div.appendChild(img);
        box.appendChild(div);
      });
    });

    form.addEventListener('submit', async (e) => {
      e.preventDefault();
      const files = Array.from(input.files || []);
      if (!files.length) return toast('Select one or more images first.', true);
      const category = document.getElementById('bulk-gallery-category').value.trim() || 'Weddings';
      const status = document.getElementById('bulk-gallery-status').value || 'published';
      const prog = document.getElementById('bulk-gallery-progress');
      const submitBtn = document.getElementById('bulk-gallery-submit');
      submitBtn.disabled = true;
      let okCount = 0;
      for (let i = 0; i < files.length; i++) {
        const f = files[i];
        prog.textContent = `Uploading ${i + 1} of ${files.length}: ${f.name}...`;
        try {
          const up = await uploadMediaFile(f);
          const title = f.name.replace(/\.[^.]+$/, '').replace(/[_-]+/g, ' ').trim() || 'Event Photo';
          await api('/api/admin/gallery', {
            method: 'POST',
            body: JSON.stringify({
              type: 'photo', url: up.url, storage_path: up.storage_path,
              title, category, status, display_order: cmsGallery.length + i
            })
          });
          okCount++;
        } catch (err) {
          toast(`Failed on ${f.name}: ${err.message}`, true);
        }
      }
      submitBtn.disabled = false;
      prog.textContent = `Uploaded ${okCount} of ${files.length} images.`;
      toast(`${okCount} image(s) added to gallery!`);
      modal.setAttribute('hidden', '');
      loadCmsGallery();
      loadDashboard();
    });
  }

  // ---------------------------------------------------------------------------
  // 4. PORTFOLIO / PROJECTS MANAGER
  // ---------------------------------------------------------------------------
  let allProjects = [];

  async function loadProjects() {
    try {
      const data = await api('/api/admin/projects');
      allProjects = data.items || [];
      renderProjectsTable();
      const c = document.getElementById('counter-projects');
      if (c) c.textContent = allProjects.length;
    } catch (e) { console.error(e); }
  }

  function renderProjectsTable() {
    const tbody = document.getElementById('projects-table-body');
    if (!tbody) return;
    if (!allProjects.length) {
      tbody.innerHTML = '<tr><td colspan="6" style="text-align:center;padding:2rem;color:var(--color-text-muted);">No portfolio projects yet. Click "+ Add Project" to showcase a wedding or event.</td></tr>';
      return;
    }
    tbody.innerHTML = allProjects.map(p => {
      const isPub = p.status === 'published';
      return `
        <tr>
          <td><img src="${esc(p.image || 'assets/gallery/mandap-decor.svg')}" alt="${esc(p.title)}" style="width:56px;height:44px;object-fit:cover;border-radius:4px;border:1px solid var(--color-border);"></td>
          <td><strong style="color:var(--color-gold-light);">${esc(p.title)}</strong><div style="font-size:0.78rem;color:var(--color-text-faint);">${esc(p.event_date || '')}</div></td>
          <td>${esc(p.event_type || '—')}</td>
          <td>${esc(p.location || '—')}</td>
          <td><span class="${isPub ? 'has-image-badge' : 'needs-image-badge'}">${isPub ? 'PUBLISHED' : 'DRAFT'}</span></td>
          <td style="text-align:right;white-space:nowrap;">
            <button type="button" class="btn ${isPub ? 'btn-outline' : 'btn-gold'}" style="padding:0.3rem 0.55rem;font-size:0.78rem;" onclick="cmsToggleProjectStatus(${p.id})">${isPub ? 'Unpublish' : 'Publish'}</button>
            <button type="button" class="btn btn-outline" style="padding:0.3rem 0.55rem;font-size:0.78rem;" onclick="cmsEditProject(${p.id})">Edit</button>
            <button type="button" class="btn btn-danger" style="padding:0.3rem 0.55rem;font-size:0.78rem;" onclick="cmsDeleteProject(${p.id})">Delete</button>
          </td>
        </tr>
      `;
    }).join('');
  }

  window.cmsOpenAddProject = function () {
    document.getElementById('project-edit-id').value = '';
    document.getElementById('project-modal-title').textContent = 'Add Portfolio Project';
    document.getElementById('modal-project-title').value = '';
    document.getElementById('modal-project-type').value = 'Bengali Wedding';
    document.getElementById('modal-project-location').value = 'Kolkata';
    document.getElementById('modal-project-date').value = '';
    document.getElementById('modal-project-desc').value = '';
    document.getElementById('modal-project-image').value = '';
    document.getElementById('modal-project-status').value = 'published';
    document.getElementById('modal-project-file').value = '';
    document.getElementById('project-modal').removeAttribute('hidden');
  };

  window.cmsEditProject = function (id) {
    const p = allProjects.find(x => x.id === id);
    if (!p) return;
    document.getElementById('project-edit-id').value = p.id;
    document.getElementById('project-modal-title').textContent = 'Edit Project: ' + p.title;
    document.getElementById('modal-project-title').value = p.title || '';
    document.getElementById('modal-project-type').value = p.event_type || '';
    document.getElementById('modal-project-location').value = p.location || '';
    document.getElementById('modal-project-date').value = p.event_date || '';
    document.getElementById('modal-project-desc').value = p.description || '';
    document.getElementById('modal-project-image').value = p.image || '';
    document.getElementById('modal-project-status').value = p.status || 'draft';
    document.getElementById('modal-project-file').value = '';
    document.getElementById('project-modal').removeAttribute('hidden');
  };

  window.cmsToggleProjectStatus = async function (id) {
    const p = allProjects.find(x => x.id === id);
    if (!p) return;
    const next = p.status === 'published' ? 'draft' : 'published';
    try {
      await api(`/api/admin/projects/${id}`, { method: 'PUT', body: JSON.stringify({ status: next }) });
      toast(next === 'published' ? 'Project published to live site!' : 'Project unpublished.');
      loadProjects(); loadDashboard();
    } catch (err) { toast(err.message, true); }
  };

  window.cmsDeleteProject = async function (id) {
    if (!confirm('Delete this project?')) return;
    try {
      await api(`/api/admin/projects/${id}`, { method: 'DELETE' });
      toast('Project deleted.');
      loadProjects(); loadDashboard();
    } catch (err) { toast(err.message, true); }
  };

  // ---------------------------------------------------------------------------
  // 5. TESTIMONIALS MANAGER
  // ---------------------------------------------------------------------------
  let allTestimonials = [];

  async function loadTestimonials() {
    try {
      const data = await api('/api/admin/testimonials');
      allTestimonials = data.testimonials || [];
      renderTestimonialsTable();
      const c = document.getElementById('counter-testimonials');
      if (c) c.textContent = allTestimonials.length;
    } catch (e) { console.error(e); }
  }

  function renderTestimonialsTable() {
    const tbody = document.getElementById('testimonials-table-body');
    if (!tbody) return;
    if (!allTestimonials.length) {
      tbody.innerHTML = '<tr><td colspan="6" style="text-align:center;padding:2rem;color:var(--color-text-muted);">No testimonials yet.</td></tr>';
      return;
    }
    tbody.innerHTML = allTestimonials.map(t => {
      const isPub = (t.status || 'published') === 'published';
      const stars = '★'.repeat(Math.max(1, Math.min(5, Number(t.rating) || 5)));
      return `
        <tr>
          <td><strong style="color:var(--color-gold-light);">${esc(t.client_name)}</strong></td>
          <td style="color:var(--color-gold-warm);font-size:0.85rem;">${esc(t.event_type || '—')}</td>
          <td style="color:var(--color-gold);white-space:nowrap;">${stars}</td>
          <td style="font-size:0.85rem;color:var(--color-text-muted);max-width:360px;">${esc(t.review_text)}</td>
          <td><span class="${isPub ? 'has-image-badge' : 'needs-image-badge'}">${isPub ? 'PUBLISHED' : 'DRAFT'}</span></td>
          <td style="text-align:right;white-space:nowrap;">
            <button type="button" class="btn ${isPub ? 'btn-outline' : 'btn-gold'}" style="padding:0.3rem 0.55rem;font-size:0.78rem;" onclick="cmsToggleTestimonialStatus(${t.id})">${isPub ? 'Unpublish' : 'Publish'}</button>
            <button type="button" class="btn btn-outline" style="padding:0.3rem 0.55rem;font-size:0.78rem;" onclick="cmsEditTestimonial(${t.id})">Edit</button>
            <button type="button" class="btn btn-danger" style="padding:0.3rem 0.55rem;font-size:0.78rem;" onclick="cmsDeleteTestimonial(${t.id})">Delete</button>
          </td>
        </tr>
      `;
    }).join('');
  }

  window.cmsOpenAddTestimonial = function () {
    document.getElementById('testimonial-edit-id').value = '';
    document.getElementById('testimonial-modal-title').textContent = 'Add Client Testimonial';
    document.getElementById('modal-testimonial-name').value = '';
    document.getElementById('modal-testimonial-event').value = '';
    document.getElementById('modal-testimonial-rating').value = '5';
    document.getElementById('modal-testimonial-review').value = '';
    document.getElementById('modal-testimonial-status').value = 'published';
    document.getElementById('testimonial-modal').removeAttribute('hidden');
  };

  window.cmsEditTestimonial = function (id) {
    const t = allTestimonials.find(x => x.id === id);
    if (!t) return;
    document.getElementById('testimonial-edit-id').value = t.id;
    document.getElementById('testimonial-modal-title').textContent = 'Edit Testimonial';
    document.getElementById('modal-testimonial-name').value = t.client_name || '';
    document.getElementById('modal-testimonial-event').value = t.event_type || '';
    document.getElementById('modal-testimonial-rating').value = String(t.rating || 5);
    document.getElementById('modal-testimonial-review').value = t.review_text || '';
    document.getElementById('modal-testimonial-status').value = t.status || 'published';
    document.getElementById('testimonial-modal').removeAttribute('hidden');
  };

  window.cmsToggleTestimonialStatus = async function (id) {
    const t = allTestimonials.find(x => x.id === id);
    if (!t) return;
    const next = (t.status || 'published') === 'published' ? 'draft' : 'published';
    try {
      await api(`/api/admin/testimonials/${id}`, { method: 'PUT', body: JSON.stringify({ status: next }) });
      toast(next === 'published' ? 'Testimonial published!' : 'Testimonial unpublished.');
      loadTestimonials(); loadDashboard();
    } catch (err) { toast(err.message, true); }
  };

  window.cmsDeleteTestimonial = async function (id) {
    if (!confirm('Delete this testimonial?')) return;
    try {
      await api(`/api/admin/testimonials/${id}`, { method: 'DELETE' });
      toast('Testimonial deleted.');
      loadTestimonials(); loadDashboard();
    } catch (err) { toast(err.message, true); }
  };

  // ---------------------------------------------------------------------------
  // Wire forms & filters on DOMContentLoaded
  // ---------------------------------------------------------------------------
  document.addEventListener('DOMContentLoaded', () => {
    // Re-wire close buttons for any newly added modals
    document.querySelectorAll('[data-close]').forEach(btn => {
      btn.addEventListener('click', () => {
        const m = document.getElementById(btn.dataset.close);
        if (m) m.setAttribute('hidden', '');
      });
    });

    // Gallery filters
    ['filter-gallery-type', 'filter-gallery-category', 'filter-gallery-status'].forEach(id => {
      const el = document.getElementById(id);
      if (el) el.addEventListener('change', renderCmsGallery);
    });

    // Replace gallery add button & form submit handler cleanly
    const addGalBtn = document.getElementById('btn-add-gallery');
    if (addGalBtn) {
      const freshBtn = addGalBtn.cloneNode(true);
      addGalBtn.parentNode.replaceChild(freshBtn, addGalBtn);
      freshBtn.addEventListener('click', window.cmsOpenAddGallery);
    }

    const galForm = document.getElementById('gallery-form');
    if (galForm) {
      const freshForm = galForm.cloneNode(true);
      galForm.parentNode.replaceChild(freshForm, galForm);

      let videoMode = 'file';
      const bFile = document.getElementById('btn-video-mode-file');
      const bUrl = document.getElementById('btn-video-mode-url');
      if (bFile && bUrl) {
        bFile.addEventListener('click', () => {
          videoMode = 'file'; bFile.className = 'btn btn-gold'; bUrl.className = 'btn btn-outline';
          document.getElementById('video-file-subgroup').style.display = 'block';
          document.getElementById('video-url-subgroup').style.display = 'none';
        });
        bUrl.addEventListener('click', () => {
          videoMode = 'url'; bUrl.className = 'btn btn-gold'; bFile.className = 'btn btn-outline';
          document.getElementById('video-file-subgroup').style.display = 'none';
          document.getElementById('video-url-subgroup').style.display = 'block';
        });
      }
      const typeSel = document.getElementById('modal-gallery-type');
      if (typeSel) {
        typeSel.addEventListener('change', () => {
          const isP = typeSel.value === 'photo';
          document.getElementById('gallery-photo-group').style.display = isP ? 'block' : 'none';
          document.getElementById('gallery-video-group').style.display = isP ? 'none' : 'block';
        });
      }
      const photoInp = document.getElementById('modal-gallery-file');
      if (photoInp) {
        photoInp.addEventListener('change', () => {
          const f = photoInp.files[0]; if (!f) return;
          const ip = document.getElementById('gallery-img-preview');
          if (ip) { ip.src = URL.createObjectURL(f); ip.style.display = 'block'; }
          const ph = document.getElementById('gallery-upload-placeholder');
          if (ph) ph.style.display = 'none';
          const lbl = document.getElementById('gallery-file-name');
          if (lbl) lbl.textContent = 'Selected: ' + f.name;
        });
      }
      const vidInp = document.getElementById('modal-gallery-video-file');
      if (vidInp) {
        vidInp.addEventListener('change', () => {
          const f = vidInp.files[0]; if (!f) return;
          const vp = document.getElementById('gallery-video-preview');
          if (vp) { vp.src = URL.createObjectURL(f); vp.style.display = 'block'; }
          const ph = document.getElementById('gallery-video-placeholder');
          if (ph) ph.style.display = 'none';
          const lbl = document.getElementById('gallery-video-file-name');
          if (lbl) lbl.textContent = 'Selected: ' + f.name;
        });
      }

      freshForm.addEventListener('submit', async (e) => {
        e.preventDefault();
        const saveBtn = document.getElementById('gallery-save-btn');
        const editId = document.getElementById('gallery-edit-id').value;
        const mediaType = document.getElementById('modal-gallery-type').value;
        let finalUrl = document.getElementById('gallery-current-url').value;
        let storagePath = document.getElementById('gallery-storage-path').value;

        try {
          if (saveBtn) { saveBtn.disabled = true; saveBtn.textContent = 'Uploading...'; }
          if (mediaType === 'photo' && photoInp && photoInp.files.length > 0) {
            const up = await uploadMediaFile(photoInp.files[0]);
            finalUrl = up.url; storagePath = up.storage_path;
          } else if (mediaType === 'video') {
            if (videoMode === 'file' && vidInp && vidInp.files.length > 0) {
              const up = await uploadMediaFile(vidInp.files[0]);
              finalUrl = up.url; storagePath = up.storage_path;
            } else if (videoMode === 'url') {
              finalUrl = document.getElementById('modal-gallery-video-url').value.trim();
            }
          }
          if (!finalUrl) throw new Error('Please choose a file or enter a media URL.');

          const payload = {
            type: mediaType,
            title: document.getElementById('modal-gallery-title').value.trim(),
            category: document.getElementById('modal-gallery-category').value.trim() || 'Weddings',
            description: document.getElementById('modal-gallery-desc').value.trim(),
            status: document.getElementById('modal-gallery-status').value,
            is_featured: document.getElementById('modal-gallery-featured').checked ? 1 : 0,
            url: finalUrl,
            storage_path: storagePath,
          };
          if (editId) {
            await api(`/api/admin/gallery/${editId}`, { method: 'PUT', body: JSON.stringify(payload) });
          } else {
            payload.display_order = cmsGallery.length;
            await api('/api/admin/gallery', { method: 'POST', body: JSON.stringify(payload) });
          }
          toast(editId ? 'Gallery item updated!' : 'Gallery item saved!');
          document.getElementById('gallery-modal').setAttribute('hidden', '');
          loadCmsGallery();
          loadDashboard();
        } catch (err) {
          toast(err.message, true);
        } finally {
          if (saveBtn) { saveBtn.disabled = false; saveBtn.textContent = 'Save Media'; }
        }
      });
    }

    initBulkGalleryUpload();

    // Project form submit
    const projForm = document.getElementById('project-form');
    if (projForm) {
      projForm.addEventListener('submit', async (e) => {
        e.preventDefault();
        const btn = document.getElementById('project-save-btn');
        const editId = document.getElementById('project-edit-id').value;
        const fileInp = document.getElementById('modal-project-file');
        let image = document.getElementById('modal-project-image').value.trim();
        try {
          if (btn) { btn.disabled = true; btn.textContent = 'Saving...'; }
          if (fileInp && fileInp.files.length > 0) {
            const up = await uploadMediaFile(fileInp.files[0]);
            image = up.url;
          }
          const payload = {
            title: document.getElementById('modal-project-title').value.trim(),
            event_type: document.getElementById('modal-project-type').value.trim(),
            location: document.getElementById('modal-project-location').value.trim(),
            event_date: document.getElementById('modal-project-date').value.trim(),
            description: document.getElementById('modal-project-desc').value.trim(),
            image,
            status: document.getElementById('modal-project-status').value,
          };
          if (editId) {
            await api(`/api/admin/projects/${editId}`, { method: 'PUT', body: JSON.stringify(payload) });
          } else {
            await api('/api/admin/projects', { method: 'POST', body: JSON.stringify(payload) });
          }
          toast(editId ? 'Project updated!' : 'Project created!');
          document.getElementById('project-modal').setAttribute('hidden', '');
          loadProjects(); loadDashboard();
        } catch (err) { toast(err.message, true); }
        finally { if (btn) { btn.disabled = false; btn.textContent = 'Save Project'; } }
      });
    }

    // Testimonial form submit
    const testiForm = document.getElementById('testimonial-form');
    if (testiForm) {
      testiForm.addEventListener('submit', async (e) => {
        e.preventDefault();
        const btn = document.getElementById('testimonial-save-btn');
        const editId = document.getElementById('testimonial-edit-id').value;
        const payload = {
          client_name: document.getElementById('modal-testimonial-name').value.trim(),
          event_type: document.getElementById('modal-testimonial-event').value.trim(),
          rating: Number(document.getElementById('modal-testimonial-rating').value || 5),
          review_text: document.getElementById('modal-testimonial-review').value.trim(),
          status: document.getElementById('modal-testimonial-status').value,
        };
        try {
          if (btn) { btn.disabled = true; btn.textContent = 'Saving...'; }
          if (editId) {
            await api(`/api/admin/testimonials/${editId}`, { method: 'PUT', body: JSON.stringify(payload) });
          } else {
            await api('/api/admin/testimonials', { method: 'POST', body: JSON.stringify(payload) });
          }
          toast(editId ? 'Testimonial updated!' : 'Testimonial added!');
          document.getElementById('testimonial-modal').setAttribute('hidden', '');
          loadTestimonials(); loadDashboard();
        } catch (err) { toast(err.message, true); }
        finally { if (btn) { btn.disabled = false; btn.textContent = 'Save Testimonial'; } }
      });
    }

    // FAQs Manager
    let allFaqs = [];
    async function loadFaqs() {
      try {
        const data = await api('/api/admin/faqs');
        allFaqs = data.items || [];
        const cnt = document.getElementById('counter-faqs');
        if (cnt) cnt.textContent = allFaqs.length;
        const tbody = document.getElementById('faqs-table-body');
        if (!tbody) return;
        if (!allFaqs.length) {
          tbody.innerHTML = '<tr><td colspan="5" style="text-align:center;padding:2rem;color:var(--color-text-faint);">No custom FAQs added yet.</td></tr>';
          return;
        }
        tbody.innerHTML = allFaqs.map(f => `
          <tr>
            <td><span class="has-image-badge">${esc(f.category || 'general')}</span></td>
            <td style="color:var(--color-gold-light);font-weight:600;">${esc(f.question)}</td>
            <td style="font-size:0.84rem;color:var(--color-text-muted);max-width:360px;">${esc(f.answer)}</td>
            <td>${f.status === 'draft' ? '<span class="needs-image-badge">DRAFT</span>' : '<span class="has-image-badge">PUBLISHED</span>'}</td>
            <td style="text-align:right;white-space:nowrap;">
              <button type="button" class="btn btn-outline" style="padding:0.25rem 0.5rem;font-size:0.75rem;" onclick="cmsEditFaq(${f.id})">Edit</button>
              <button type="button" class="btn btn-danger" style="padding:0.25rem 0.5rem;font-size:0.75rem;" onclick="cmsDeleteFaq(${f.id})">Delete</button>
            </td>
          </tr>
        `).join('');
      } catch (e) {}
    }
    window.cmsEditFaq = function (id) {
      const f = allFaqs.find(x => x.id === id);
      if (!f) return;
      document.getElementById('faq-edit-id').value = f.id;
      document.getElementById('faq-modal-title').textContent = 'Edit FAQ';
      document.getElementById('modal-faq-category').value = f.category || 'general';
      document.getElementById('modal-faq-status').value = f.status || 'published';
      document.getElementById('modal-faq-question').value = f.question || '';
      document.getElementById('modal-faq-answer').value = f.answer || '';
      document.getElementById('faq-modal').removeAttribute('hidden');
    };
    window.cmsDeleteFaq = async function (id) {
      if (!confirm('Delete this FAQ?')) return;
      try {
        await api(`/api/admin/faqs/${id}`, { method: 'DELETE' });
        toast('FAQ deleted.');
        loadFaqs();
      } catch (err) { toast(err.message, true); }
    };
    const addFaqBtn = document.getElementById('btn-add-faq');
    if (addFaqBtn) {
      addFaqBtn.addEventListener('click', () => {
        document.getElementById('faq-edit-id').value = '';
        document.getElementById('faq-modal-title').textContent = 'Add FAQ';
        document.getElementById('faq-form').reset();
        document.getElementById('modal-faq-category').value = 'general';
        document.getElementById('faq-modal').removeAttribute('hidden');
      });
    }
    const faqForm = document.getElementById('faq-form');
    if (faqForm) {
      faqForm.addEventListener('submit', async (e) => {
        e.preventDefault();
        const editId = document.getElementById('faq-edit-id').value;
        const payload = {
          category: document.getElementById('modal-faq-category').value.trim() || 'general',
          status: document.getElementById('modal-faq-status').value,
          question: document.getElementById('modal-faq-question').value.trim(),
          answer: document.getElementById('modal-faq-answer').value.trim(),
        };
        try {
          if (editId) {
            await api(`/api/admin/faqs/${editId}`, { method: 'PUT', body: JSON.stringify(payload) });
          } else {
            await api('/api/admin/faqs', { method: 'POST', body: JSON.stringify(payload) });
          }
          toast(editId ? 'FAQ updated!' : 'FAQ added!');
          document.getElementById('faq-modal').setAttribute('hidden', '');
          loadFaqs();
        } catch (err) { toast(err.message, true); }
      });
    }

    // Initial load of all CMS modules
    loadDashboard();
    loadContent();
    loadGalleryCategories();
    loadCmsGallery();
    loadProjects();
    loadTestimonials();
    loadFaqs();
  });
})();
