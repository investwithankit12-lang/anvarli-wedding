/**
 * ANVARLI EVENT MANAGERS — Main Script
 * Production Vanilla JavaScript
 *
 * Handles:
 * 1. Apple-style hero scroll-scrub frame canvas animation
 * 2. Dynamic frame loading & devicePixelRatio cover-rendering
 * 3. prefers-reduced-motion detection and graceful fallback
 * 4. Header background swap on scroll
 * 5. Single-trigger IntersectionObserver scroll reveals
 * 6. Gallery lightbox modal with keyboard trap & ESC support
 * 7. Enquiry form validation & confirmation state (with backend hook comments)
 * 8. Mobile navigation drawer toggle
 */

(function () {
  'use strict';

  // --------------------------------------------------------------------------
  // Configuration & DOM Element References
  // --------------------------------------------------------------------------
  const heroSection = document.getElementById('hero');
  const heroCanvas = document.getElementById('hero-canvas');
  const heroLoader = document.getElementById('hero-loader');
  const loaderBarFill = document.getElementById('loader-bar-fill');
  const heroStaticImg = document.getElementById('hero-reduced-motion-img');
  const siteHeader = document.getElementById('site-header');
  const mobileToggle = document.getElementById('mobile-menu-toggle');
  const siteNav = document.getElementById('site-nav');
  const enquiryForm = document.getElementById('enquiry-form');
  const formConfirmation = document.getElementById('form-confirmation');
  const resetFormBtn = document.getElementById('reset-form-btn');
  const lightboxModal = document.getElementById('lightbox-modal');
  const lightboxBackdrop = document.getElementById('lightbox-backdrop');
  const lightboxClose = document.getElementById('lightbox-close');
  const lightboxImage = document.getElementById('lightbox-image');
  const lightboxCaption = document.getElementById('lightbox-caption');

  // Frame assets configuration
  // Total frames: Counted 40 files in assets/frames/garland-exchange/ (ezgif-frame-001.jpg to ezgif-frame-040.jpg)
  const frameFolder = (heroSection && heroSection.dataset.frameFolder) || 'assets/frames/garland-exchange/';
  const framePrefix = (heroSection && heroSection.dataset.framePrefix) || 'ezgif-frame-';
  const frameExt = (heroSection && heroSection.dataset.frameExtension) || '.jpg';
  const totalFrames = parseInt((heroSection && heroSection.dataset.totalFrames) || '40', 10);

  // Scroll distance per frame (~15–20px per frame as requested in the brief)
  const SCROLL_PIXELS_PER_FRAME = 18;

  // Reduced motion media query
  const reducedMotionQuery = window.matchMedia('(prefers-reduced-motion: reduce)');

  // --------------------------------------------------------------------------
  // 1. Hero Scroll-Scrub Controller
  // --------------------------------------------------------------------------
  class HeroScrollScrub {
    constructor() {
      this.frames = [];
      this.loadedCount = 0;
      this.currentFrameIndex = 0;
      this.isReady = false;
      this.ticking = false;
      this.ctx = heroCanvas ? heroCanvas.getContext('2d') : null;
      this.canvasWidth = 0;
      this.canvasHeight = 0;
      this.dpr = window.devicePixelRatio || 1;

      this.init();
    }

    init() {
      if (!heroSection || !heroCanvas || !this.ctx) return;

      // Check if user prefers reduced motion
      if (reducedMotionQuery.matches) {
        this.handleReducedMotion();
        return;
      }

      // Dynamically size hero section to provide scroll distance proportional to frame count
      this.updateHeroHeight();

      // Setup initial canvas resolution with crisp high-DPI supersampling
      this.dpr = Math.min(Math.max(window.devicePixelRatio || 1, 2), 3);
      this.resizeCanvas();

      // Preload all frames into array of Image objects
      this.preloadFrames();

      // Listen for window resize
      window.addEventListener('resize', () => {
        this.dpr = Math.min(Math.max(window.devicePixelRatio || 1, 2), 3);
        this.updateHeroHeight();
        this.resizeCanvas();
        this.renderCurrentFrame();
      }, { passive: true });

      // Listen for reduced motion changes dynamically
      reducedMotionQuery.addEventListener('change', (e) => {
        if (e.matches) {
          this.handleReducedMotion();
        } else {
          location.reload();
        }
      });
    }

    handleReducedMotion() {
      // Respect prefers-reduced-motion:
      // Skip scroll-pinning and frame-by-frame logic entirely.
      // Show final frame statically at normal height.
      if (heroCanvas) heroCanvas.style.display = 'none';
      if (heroLoader) heroLoader.classList.add('hidden');
      if (heroStaticImg) {
        heroStaticImg.style.display = 'block';
        heroStaticImg.src = this.getFramePath(totalFrames - 1);
      }
      if (heroSection) {
        heroSection.style.height = 'auto';
        heroSection.style.minHeight = '85vh';
      }
    }

    getFramePath(index) {
      // Indices 0 to totalFrames - 1 map to 001 to 040
      const frameNum = String(index + 1).padStart(3, '0');
      return `${frameFolder}${framePrefix}${frameNum}${frameExt}`;
    }

    updateHeroHeight() {
      // Total scrollable distance within hero = totalFrames * SCROLL_PIXELS_PER_FRAME
      // Hero total height = viewport height + totalScrollDistance
      const scrollDistance = totalFrames * SCROLL_PIXELS_PER_FRAME;
      heroSection.style.height = `${window.innerHeight + scrollDistance}px`;
    }

    resizeCanvas() {
      const rect = heroCanvas.getBoundingClientRect();
      const width = rect.width || window.innerWidth;
      const height = rect.height || window.innerHeight;

      this.canvasWidth = Math.floor(width * this.dpr);
      this.canvasHeight = Math.floor(height * this.dpr);

      heroCanvas.width = this.canvasWidth;
      heroCanvas.height = this.canvasHeight;

      if (this.ctx) {
        this.ctx.imageSmoothingEnabled = true;
        this.ctx.imageSmoothingQuality = 'high';
      }
    }

    preloadFrames() {
      let loaded = 0;
      const total = totalFrames;

      for (let i = 0; i < total; i++) {
        const img = new Image();
        const src = this.getFramePath(i);

        img.onload = () => {
          loaded++;
          this.updateLoaderProgress(loaded, total);
          if (loaded === 1 && !this.isReady) {
            // Draw frame 0 immediately so user doesn't see a blank screen
            this.drawFrame(0);
          }
          if (loaded >= total) {
            this.onAllFramesLoaded();
          }
        };

        img.onerror = () => {
          console.warn(`[HeroScrollScrub] Could not load frame at ${src}`);
          loaded++;
          this.updateLoaderProgress(loaded, total);
          if (loaded >= total) {
            this.onAllFramesLoaded();
          }
        };

        img.src = src;
        this.frames[i] = img;
      }

      // Safety timeout: ensure loader vanishes even on slow networks after 6s
      setTimeout(() => {
        if (!this.isReady) {
          this.onAllFramesLoaded();
        }
      }, 6000);
    }

    updateLoaderProgress(loaded, total) {
      const percent = Math.min(100, Math.round((loaded / total) * 100));
      if (loaderBarFill) {
        loaderBarFill.style.width = `${percent}%`;
      }
    }

    onAllFramesLoaded() {
      this.isReady = true;
      if (heroLoader) {
        heroLoader.classList.add('hidden');
      }

      // Render the initial frame cleanly
      this.renderCurrentFrame();

      // Bind scroll listener with requestAnimationFrame throttling
      window.addEventListener('scroll', () => this.onScroll(), { passive: true });

      // Run one initial computation in case user reloaded midway down
      this.onScroll();
    }

    onScroll() {
      if (!this.isReady || this.ticking) return;

      this.ticking = true;
      requestAnimationFrame(() => {
        this.computeFrameFromScroll();
        this.ticking = false;
      });
    }

    computeFrameFromScroll() {
      const heroRect = heroSection.getBoundingClientRect();
      const heroHeight = heroSection.offsetHeight;
      const viewportHeight = window.innerHeight;
      const scrollableDistance = heroHeight - viewportHeight;

      if (scrollableDistance <= 0) return;

      // Progress is distance scrolled inside hero divided by total scrollable distance
      const scrolled = -heroRect.top;
      const rawProgress = scrolled / scrollableDistance;
      const progress = Math.max(0, Math.min(1, rawProgress));

      // Map progress (0–1) to frame index (0 to totalFrames - 1)
      const frameIndex = Math.min(totalFrames - 1, Math.floor(progress * totalFrames));

      if (frameIndex !== this.currentFrameIndex) {
        this.currentFrameIndex = frameIndex;
        this.drawFrame(frameIndex);
      }
    }

    renderCurrentFrame() {
      this.drawFrame(this.currentFrameIndex);
    }

    drawFrame(index) {
      const img = this.frames[index];
      if (!img || !img.complete || img.naturalWidth === 0) return;

      const cw = this.canvasWidth;
      const ch = this.canvasHeight;
      const iw = img.naturalWidth;
      const ih = img.naturalHeight;

      // Compute "cover" sizing: scale to fill canvas without distorting aspect ratio, center-cropped
      const scale = Math.max(cw / iw, ch / ih);
      const renderW = Math.round(iw * scale);
      const renderH = Math.round(ih * scale);
      const offsetX = Math.round((cw - renderW) / 2);
      const offsetY = Math.round((ch - renderH) / 2);

      this.ctx.imageSmoothingEnabled = true;
      this.ctx.imageSmoothingQuality = 'high';
      this.ctx.clearRect(0, 0, cw, ch);
      this.ctx.drawImage(img, offsetX, offsetY, renderW, renderH);
    }
  }

  // --------------------------------------------------------------------------
  // 2. Header Scroll State Controller
  // --------------------------------------------------------------------------
  function initHeaderScrollState() {
    if (!siteHeader) return;

    let ticking = false;
    const scrollThreshold = 80;

    const checkHeaderScroll = () => {
      const scrollY = window.pageYOffset || document.documentElement.scrollTop;
      if (scrollY > scrollThreshold) {
        siteHeader.classList.add('scrolled');
      } else {
        siteHeader.classList.remove('scrolled');
      }
      ticking = false;
    };

    window.addEventListener('scroll', () => {
      if (!ticking) {
        ticking = true;
        requestAnimationFrame(checkHeaderScroll);
      }
    }, { passive: true });

    checkHeaderScroll();
  }

  // --------------------------------------------------------------------------
  // 3. IntersectionObserver Single-Trigger Scroll Reveals
  // --------------------------------------------------------------------------
  function initScrollReveals() {
    const revealElements = document.querySelectorAll('.reveal-on-scroll');
    if (!revealElements.length) return;

    if (!('IntersectionObserver' in window) || reducedMotionQuery.matches) {
      revealElements.forEach(el => el.classList.add('revealed'));
      return;
    }

    const observer = new IntersectionObserver((entries, obs) => {
      entries.forEach(entry => {
        if (entry.isIntersecting) {
          entry.target.classList.add('revealed');
          // Disconnect observation so animation never re-triggers on scroll-back
          obs.unobserve(entry.target);
        }
      });
    }, {
      root: null,
      threshold: 0.12,
      rootMargin: '0px 0px -40px 0px'
    });

    revealElements.forEach(el => observer.observe(el));
  }

  // --------------------------------------------------------------------------
  // 4. Mobile Navigation Drawer Controller
  // --------------------------------------------------------------------------
  function initMobileNav() {
    if (!mobileToggle || !siteNav) return;

    const toggleMenu = () => {
      const isOpen = siteNav.classList.contains('open');
      if (isOpen) {
        closeMenu();
      } else {
        openMenu();
      }
    };

    const openMenu = () => {
      siteNav.classList.add('open');
      mobileToggle.classList.add('active');
      mobileToggle.setAttribute('aria-expanded', 'true');
      document.body.style.overflow = 'hidden';
    };

    const closeMenu = () => {
      siteNav.classList.remove('open');
      mobileToggle.classList.remove('active');
      mobileToggle.setAttribute('aria-expanded', 'false');
      document.body.style.overflow = '';
    };

    mobileToggle.addEventListener('click', toggleMenu);

    // Close mobile nav when clicking any nav anchor
    const navLinks = siteNav.querySelectorAll('a');
    navLinks.forEach(link => {
      link.addEventListener('click', () => {
        if (siteNav.classList.contains('open')) {
          closeMenu();
        }
      });
    });

    // Close on Escape key
    window.addEventListener('keydown', (e) => {
      if (e.key === 'Escape' && siteNav.classList.contains('open')) {
        closeMenu();
        mobileToggle.focus();
      }
    });
  }

  // --------------------------------------------------------------------------
  // 5. Gallery Lightbox Controller
  // --------------------------------------------------------------------------
  function initGalleryLightbox() {
    const galleryCards = document.querySelectorAll('.gallery-card');
    if (!galleryCards.length || !lightboxModal) return;

    let previousActiveElement = null;

    const openLightbox = (card) => {
      previousActiveElement = document.activeElement;
      const isVideo = card.dataset.type === 'video';
      const directUrl = card.dataset.url;
      const img = card.querySelector('.gallery-img, video');
      const title = card.querySelector('.gallery-item-title');
      const location = card.querySelector('.gallery-item-location');

      const body = lightboxModal.querySelector('.lightbox-body');
      const existingVideo = body ? body.querySelector('.lightbox-video') : null;
      if (existingVideo) existingVideo.remove();

      const embedYt = isVideo && directUrl ? (directUrl.match(/(?:youtube\.com\/(?:watch\?v=|embed\/|shorts\/)|youtu\.be\/)([\w-]{6,})/) || [])[1] : null;
      const embedVm = isVideo && directUrl ? (directUrl.match(/vimeo\.com\/(?:video\/)?(\d+)/) || [])[1] : null;
      if (embedYt || embedVm) {
        lightboxImage.style.display = 'none';
        const frame = document.createElement('iframe');
        frame.className = 'lightbox-video';
        frame.src = embedYt ? `https://www.youtube-nocookie.com/embed/${embedYt}?autoplay=1&rel=0` : `https://player.vimeo.com/video/${embedVm}?autoplay=1`;
        frame.allow = 'autoplay; encrypted-media; picture-in-picture; fullscreen';
        frame.setAttribute('allowfullscreen', '');
        frame.style.cssText = 'width:min(90vw,1100px);aspect-ratio:16/9;border:0;border-radius:8px;box-shadow:0 8px 30px rgba(0,0,0,0.8);';
        body.insertBefore(frame, lightboxCaption);
      } else if (isVideo && directUrl) {
        lightboxImage.style.display = 'none';
        const vid = document.createElement('video');
        vid.className = 'lightbox-video';
        vid.src = directUrl;
        vid.controls = true;
        vid.autoplay = true;
        vid.style.maxWidth = '100%';
        vid.style.maxHeight = '75vh';
        vid.style.borderRadius = '8px';
        vid.style.boxShadow = '0 8px 30px rgba(0,0,0,0.8)';
        body.insertBefore(vid, lightboxCaption);
      } else {
        lightboxImage.style.display = 'block';
        if (img) {
          lightboxImage.src = directUrl || img.src;
          lightboxImage.alt = (img.tagName === 'IMG' ? img.alt : (title ? title.textContent : ''));
        }
      }

      lightboxCaption.textContent = `${title ? title.textContent : ''} • ${location ? location.textContent : ''}`;

      lightboxModal.removeAttribute('hidden');
      document.body.style.overflow = 'hidden';

      // Focus close button for accessibility
      if (lightboxClose) lightboxClose.focus();
    };

    const closeLightbox = () => {
      lightboxModal.setAttribute('hidden', '');
      document.body.style.overflow = '';
      lightboxImage.src = '';
      const body = lightboxModal.querySelector('.lightbox-body');
      const existingVideo = body ? body.querySelector('.lightbox-video') : null;
      if (existingVideo) {
        if (existingVideo.pause) existingVideo.pause();
        existingVideo.remove();
      }

      if (previousActiveElement && typeof previousActiveElement.focus === 'function') {
        previousActiveElement.focus();
      }
    };

    galleryCards.forEach(card => {
      card.addEventListener('click', () => openLightbox(card));
    });

    if (lightboxClose) {
      lightboxClose.addEventListener('click', closeLightbox);
    }

    if (lightboxBackdrop) {
      lightboxBackdrop.addEventListener('click', closeLightbox);
    }

    window.addEventListener('keydown', (e) => {
      if (e.key === 'Escape' && !lightboxModal.hasAttribute('hidden')) {
        closeLightbox();
      }
    });
  }

  // --------------------------------------------------------------------------
  // 6. Enquiry Form Submission & Confirmation Controller
  // --------------------------------------------------------------------------
  function initEnquiryForm() {
    const form = document.getElementById('enquiry-form');
    const confirmation = document.getElementById('form-confirmation');
    const resetBtn = document.getElementById('reset-form-btn');
    if (!form || !confirmation) return;

    form.addEventListener('submit', (e) => {
      e.preventDefault();

      let isValid = true;

      // Inputs
      const nameInput = document.getElementById('client-name');
      const phoneInput = document.getElementById('client-phone');
      const addressInput = document.getElementById('client-address');
      const eventTypeSelect = document.getElementById('event-type');
      const dateInput = document.getElementById('event-date');
      const messageInput = document.getElementById('event-message');
      const submitBtn = document.getElementById('submit-enquiry-btn');

      // Clear previous error states
      form.querySelectorAll('.form-group').forEach(fg => fg.classList.remove('has-error'));

      // Validate Full Name
      const nameVal = nameInput ? nameInput.value.trim() : '';
      if (!nameVal) {
        isValid = false;
        if (nameInput) nameInput.closest('.form-group').classList.add('has-error');
      }

      // Validate Phone (at least 7 characters, valid characters)
      const phoneVal = phoneInput ? phoneInput.value.trim() : '';
      const phoneRegex = /^[+]?[(]?[0-9]{1,4}[)]?[-\s./0-9]{6,15}$/;
      if (!phoneVal || !phoneRegex.test(phoneVal)) {
        isValid = false;
        if (phoneInput) phoneInput.closest('.form-group').classList.add('has-error');
      }

      // Validate Address / Location
      const addressVal = addressInput ? addressInput.value.trim() : '';
      if (!addressVal) {
        isValid = false;
        if (addressInput) addressInput.closest('.form-group').classList.add('has-error');
      }

      // Validate Event Type
      const eventTypeVal = eventTypeSelect ? eventTypeSelect.value : '';
      if (!eventTypeVal) {
        isValid = false;
        if (eventTypeSelect) eventTypeSelect.closest('.form-group').classList.add('has-error');
      }

      if (!isValid) {
        const firstError = form.querySelector('.form-group.has-error input, .form-group.has-error select');
        if (firstError) firstError.focus();
        return;
      }

      const enquiryData = {
        name: nameVal,
        phone: phoneVal,
        address: addressVal,
        eventType: eventTypeVal,
        preferredDate: (dateInput && dateInput.value) ? dateInput.value : 'To be discussed',
        message: (messageInput && messageInput.value.trim()) ? messageInput.value.trim() : ''
      };

      // Owner WhatsApp details (+91 6297194589)
      const ownerPhone = '916297194589';
      const lines = [
        '✨ *NEW EVENT ENQUIRY — OCCASIOS* ✨',
        '',
        `👤 *Client Name:* ${enquiryData.name}`,
        `📞 *Contact Phone:* ${enquiryData.phone}`,
        `🎉 *Occasion / Event:* ${enquiryData.eventType}`,
        `📅 *Preferred Date:* ${enquiryData.preferredDate}`,
        `📍 *Location / Address:* ${enquiryData.address}`
      ];
      if (enquiryData.message) {
        lines.push(`📝 *Special Requirements:* ${enquiryData.message}`);
      }
      lines.push('');
      lines.push('_Sent via Occasios Website Enquiry Form_');

      const whatsappText = lines.join('\n');
      const whatsappUrl = `https://api.whatsapp.com/send?phone=${ownerPhone}&text=${encodeURIComponent(whatsappText)}`;

      // Save to background database & localStorage immediately (non-blocking)
      try {
        localStorage.setItem('occasios_last_enquiry', JSON.stringify({
          ...enquiryData,
          submittedAt: new Date().toISOString()
        }));
      } catch (err) {}

      try {
        if (window.fetch) {
          fetch('/api/enquiries', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(enquiryData),
            keepalive: true
          }).catch(() => {});
        }
      } catch (err) {}

      // Update submit button state
      if (submitBtn) {
        submitBtn.disabled = true;
        submitBtn.textContent = 'Redirecting to WhatsApp...';
      }

      // Present inline confirmation state to the user
      form.style.display = 'none';
      confirmation.removeAttribute('hidden');

      const confirmationText = document.getElementById('confirmation-text');
      if (confirmationText) {
        confirmationText.innerHTML = `Thank you, <strong>${enquiryData.name}</strong>! Your enquiry for a <strong>${enquiryData.eventType}</strong> celebration in <strong>${enquiryData.address}</strong> has been received.<br><br>Opening WhatsApp to connect you directly with our lead planner... If it didn't open automatically, tap the button below:`;
      }

      // Add prominent WhatsApp button in confirmation card if not already created
      let waRedirectBtn = document.getElementById('whatsapp-redirect-btn');
      if (!waRedirectBtn) {
        waRedirectBtn = document.createElement('a');
        waRedirectBtn.id = 'whatsapp-redirect-btn';
        waRedirectBtn.className = 'btn btn-whatsapp';
        waRedirectBtn.style.marginTop = '1.25rem';
        waRedirectBtn.style.marginBottom = '1.25rem';
        waRedirectBtn.style.display = 'inline-flex';
        waRedirectBtn.style.alignItems = 'center';
        waRedirectBtn.style.justifyContent = 'center';
        waRedirectBtn.style.gap = '0.6rem';
        waRedirectBtn.style.padding = '0.9rem 1.75rem';
        waRedirectBtn.style.fontSize = '1.05rem';
        waRedirectBtn.style.fontWeight = '600';
        waRedirectBtn.target = '_blank';
        waRedirectBtn.rel = 'noopener noreferrer';
        waRedirectBtn.innerHTML = `
          <svg class="icon-whatsapp" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="22" height="22" fill="currentColor">
            <path d="M12.04 2c-5.52 0-10 4.48-10 10 0 1.77.46 3.48 1.34 5L2 22l5.18-1.36c1.47.8 3.12 1.24 4.86 1.24 5.52 0 10-4.48 10-10s-4.48-10-10-10zm0 18.25c-1.54 0-3.05-.41-4.38-1.2l-.31-.19-3.25.85.87-3.17-.21-.33c-.87-1.39-1.33-3-1.33-4.66 0-4.73 3.84-8.57 8.58-8.57 4.74 0 8.58 3.84 8.58 8.57 0 4.73-3.84 8.57-8.58 8.57zm4.7-6.42c-.26-.13-1.53-.76-1.77-.85-.24-.09-.41-.13-.58.13s-.67.85-.82 1.02c-.15.18-.3.2-.56.07-.26-.13-1.09-.4-2.08-1.28-.77-.69-1.29-1.54-1.44-1.8-.15-.26-.02-.4.11-.53.12-.12.26-.3.39-.45.13-.15.17-.26.26-.43.09-.17.04-.32-.02-.45s-.58-1.4-8-.1.92-.38-.22-.38-.47 0-.72.08-.25.07-.38.22c-.13.15-.5 4.87.5 5.92 1 1.06 2.37 1.83 3.52 2.15.77.22 1.38.24 1.89.16.57-.08 1.53-.63 1.74-1.24.21-.61.21-1.13.15-1.24-.06-.11-.23-.17-.49-.3z"/>
          </svg>
          <span>Tap Here to Open WhatsApp Directly</span>
        `;
        if (confirmationText && confirmationText.parentNode && resetBtn) {
          confirmationText.parentNode.insertBefore(waRedirectBtn, resetBtn);
        }
      }
      waRedirectBtn.href = whatsappUrl;

      // Focus confirmation card for screen readers
      confirmation.focus();

      // Open WhatsApp in a NEW tab/window so the website never gets closed or navigated away
      try {
        const waPopup = window.open(whatsappUrl, '_blank', 'noopener,noreferrer');
        if (!waPopup || waPopup.closed || typeof waPopup.closed === 'undefined') {
          // If popup is blocked by browser policy, clicking the styled button works immediately
          console.info('[Occasios] Popup blocked; fallback button ready.');
        }
      } catch (err) {
        console.warn('[Occasios] Could not open new window automatically:', err);
      }
    });

    if (resetBtn) {
      resetBtn.addEventListener('click', () => {
        form.reset();
        form.style.display = 'flex';
        confirmation.setAttribute('hidden', '');
        const submitBtn = document.getElementById('submit-enquiry-btn');
        if (submitBtn) {
          submitBtn.disabled = false;
          submitBtn.textContent = 'Send Enquiry';
        }
        const nameInput = document.getElementById('client-name');
        if (nameInput) nameInput.focus();
      });
    }
  }

  // --------------------------------------------------------------------------
  // 7. CMS Live Content Sync
  //    Every editable piece of the site is fetched from the backend
  //    (/api/content, /api/services, /api/gallery, /api/testimonials,
  //    /api/projects, /api/locations). The static HTML stays as an instant,
  //    SEO-friendly fallback if the API is unreachable. Admin changes appear
  //    on the next page view (edge cache ~15s) - no Git commit or redeploy.
  //    Append ?preview=1 while logged in to the admin to see unpublished drafts.
  // --------------------------------------------------------------------------
  const IS_PREVIEW = /[?&]preview=1\b/.test(location.search);
  const CMS_CACHE_KEY = 'occasios_cms_content_v1';

  const esc = (v) => String(v == null ? '' : v)
    .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
  const safeUrl = (u) => {
    const s = String(u || '').trim();
    return /^(https?:\/\/|\/|assets\/|mailto:|tel:|data:image\/(?:png|jpeg|jpg|webp|gif);base64,)/i.test(s) ? s : '';
  };
  const ytId = (u) => { const m = String(u).match(/(?:youtube\.com\/(?:watch\?v=|embed\/|shorts\/)|youtu\.be\/)([\w-]{6,})/); return m ? m[1] : null; };
  const vimeoId = (u) => { const m = String(u).match(/vimeo\.com\/(?:video\/)?(\d+)/); return m ? m[1] : null; };
  const isDirectVideo = (u) => /\.(mp4|webm|mov)(\?|$)/i.test(u) || /\/videos\//.test(u) || u.includes('assets/uploads/');

  async function getJSON(url) {
    const res = await fetch(url, { credentials: 'same-origin', cache: 'no-store' });
    if (!res.ok) throw new Error(url + ' ' + res.status);
    const data = await res.json();
    if (!data.success) throw new Error(url + ' failed');
    return data;
  }

  function setMeta(selector, value) {
    const el = document.querySelector(selector);
    if (el && value) el.setAttribute('content', value);
  }

  function applyContent(c) {
    if (!c) return;
    // Plain text bindings
    document.querySelectorAll('[data-cms]').forEach(el => {
      const v = c[el.dataset.cms];
      if (typeof v === 'string' && v.trim() !== '') el.textContent = v;
    });
    // Contact links
    const phone = (c['contact.phone_number'] || '').replace(/\D/g, '');
    if (phone) {
      document.querySelectorAll('[data-cms-tel]').forEach(a => { a.href = 'tel:+' + phone; });
      const msg = c['contact.whatsapp_message'] || '';
      document.querySelectorAll('[data-cms-wa]').forEach(a => {
        a.href = 'https://wa.me/' + phone + (msg ? '?text=' + encodeURIComponent(msg) : '');
      });
      document.querySelectorAll('[data-cms-wa-plain]').forEach(a => {
        a.href = 'https://wa.me/' + phone;
        if (c['contact.phone_display']) a.textContent = 'WhatsApp Direct (' + c['contact.phone_display'] + ')';
      });
    }
    if (c['contact.email']) document.querySelectorAll('[data-cms-mail]').forEach(a => { a.href = 'mailto:' + c['contact.email']; });
    document.querySelectorAll('[data-cms-href]').forEach(a => {
      const u = safeUrl(c[a.dataset.cmsHref]);
      if (u) a.href = u;
    });
    // SEO
    if (c['seo.title']) {
      document.title = c['seo.title'];
      setMeta('meta[property="og:title"]', c['seo.title']);
      setMeta('meta[name="twitter:title"]', c['seo.title']);
    }
    if (c['seo.description']) {
      setMeta('meta[name="description"]', c['seo.description']);
      setMeta('meta[property="og:description"]', c['seo.description']);
      setMeta('meta[name="twitter:description"]', c['seo.description']);
    }
    setMeta('meta[name="keywords"]', c['seo.keywords']);
    // Announcement bar
    const bar = document.getElementById('announcement-bar');
    if (bar) {
      const on = c['announcement.enabled'] === 'true' && (c['announcement.text'] || '').trim();
      const dismissed = sessionStorage.getItem('occasios_ann_dismissed') === c['announcement.text'];
      if (on && !dismissed) {
        const link = safeUrl(c['announcement.link']);
        bar.innerHTML = '<span>' + esc(c['announcement.text']) + '</span>' +
          (link ? ' <a href="' + esc(link) + '">Learn more</a>' : '') +
          '<button type="button" class="announcement-close" aria-label="Dismiss announcement">&times;</button>';
        bar.hidden = false;
        document.body.classList.add('has-announcement');
        document.documentElement.style.setProperty('--announcement-h', bar.offsetHeight + 'px');
        bar.querySelector('.announcement-close').addEventListener('click', () => {
          sessionStorage.setItem('occasios_ann_dismissed', c['announcement.text']);
          bar.hidden = true;
          document.body.classList.remove('has-announcement');
        });
      } else {
        bar.hidden = true;
        document.body.classList.remove('has-announcement');
      }
    }
    // Promotional / Portfolio banner
    const banner = document.getElementById('cms-banner');
    let bannerSrc = safeUrl(c['banner.image']);
    if (bannerSrc && bannerSrc.startsWith('/api/media/')) bannerSrc = '/gallery/event.jpeg';
    if (banner) {
      if (bannerSrc) {
        const img = document.getElementById('cms-banner-img');
        img.src = bannerSrc;
        img.alt = c['banner.image_alt'] || 'Occasios Portfolio Showcase';
        const link = safeUrl(c['banner.link']);
        if (link) banner.href = link; else banner.setAttribute('href', '#gallery');
        banner.hidden = false;
      } else if (!document.getElementById('cms-banner-img').getAttribute('src')) {
        banner.hidden = true;
      }
    }
    // About Us
    const about = document.getElementById('about');
    if (about) {
      about.hidden = !(c['about.text'] || '').trim();
      const aimg = safeUrl(c['about.image']);
      const wrap = document.getElementById('about-image-wrap');
      if (wrap) {
        wrap.hidden = !aimg;
        if (aimg) document.getElementById('about-image').src = aimg;
      }
    }
  }

  async function syncContent() {
    try {
      const cached = JSON.parse(localStorage.getItem(CMS_CACHE_KEY) || 'null');
      if (cached && !IS_PREVIEW) applyContent(cached);
    } catch (e) {}
    try {
      let map;
      if (IS_PREVIEW) {
        const d = await getJSON('/api/admin/content');
        map = {};
        d.content.forEach(r => {
          const v = r.draft_value != null ? r.draft_value : (r.status === 'published' ? r.content_value : '');
          map[r.section + '.' + r.content_key] = v;
        });
        showPreviewBadge();
      } else {
        map = (await getJSON('/api/content')).map || {};
        try { localStorage.setItem(CMS_CACHE_KEY, JSON.stringify(map)); } catch (e) {}
      }
      applyContent(map);
    } catch (e) {}
  }

  function showPreviewBadge() {
    if (document.getElementById('cms-preview-badge')) return;
    const b = document.createElement('div');
    b.id = 'cms-preview-badge';
    b.textContent = 'PREVIEW MODE - showing unpublished drafts';
    b.style.cssText = 'position:fixed;bottom:16px;left:16px;z-index:2000;padding:8px 14px;border-radius:6px;' +
      'background:#100207;color:#FBF0CC;border:1px solid #D4AF37;font-size:12px;letter-spacing:.05em;';
    document.body.appendChild(b);
  }

  function cardHTML(img, alt, category, title, desc, extraBadge) {
    return `
      <article class="service-card-item reveal-on-scroll" role="listitem">
        <div class="service-card-media">
          <picture>
            <img src="${esc(safeUrl(img) || 'assets/gallery/mandap-decor.svg')}" alt="${esc(alt)}" class="service-card-img" loading="lazy" decoding="async" width="800" height="500" onerror="this.onerror=null;this.src='assets/gallery/mandap-decor.svg'">
          </picture>
          ${extraBadge || ''}
        </div>
        <div class="service-card-body">
          <div>
            <h3 class="service-card-category">${esc(category)}</h3>
            <p class="service-card-title">${esc(title)}</p>
            <p class="service-card-desc">${esc(desc)}</p>
          </div>
        </div>
      </article>`;
  }

  async function syncServices() {
    try {
      const data = await getJSON(IS_PREVIEW ? '/api/admin/services' : '/api/services');
      let list = data.services || [];
      if (IS_PREVIEW) list = list.slice().sort((a, b) => (a.display_order || 0) - (b.display_order || 0) || a.id - b.id);
      const container = document.getElementById('services-grid-container');
      if (container && list.length) {
        container.innerHTML = list.map(s => cardHTML(s.image, s.title, s.category, s.title, s.description,
          s.status === 'draft' ? '<span class="service-needs-image-badge">DRAFT</span>' : '')).join('');
      }
    } catch (e) {}
  }

  async function syncLocations() {
    try {
      const d = await getJSON('/api/locations');
      const box = document.getElementById('districts-grid-container');
      if (box && d.locations && d.locations.length) {
        box.innerHTML = d.locations.map(loc =>
          `<div class="district-badge" role="listitem" title="${esc(loc.subtitle || '')}">${esc(loc.name)}</div>`).join('');
      }
    } catch (e) {}
  }

  function galleryItemHTML(item, idx) {
    const url = safeUrl(item.url);
    const isVideo = item.type === 'video';
    let media;
    if (isVideo) {
      const yt = ytId(url), vm = vimeoId(url);
      const poster = yt ? `https://img.youtube.com/vi/${yt}/hqdefault.jpg` : 'assets/frames/garland-exchange/ezgif-frame-001.jpg';
      media = (isDirectVideo(url) && !yt && !vm)
        ? `<video src="${esc(url)}#t=0.1" muted playsinline loop preload="metadata" onmouseover="this.play()" onmouseout="this.pause()" style="width:100%; height:100%; object-fit:cover;"></video>`
        : `<img src="${esc(poster)}" alt="${esc(item.title)}" class="gallery-img" loading="lazy" decoding="async" width="800" height="600">`;
      media = `<div class="gallery-media-wrapper" style="position:relative;">${media}<span class="gallery-overlay-badge" aria-hidden="true">&#127916; Play Video</span></div>`;
    } else {
      media = `<div class="gallery-media-wrapper">
          <img src="${esc(url)}" alt="${esc(item.description || item.title)}" width="800" height="600" loading="${idx < 3 ? 'eager' : 'lazy'}" decoding="async" class="gallery-img">
          <span class="gallery-overlay-badge" aria-hidden="true">View Celebration</span>
        </div>`;
    }
    return `
      <figure class="gallery-item reveal-on-scroll${item.is_featured ? ' gallery-item--featured' : ''}" data-gallery-index="${idx}" data-category="${esc(item.category)}">
        <button type="button" class="gallery-card" data-type="${esc(item.type)}" data-url="${esc(url)}" data-title="${esc(item.title)}" data-category="${esc(item.category)}" aria-label="Enlarge view: ${esc(item.title)}">
          ${media}
          <figcaption class="gallery-caption">
            <h3 class="gallery-item-title">${esc(item.title)}</h3>
            <p class="gallery-item-location">${esc(item.category)}</p>
          </figcaption>
        </button>
      </figure>`;
  }

  function renderGalleryFilters(items, grid) {
    const old = document.getElementById('gallery-filter-bar');
    if (old) old.remove();
    const cats = [...new Set(items.map(i => i.category).filter(Boolean))];
    if (cats.length < 2) return;
    const bar = document.createElement('div');
    bar.id = 'gallery-filter-bar';
    bar.className = 'gallery-filter-bar';
    bar.setAttribute('role', 'tablist');
    bar.innerHTML = ['All', ...cats].map((c, i) =>
      `<button type="button" class="gallery-filter-btn${i === 0 ? ' active' : ''}" data-filter="${esc(c)}">${esc(c)}</button>`).join('');
    grid.parentNode.insertBefore(bar, grid);
    bar.addEventListener('click', (e) => {
      const btn = e.target.closest('.gallery-filter-btn');
      if (!btn) return;
      bar.querySelectorAll('.gallery-filter-btn').forEach(b => b.classList.toggle('active', b === btn));
      const f = btn.dataset.filter;
      grid.querySelectorAll('.gallery-item').forEach(fig => {
        fig.hidden = !(f === 'All' || fig.dataset.category === f);
      });
    });
  }

  async function syncGallery() {
    const grid = document.getElementById('gallery-grid-container');
    try {
      let data = null;
      try {
        data = await getJSON(IS_PREVIEW ? '/api/admin/gallery' : '/api/gallery');
      } catch (err) {
        data = await getJSON('/assets/data/gallery.json');
      }
      let items = (data && data.gallery || []).slice();
      // Featured first, then admin-defined order
      items.sort((a, b) => (b.is_featured || 0) - (a.is_featured || 0) || (a.display_order || 0) - (b.display_order || 0) || a.id - b.id);
      if (grid && items.length) {
        grid.innerHTML = items.map(galleryItemHTML).join('');
        renderGalleryFilters(items, grid);
        const reel = document.getElementById('video-reel-track');
        if (reel) {
          const vids = items.filter(i => i.type === 'video' && isDirectVideo(safeUrl(i.url)));
          if (vids.length) {
            reel.innerHTML = vids.map(v => `
              <button type="button" class="video-reel-card gallery-card" data-type="video" data-url="${esc(safeUrl(v.url))}" data-title="${esc(v.title)}" data-category="${esc(v.category)}" aria-label="Play ${esc(v.title)}">
                <video src="${esc(safeUrl(v.url))}#t=0.1" autoplay muted playsinline loop preload="metadata"></video>
                <div class="video-reel-caption"><span class="video-reel-cat">${esc(v.category)}</span><strong class="video-reel-title">${esc(v.title)}</strong></div>
              </button>`).join('');
          }
        }
        initGalleryLightbox();
        return;
      }
    } catch (e) {}
    // Fallback: initialize category filters for built-in static gallery items
    if (grid) {
      const staticItems = Array.from(grid.querySelectorAll('.gallery-item')).map(fig => ({
        category: fig.dataset.category || ''
      }));
      if (staticItems.length) renderGalleryFilters(staticItems, grid);
    }
  }

  async function syncTestimonials() {
    try {
      const d = await getJSON('/api/testimonials');
      const grid = document.getElementById('testimonials-grid-container');
      if (grid && d.testimonials && d.testimonials.length) {
        grid.innerHTML = d.testimonials.map(t => `
          <blockquote class="testimonial-card reveal-on-scroll">
            <p class="testimonial-quote">&ldquo;${esc(t.review_text)}&rdquo;</p>
            <footer class="testimonial-author">
              <cite class="author-name">${esc(t.client_name)}</cite>
              <span class="author-meta">${esc(t.event_type)}</span>
            </footer>
          </blockquote>`).join('');
      }
    } catch (e) {}
  }

  async function syncProjects() {
    try {
      const d = await getJSON('/api/projects');
      const section = document.getElementById('projects');
      const grid = document.getElementById('projects-grid-container');
      if (section && grid) {
        const list = d.projects || [];
        section.hidden = !list.length;
        grid.innerHTML = list.map(p => cardHTML(p.image, p.title,
          [p.event_type, p.location].filter(Boolean).join(' \u2022 '), p.title,
          [p.event_date, p.description].filter(Boolean).join(' \u2014 '))).join('');
      }
    } catch (e) {}
  }

  async function syncServicesAndGallery() {
    await Promise.all([syncContent(), syncServices(), syncLocations(), syncGallery(), syncTestimonials(), syncProjects()]);
    initScrollReveals();
  }

  // Refresh content when a visitor returns to the tab (picks up fresh admin edits).
  let lastSync = Date.now();
  document.addEventListener('visibilitychange', () => {
    if (document.visibilityState === 'visible' && Date.now() - lastSync > 60000) {
      lastSync = Date.now();
      syncServicesAndGallery();
    }
  });

  // --------------------------------------------------------------------------
  // Document Ready Initialization
  // --------------------------------------------------------------------------
  document.addEventListener('DOMContentLoaded', () => {
    new HeroScrollScrub();
    initHeaderScrollState();
    initScrollReveals();
    initMobileNav();
    initGalleryLightbox();
    initEnquiryForm();
    syncServicesAndGallery();
  });

})();
