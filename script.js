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
      const existingVideo = body ? body.querySelector('video.lightbox-video') : null;
      if (existingVideo) existingVideo.remove();

      if (isVideo && directUrl) {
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
      const existingVideo = body ? body.querySelector('video.lightbox-video') : null;
      if (existingVideo) {
        existingVideo.pause();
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
  // 7. Live Data Synchronization from Server (Services, Locations & Gallery)
  // --------------------------------------------------------------------------
  async function syncServicesAndGallery() {
    // 1. Services
    try {
      const res = await fetch('/api/services');
      if (res.ok) {
        const data = await res.json();
        if (data.success && data.services && data.services.length) {
          const container = document.getElementById('services-grid-container');
          if (container) {
            container.innerHTML = data.services.map(s => `
              <article class="service-card-item reveal-on-scroll" role="listitem">
                <div class="service-card-media">
                  <picture>
                    <img src="${s.image}" alt="${s.title}" class="service-card-img" loading="lazy" width="800" height="500" onerror="this.src='assets/gallery/mandap-decor.svg'">
                  </picture>
                  ${s.needs_image ? '<span class="service-needs-image-badge">NEEDS IMAGE</span>' : ''}
                </div>
                <div class="service-card-body">
                  <div>
                    <h3 class="service-card-category">${s.category}</h3>
                    <p class="service-card-title">${s.title}</p>
                    <p class="service-card-desc">${s.description}</p>
                  </div>
                </div>
              </article>
            `).join('');
            initScrollReveals();
          }
        }
      }
    } catch (e) {}

    // 2. Locations
    try {
      const locRes = await fetch('/api/locations');
      if (locRes.ok) {
        const locData = await locRes.json();
        if (locData.success && locData.locations && locData.locations.length) {
          const distContainer = document.getElementById('districts-grid-container');
          if (distContainer) {
            distContainer.innerHTML = locData.locations.map(loc => `
              <div class="district-badge" role="listitem" title="${loc.subtitle || ''}">${loc.name}</div>
            `).join('');
          }
        }
      }
    } catch (e) {}

    // 3. Gallery (Photos & Videos)
    try {
      const galRes = await fetch('/api/gallery');
      if (galRes.ok) {
        const galData = await galRes.json();
        if (galData.success && galData.gallery && galData.gallery.length) {
          const galContainer = document.getElementById('gallery-grid-container');
          if (galContainer) {
            galContainer.innerHTML = galData.gallery.map((item, idx) => {
              const isVideo = item.type === 'video';
              const mediaContent = isVideo ? `
                <div class="gallery-media-wrapper" style="position:relative;">
                  ${item.url.endsWith('.mp4') || item.url.endsWith('.webm') || item.url.includes('assets/uploads/') ?
                    `<video src="${item.url}" muted playsinline loop onmouseover="this.play()" onmouseout="this.pause()" style="width:100%; height:100%; object-fit:cover;"></video>` :
                    `<img src="assets/frames/garland-exchange/ezgif-frame-001.jpg" alt="${item.title}" class="gallery-img">`
                  }
                  <span class="gallery-overlay-badge" aria-hidden="true">🎬 Play Video</span>
                </div>
              ` : `
                <div class="gallery-media-wrapper">
                  <img src="${item.url}" alt="${item.title}" width="800" height="600" loading="lazy" class="gallery-img">
                  <span class="gallery-overlay-badge" aria-hidden="true">View Celebration</span>
                </div>
              `;

              return `
                <figure class="gallery-item reveal-on-scroll" data-gallery-index="${idx}">
                  <button type="button" class="gallery-card" data-type="${item.type}" data-url="${item.url}" data-title="${item.title}" data-category="${item.category}" aria-label="Enlarge view: ${item.title}">
                    ${mediaContent}
                    <figcaption class="gallery-caption">
                      <h3 class="gallery-item-title">${item.title}</h3>
                      <p class="gallery-item-location">${item.category}</p>
                    </figcaption>
                  </button>
                </figure>
              `;
            }).join('');
            initScrollReveals();
            initGalleryLightbox();
          }
        }
      }
    } catch (e) {}
  }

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
