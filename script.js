/**
 * OCCASIOS — Main Production Script
 * Handles:
 * 1. Lightweight progressive hero (instant static LCP on mobile & desktop, optional desktop scroll-scrub)
 * 2. Header scroll state & mobile navigation drawer
 * 3. Single-trigger IntersectionObserver scroll reveals
 * 4. Gallery lightbox modal (photos + videos) & category filters
 * 5. Validated 9-field enquiry form with duplicate guard, backend persistence & WhatsApp hand-off
 * 6. Live CMS sync (content, services, gallery, testimonials, projects, locations, FAQs)
 * 7. Privacy-aware GA4 / GTM event tracking (when configured in analytics-config.js)
 */

(function () {
  'use strict';

  const heroSection = document.getElementById('hero');
  const heroCanvas = document.getElementById('hero-canvas');
  const heroLoader = document.getElementById('hero-loader');
  const heroStaticImg = document.getElementById('hero-reduced-motion-img');
  const siteHeader = document.getElementById('site-header');
  const mobileToggle = document.getElementById('mobile-menu-toggle');
  const siteNav = document.getElementById('site-nav');
  const lightboxModal = document.getElementById('lightbox-modal');
  const lightboxBackdrop = document.getElementById('lightbox-backdrop');
  const lightboxClose = document.getElementById('lightbox-close');
  const lightboxImage = document.getElementById('lightbox-image');
  const lightboxCaption = document.getElementById('lightbox-caption');

  const frameFolder = (heroSection && heroSection.dataset.frameFolder) || '/assets/frames/garland-exchange/';
  const framePrefix = (heroSection && heroSection.dataset.framePrefix) || 'ezgif-frame-';
  const frameExt = (heroSection && heroSection.dataset.frameExtension) || '.jpg';
  const totalFrames = parseInt((heroSection && heroSection.dataset.totalFrames) || '40', 10);
  const SCROLL_PIXELS_PER_FRAME = 18;
  const reducedMotionQuery = window.matchMedia('(prefers-reduced-motion: reduce)');

  // --------------------------------------------------------------------------
  // Analytics & Consent Controller (GA4 / GTM)
  // --------------------------------------------------------------------------
  const CONSENT_KEY = 'occasios_analytics_consent_v1';
  let analyticsInitialized = false;

  function loadGoogleTracking() {
    if (analyticsInitialized) return;
    const cfg = window.OCCASIOS_ANALYTICS || {};
    const gaId = (cfg.GA4_MEASUREMENT_ID || '').trim();
    const gtmId = (cfg.GTM_CONTAINER_ID || '').trim();
    if (!gaId && !gtmId) return;
    analyticsInitialized = true;
    window.dataLayer = window.dataLayer || [];

    if (gtmId) {
      window.dataLayer.push({ 'gtm.start': new Date().getTime(), event: 'gtm.js' });
      const s = document.createElement('script');
      s.async = true;
      s.src = 'https://www.googletagmanager.com/gtm.js?id=' + encodeURIComponent(gtmId);
      document.head.appendChild(s);
    }

    if (gaId) {
      window.gtag = function () { window.dataLayer.push(arguments); };
      window.gtag('js', new Date());
      window.gtag('config', gaId, { anonymize_ip: true });
      const s = document.createElement('script');
      s.async = true;
      s.src = 'https://www.googletagmanager.com/gtag/js?id=' + encodeURIComponent(gaId);
      document.head.appendChild(s);
    }
  }

  function trackEvent(name, params) {
    const payload = Object.assign({ page_path: window.location.pathname }, params || {});
    try {
      if (window.dataLayer && Array.isArray(window.dataLayer)) {
        window.dataLayer.push(Object.assign({ event: name }, payload));
      }
      if (typeof window.gtag === 'function') {
        window.gtag('event', name, payload);
      }
    } catch (e) {}
  }
  window.occasiosTrack = trackEvent;

  function initConsentAndTracking() {
    const cfg = window.OCCASIOS_ANALYTICS || {};
    const hasIds = Boolean((cfg.GA4_MEASUREMENT_ID || '').trim() || (cfg.GTM_CONTAINER_ID || '').trim());
    const saved = localStorage.getItem(CONSENT_KEY);

    if (hasIds && saved === 'granted') {
      loadGoogleTracking();
    } else if (hasIds && !saved) {
      const banner = document.getElementById('consent-banner');
      if (banner) {
        banner.hidden = false;
        const acceptBtn = document.getElementById('consent-accept');
        const declineBtn = document.getElementById('consent-decline');
        if (acceptBtn) acceptBtn.addEventListener('click', () => {
          localStorage.setItem(CONSENT_KEY, 'granted');
          banner.hidden = true;
          loadGoogleTracking();
        });
        if (declineBtn) declineBtn.addEventListener('click', () => {
          localStorage.setItem(CONSENT_KEY, 'denied');
          banner.hidden = true;
        });
      }
    }

    // Track WhatsApp, Phone, Email clicks without duplicate firing
    document.addEventListener('click', (e) => {
      const link = e.target.closest('a[href]');
      if (!link) return;
      const href = link.getAttribute('href') || '';
      if (href.includes('wa.me/') || href.includes('api.whatsapp.com/')) {
        trackEvent('whatsapp_click', { link_text: (link.textContent || '').trim().slice(0, 60) });
      } else if (href.startsWith('tel:')) {
        trackEvent('phone_click', { phone: href.replace('tel:', '') });
      } else if (href.startsWith('mailto:')) {
        trackEvent('email_click', { email: href.replace('mailto:', '') });
      }
    });

    if (window.location.pathname !== '/' && document.body.dataset.pageType === 'service') {
      trackEvent('service_view', { service_name: document.title });
    }
  }

  // --------------------------------------------------------------------------
  // 1. Progressive Hero Controller (Instant LCP on mobile & desktop)
  // --------------------------------------------------------------------------
  class HeroScrollScrub {
    constructor() {
      this.frames = [];
      this.currentFrameIndex = 0;
      this.isReady = false;
      this.ticking = false;
      this.ctx = heroCanvas ? heroCanvas.getContext('2d') : null;
      this.canvasWidth = 0;
      this.canvasHeight = 0;
      this.dpr = 1;
      this.init();
    }

    init() {
      if (!heroSection) return;
      if (heroLoader) heroLoader.classList.add('hidden');

      const saveData = navigator.connection && navigator.connection.saveData;
      const isDesktop = window.innerWidth >= 900;

      if (!heroCanvas || !this.ctx || reducedMotionQuery.matches || saveData || !isDesktop) {
        this.showStaticHero();
        return;
      }

      // Show static hero immediately while frames load in background (zero blocking!)
      if (heroStaticImg) heroStaticImg.style.display = 'block';
      this.updateHeroHeight();
      this.dpr = Math.min(window.devicePixelRatio || 1, 2);
      this.resizeCanvas();
      this.preloadFrames();

      window.addEventListener('resize', () => {
        if (window.innerWidth < 900) {
          this.showStaticHero();
          return;
        }
        this.dpr = Math.min(window.devicePixelRatio || 1, 2);
        this.updateHeroHeight();
        this.resizeCanvas();
        if (this.isReady) this.drawFrame(this.currentFrameIndex);
      }, { passive: true });
    }

    showStaticHero() {
      if (heroCanvas) heroCanvas.style.display = 'none';
      if (heroLoader) heroLoader.classList.add('hidden');
      if (heroStaticImg) heroStaticImg.style.display = 'block';
      if (heroSection) {
        heroSection.style.height = 'auto';
        heroSection.style.minHeight = window.innerWidth < 640 ? '88svh' : '85vh';
      }
    }

    getFramePath(index) {
      const frameNum = String(index + 1).padStart(3, '0');
      return `${frameFolder}${framePrefix}${frameNum}${frameExt}`;
    }

    updateHeroHeight() {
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
      const startLoad = () => {
        for (let i = 0; i < total; i++) {
          const img = new Image();
          img.decoding = 'async';
          img.onload = img.onerror = () => {
            loaded++;
            if (loaded >= total && !this.isReady) this.onAllFramesLoaded();
          };
          img.src = this.getFramePath(i);
          this.frames[i] = img;
        }
      };
      if ('requestIdleCallback' in window) {
        window.requestIdleCallback(startLoad, { timeout: 1500 });
      } else {
        setTimeout(startLoad, 400);
      }
    }

    onAllFramesLoaded() {
      if (window.innerWidth < 900 || reducedMotionQuery.matches) return;
      this.isReady = true;
      if (heroStaticImg) heroStaticImg.style.display = 'none';
      if (heroCanvas) heroCanvas.style.display = 'block';
      this.drawFrame(this.currentFrameIndex);
      window.addEventListener('scroll', () => this.onScroll(), { passive: true });
      this.onScroll();
    }

    onScroll() {
      if (!this.isReady || this.ticking) return;
      this.ticking = true;
      requestAnimationFrame(() => {
        const heroRect = heroSection.getBoundingClientRect();
        const scrollableDistance = heroSection.offsetHeight - window.innerHeight;
        if (scrollableDistance > 0) {
          const progress = Math.max(0, Math.min(1, -heroRect.top / scrollableDistance));
          const frameIndex = Math.min(totalFrames - 1, Math.floor(progress * totalFrames));
          if (frameIndex !== this.currentFrameIndex) {
            this.currentFrameIndex = frameIndex;
            this.drawFrame(frameIndex);
          }
        }
        this.ticking = false;
      });
    }

    drawFrame(index) {
      const img = this.frames[index];
      if (!img || !img.complete || img.naturalWidth === 0 || !this.ctx) return;
      const cw = this.canvasWidth, ch = this.canvasHeight;
      const iw = img.naturalWidth, ih = img.naturalHeight;
      const scale = Math.max(cw / iw, ch / ih);
      const renderW = Math.round(iw * scale);
      const renderH = Math.round(ih * scale);
      const offsetX = Math.round((cw - renderW) / 2);
      const offsetY = Math.round((ch - renderH) / 2);
      this.ctx.clearRect(0, 0, cw, ch);
      this.ctx.drawImage(img, offsetX, offsetY, renderW, renderH);
    }
  }

  // --------------------------------------------------------------------------
  // 2. Header Scroll State & Mobile Nav
  // --------------------------------------------------------------------------
  function initHeaderScrollState() {
    if (!siteHeader) return;
    let ticking = false;
    const check = () => {
      const y = window.pageYOffset || document.documentElement.scrollTop;
      siteHeader.classList.toggle('scrolled', y > 60);
      ticking = false;
    };
    window.addEventListener('scroll', () => {
      if (!ticking) { ticking = true; requestAnimationFrame(check); }
    }, { passive: true });
    check();
  }

  function initMobileNav() {
    if (!mobileToggle || !siteNav) return;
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
    mobileToggle.addEventListener('click', () => siteNav.classList.contains('open') ? closeMenu() : openMenu());
    siteNav.querySelectorAll('a').forEach(a => a.addEventListener('click', () => {
      if (siteNav.classList.contains('open')) closeMenu();
    }));
    window.addEventListener('keydown', (e) => {
      if (e.key === 'Escape' && siteNav.classList.contains('open')) {
        closeMenu();
        mobileToggle.focus();
      }
    });
  }

  // --------------------------------------------------------------------------
  // 3. Scroll Reveals
  // --------------------------------------------------------------------------
  function initScrollReveals() {
    const els = document.querySelectorAll('.reveal-on-scroll:not(.revealed)');
    if (!els.length) return;
    if (!('IntersectionObserver' in window) || reducedMotionQuery.matches) {
      els.forEach(el => el.classList.add('revealed'));
      return;
    }
    const obs = new IntersectionObserver((entries, o) => {
      entries.forEach(entry => {
        if (entry.isIntersecting) {
          entry.target.classList.add('revealed');
          o.unobserve(entry.target);
        }
      });
    }, { threshold: 0.08, rootMargin: '0px 0px -30px 0px' });
    els.forEach(el => obs.observe(el));
  }

  // --------------------------------------------------------------------------
  // 4. Gallery Lightbox Controller
  // --------------------------------------------------------------------------
  function initGalleryLightbox() {
    if (!lightboxModal) return;
    let prevFocus = null;

    const openLightbox = (card) => {
      prevFocus = document.activeElement;
      const isVideo = card.dataset.type === 'video';
      const directUrl = card.dataset.url || '';
      const img = card.querySelector('.gallery-img, img');
      const title = card.dataset.title || (card.querySelector('.gallery-item-title') ? card.querySelector('.gallery-item-title').textContent : '');
      const cat = card.dataset.category || (card.querySelector('.gallery-item-location') ? card.querySelector('.gallery-item-location').textContent : '');

      const body = lightboxModal.querySelector('.lightbox-body');
      const oldVid = body ? body.querySelector('.lightbox-video') : null;
      if (oldVid) oldVid.remove();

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
        vid.playsInline = true;
        vid.style.cssText = 'max-width:100%;max-height:75vh;border-radius:8px;box-shadow:0 8px 30px rgba(0,0,0,0.8);';
        body.insertBefore(vid, lightboxCaption);
      } else if (img) {
        lightboxImage.style.display = 'block';
        lightboxImage.src = directUrl || img.src;
        lightboxImage.alt = img.alt || title || 'OCCASIOS Event Gallery';
      }

      lightboxCaption.textContent = [title, cat].filter(Boolean).join(' • ');
      lightboxModal.removeAttribute('hidden');
      document.body.style.overflow = 'hidden';
      if (lightboxClose) lightboxClose.focus();
    };

    const closeLightbox = () => {
      lightboxModal.setAttribute('hidden', '');
      document.body.style.overflow = '';
      lightboxImage.src = '';
      const body = lightboxModal.querySelector('.lightbox-body');
      const oldVid = body ? body.querySelector('.lightbox-video') : null;
      if (oldVid) {
        if (oldVid.pause) oldVid.pause();
        oldVid.remove();
      }
      if (prevFocus && typeof prevFocus.focus === 'function') prevFocus.focus();
    };

    document.querySelectorAll('.gallery-card').forEach(card => {
      if (card.dataset.lbBound) return;
      card.dataset.lbBound = '1';
      card.addEventListener('click', () => openLightbox(card));
    });

    if (lightboxClose && !lightboxClose.dataset.lbBound) {
      lightboxClose.dataset.lbBound = '1';
      lightboxClose.addEventListener('click', closeLightbox);
    }
    if (lightboxBackdrop && !lightboxBackdrop.dataset.lbBound) {
      lightboxBackdrop.dataset.lbBound = '1';
      lightboxBackdrop.addEventListener('click', closeLightbox);
    }
    if (!window._occasiosLbEscBound) {
      window._occasiosLbEscBound = true;
      window.addEventListener('keydown', (e) => {
        if (e.key === 'Escape' && lightboxModal && !lightboxModal.hasAttribute('hidden')) closeLightbox();
      });
    }
  }

  // --------------------------------------------------------------------------
  // 5. Enquiry Form Submission (9 Fields, Duplicate Guard, Real API Feedback)
  // --------------------------------------------------------------------------
  function initEnquiryForm() {
    const form = document.getElementById('enquiry-form');
    const confirmation = document.getElementById('form-confirmation');
    const resetBtn = document.getElementById('reset-form-btn');
    if (!form || !confirmation) return;

    let isSubmitting = false;

    form.addEventListener('submit', async (e) => {
      e.preventDefault();
      if (isSubmitting) return;

      const nameInput = document.getElementById('client-name');
      const phoneInput = document.getElementById('client-phone');
      const emailInput = document.getElementById('client-email');
      const addressInput = document.getElementById('client-address');
      const eventTypeSelect = document.getElementById('event-type');
      const dateInput = document.getElementById('event-date');
      const guestsInput = document.getElementById('guest-count');
      const budgetInput = document.getElementById('event-budget');
      const messageInput = document.getElementById('event-message');
      const honeypotInput = document.getElementById('website-hp');
      const submitBtn = document.getElementById('submit-enquiry-btn');
      const apiErrBox = document.getElementById('form-api-error');

      form.querySelectorAll('.form-group').forEach(fg => fg.classList.remove('has-error'));
      if (apiErrBox) { apiErrBox.hidden = true; apiErrBox.textContent = ''; }

      let isValid = true;
      const nameVal = nameInput ? nameInput.value.trim() : '';
      if (nameVal.length < 2) {
        isValid = false;
        if (nameInput) nameInput.closest('.form-group').classList.add('has-error');
      }

      const phoneVal = phoneInput ? phoneInput.value.trim() : '';
      const phoneDigits = phoneVal.replace(/\D/g, '');
      if (phoneDigits.length < 7 || phoneDigits.length > 15) {
        isValid = false;
        if (phoneInput) phoneInput.closest('.form-group').classList.add('has-error');
      }

      const emailVal = emailInput ? emailInput.value.trim() : '';
      if (emailVal && !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(emailVal)) {
        isValid = false;
        if (emailInput) emailInput.closest('.form-group').classList.add('has-error');
      }

      const addressVal = addressInput ? addressInput.value.trim() : '';
      if (addressVal.length < 2) {
        isValid = false;
        if (addressInput) addressInput.closest('.form-group').classList.add('has-error');
      }

      const eventTypeVal = eventTypeSelect ? eventTypeSelect.value : '';
      if (!eventTypeVal) {
        isValid = false;
        if (eventTypeSelect) eventTypeSelect.closest('.form-group').classList.add('has-error');
      }

      if (!isValid) {
        const firstErr = form.querySelector('.form-group.has-error input, .form-group.has-error select');
        if (firstErr) firstErr.focus();
        return;
      }

      const enquiryData = {
        name: nameVal,
        phone: phoneVal,
        email: emailVal,
        address: addressVal,
        eventType: eventTypeVal,
        preferredDate: (dateInput && dateInput.value) ? dateInput.value : 'To be discussed',
        guestCount: (guestsInput && guestsInput.value.trim()) ? guestsInput.value.trim() : '',
        budget: (budgetInput && budgetInput.value) ? budgetInput.value : '',
        message: (messageInput && messageInput.value.trim()) ? messageInput.value.trim() : '',
        sourcePage: window.location.pathname || '/',
        website: honeypotInput ? honeypotInput.value : ''
      };

      isSubmitting = true;
      if (submitBtn) {
        submitBtn.disabled = true;
        submitBtn.textContent = 'Submitting Enquiry...';
      }

      try {
        const res = await fetch('/api/enquiries', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(enquiryData)
        });
        const data = await res.json().catch(() => ({}));
        if (!res.ok || !data.success) {
          throw new Error(data.error || 'Could not submit enquiry right now. Please try again or WhatsApp us.');
        }

        trackEvent('generate_lead', { event_type: enquiryData.eventType, location: enquiryData.address });
        trackEvent('quote_request', { event_type: enquiryData.eventType });
        if (!data.duplicate && typeof window.gtag === 'function') {
          window.gtag('event', 'conversion', {
            'send_to': 'AW-18600715836/rLXUCND4ksEdELzMwaVF',
            'value': 1.0,
            'currency': 'INR'
          });
        }

        const ownerPhone = '916297194589';
        const lines = [
          'Hello OCCASIOS, I have submitted an event enquiry on your website.',
          `Name: ${enquiryData.name}`,
          `Phone: ${enquiryData.phone}`,
          `Event: ${enquiryData.eventType}`,
          `Date: ${enquiryData.preferredDate}`,
          `Location: ${enquiryData.address}`
        ];
        if (enquiryData.guestCount) lines.push(`Guests: ${enquiryData.guestCount}`);
        if (enquiryData.budget) lines.push(`Budget: ${enquiryData.budget}`);
        if (enquiryData.message) lines.push(`Notes: ${enquiryData.message}`);
        const whatsappUrl = `https://wa.me/${ownerPhone}?text=${encodeURIComponent(lines.join('\n'))}`;

        form.style.display = 'none';
        confirmation.removeAttribute('hidden');

        const confirmationText = document.getElementById('confirmation-text');
        if (confirmationText) {
          confirmationText.innerHTML = data.duplicate
            ? `Thank you, <strong>${esc(enquiryData.name)}</strong>. Your enquiry was already received — our team will connect with you shortly.`
            : `Thank you, <strong>${esc(enquiryData.name)}</strong>! Your enquiry for <strong>${esc(enquiryData.eventType)}</strong> in <strong>${esc(enquiryData.address)}</strong> has been saved. Our planning team will contact you within 24 hours. You can also start a WhatsApp chat below if you wish to share inspiration right away.`;
        }

        let waBtn = document.getElementById('whatsapp-redirect-btn');
        if (!waBtn) {
          waBtn = document.createElement('a');
          waBtn.id = 'whatsapp-redirect-btn';
          waBtn.className = 'btn btn-whatsapp';
          waBtn.style.cssText = 'margin: 1.15rem 0; display: inline-flex;';
          waBtn.target = '_blank';
          waBtn.rel = 'noopener noreferrer';
          waBtn.textContent = 'Continue on WhatsApp';
          if (confirmationText && confirmationText.parentNode && resetBtn) {
            confirmationText.parentNode.insertBefore(waBtn, resetBtn);
          }
        }
        waBtn.href = whatsappUrl;
        confirmation.focus();
      } catch (err) {
        if (apiErrBox) {
          apiErrBox.textContent = err.message || 'Submission failed. Please call or WhatsApp +91 6297194589.';
          apiErrBox.hidden = false;
        }
      } finally {
        isSubmitting = false;
        if (submitBtn) {
          submitBtn.disabled = false;
          submitBtn.textContent = 'Get a Free Event Quote';
        }
      }
    });

    if (resetBtn) {
      resetBtn.addEventListener('click', () => {
        form.reset();
        form.style.display = 'flex';
        confirmation.setAttribute('hidden', '');
        const nameInput = document.getElementById('client-name');
        if (nameInput) nameInput.focus();
      });
    }
  }

  // --------------------------------------------------------------------------
  // 6. CMS Live Content Sync
  // --------------------------------------------------------------------------
  const IS_PREVIEW = /[?&]preview=1\b/.test(location.search);
  const CMS_CACHE_KEY = 'occasios_cms_content_v2';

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

  function posterForVideo(url) {
    try {
      const clean = decodeURIComponent(String(url || '').split('#')[0].split('?')[0]);
      const file = clean.split('/').pop() || '';
      const stem = file.replace(/\.[^.]+$/, '').replace(/\s+/g, '_');
      if (stem) return `/assets/gallery/posters/${stem}.webp`;
    } catch (e) {}
    return '/assets/frames/garland-exchange/ezgif-frame-040.jpg';
  }

  async function getJSON(url) {
    const res = await fetch(url, { credentials: 'same-origin', cache: 'no-store' });
    if (!res.ok) throw new Error(url + ' ' + res.status);
    const data = await res.json();
    if (!data.success) throw new Error(url + ' failed');
    return data;
  }

  function applyContent(c) {
    if (!c) return;
    const isHome = document.body.dataset.pageType === 'home';

    document.querySelectorAll('[data-cms]').forEach(el => {
      if (!isHome && el.dataset.cms.startsWith('hero.')) return;
      const v = c[el.dataset.cms];
      if (typeof v === 'string' && v.trim() !== '') el.textContent = v;
    });

    const phone = (c['contact.phone_number'] || '').replace(/\D/g, '');
    if (phone) {
      document.querySelectorAll('[data-cms-tel]').forEach(a => { a.href = 'tel:+' + phone; });
      const msg = c['contact.whatsapp_message'] || '';
      document.querySelectorAll('[data-cms-wa]').forEach(a => {
        if (!a.dataset.waCustom) {
          a.href = 'https://wa.me/' + phone + (msg ? '?text=' + encodeURIComponent(msg) : '');
        }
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
      } else {
        map = (await getJSON('/api/content')).map || {};
        try { localStorage.setItem(CMS_CACHE_KEY, JSON.stringify(map)); } catch (e) {}
      }
      applyContent(map);
    } catch (e) {}
  }

  const SERVICE_SLUG_MAP = {
    'Wedding Planning & Management': '/wedding-management',
    'Engagement & Ring Ceremony': '/engagement-ceremony-management',
    'Birthday Parties': '/birthday-party-planning',
    'Anniversary & Couple Events': '/anniversary-celebrations',
    'Small House Parties': '/private-parties',
    'Private & Family Events': '/haldi-mehendi-ceremonies',
    'Catering & Food Management': '/catering-management',
    'Decoration & Theme Setup': '/wedding-decoration',
    'Photography & Videography': '/wedding-photography-coordination',
    'Complete Event Planning & Vendor Management': '/bengali-wedding-planning'
  };

  function cardHTML(img, alt, category, title, desc, extraBadge, slug) {
    const href = slug || SERVICE_SLUG_MAP[category] || '#contact';
    const waText = encodeURIComponent(`Hello OCCASIOS, I am interested in ${category}. I would like to discuss my upcoming event and receive a quotation.`);
    return `
      <article class="service-card-item reveal-on-scroll" role="listitem">
        <div class="service-card-media">
          <img src="${esc(safeUrl(img) || '/assets/gallery/mandap-decor.svg')}" alt="${esc(alt)}" class="service-card-img" loading="lazy" decoding="async" width="800" height="500" onerror="this.onerror=null;this.src='/assets/gallery/mandap-decor.svg'">
          ${extraBadge || ''}
        </div>
        <div class="service-card-body">
          <div>
            <h3 class="service-card-category">${esc(category)}</h3>
            <p class="service-card-title">${esc(title)}</p>
            <p class="service-card-desc">${esc(desc)}</p>
          </div>
          <div class="service-card-actions">
            <a href="${esc(href)}" class="service-card-link">${href.startsWith('/') ? 'Explore Service →' : 'Request Quote →'}</a>
            <a href="https://wa.me/916297194589?text=${waText}" target="_blank" rel="noopener noreferrer" class="service-card-wa">WhatsApp</a>
          </div>
        </div>
      </article>`;
  }

  async function syncServices() {
    const container = document.getElementById('services-grid-container');
    if (!container) return;
    try {
      const data = await getJSON(IS_PREVIEW ? '/api/admin/services' : '/api/services');
      const list = data.services || [];
      if (list.length) {
        container.innerHTML = list.map(s => cardHTML(
          s.image, s.title, s.category, s.title, s.description,
          s.status === 'draft' ? '<span class="service-needs-image-badge">DRAFT</span>' : '',
          s.slug ? '/' + s.slug.replace(/^\/+/, '') : ''
        )).join('');
      }
    } catch (e) {}
  }

  function galleryItemHTML(item, idx) {
    const url = safeUrl(item.url);
    const isVideo = item.type === 'video';
    const typeTag = item.is_client_project === 0 ? 'Concept Design' : 'Client Showcase';
    let media;
    if (isVideo) {
      const yt = ytId(url);
      const poster = yt ? `https://img.youtube.com/vi/${yt}/hqdefault.jpg` : posterForVideo(url);
      media = `<div class="gallery-media-wrapper" style="position:relative;">
          <img src="${esc(poster)}" alt="${esc(item.description || item.title)}" class="gallery-img" loading="lazy" decoding="async" width="800" height="600" onerror="this.onerror=null;this.src='/assets/frames/garland-exchange/ezgif-frame-040.jpg'">
          <span class="gallery-type-pill">${typeTag}</span>
          <span class="gallery-overlay-badge" aria-hidden="true">&#9654; Play Video</span>
        </div>`;
    } else {
      media = `<div class="gallery-media-wrapper" style="position:relative;">
          <img src="${esc(url)}" alt="${esc(item.description || item.title)}" width="800" height="600" loading="${idx < 3 ? 'eager' : 'lazy'}" decoding="async" class="gallery-img">
          <span class="gallery-type-pill">${typeTag}</span>
          <span class="gallery-overlay-badge" aria-hidden="true">View Photo</span>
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
    if (!grid) return;
    try {
      let data = null;
      try {
        data = await getJSON(IS_PREVIEW ? '/api/admin/gallery' : '/api/gallery');
      } catch (err) {
        data = await getJSON('/assets/data/gallery.json');
      }
      const items = (data && data.gallery || []).slice()
        .sort((a, b) => (b.is_featured || 0) - (a.is_featured || 0) || (a.display_order || 0) - (b.display_order || 0) || (a.id || 0) - (b.id || 0));
      if (items.length) {
        grid.innerHTML = items.map(galleryItemHTML).join('');
        renderGalleryFilters(items, grid);
        const reel = document.getElementById('video-reel-track');
        if (reel) {
          const vids = items.filter(i => i.type === 'video' && isDirectVideo(safeUrl(i.url)));
          if (vids.length) {
            const renderReelCard = (v, isClone) => `
              <button type="button" class="video-reel-card gallery-card" data-type="video" data-url="${esc(safeUrl(v.url))}" data-title="${esc(v.title)}" data-category="${esc(v.category)}"${isClone ? ' aria-hidden="true" tabindex="-1"' : ` aria-label="Play ${esc(v.title)}"`}>
                <video src="${esc(safeUrl(v.url))}#t=0.1" poster="${esc(posterForVideo(v.url))}" autoplay muted playsinline loop preload="metadata"></video>
                <div class="video-reel-caption"><span class="video-reel-cat">${esc(v.category)}</span><strong class="video-reel-title">${esc(v.title)}</strong></div>
              </button>`;
            reel.innerHTML = vids.map(v => renderReelCard(v, false)).join('') + vids.map(v => renderReelCard(v, true)).join('');
          }
        }
        initGalleryLightbox();
        return;
      }
    } catch (e) {}
    const staticItems = Array.from(grid.querySelectorAll('.gallery-item')).map(fig => ({ category: fig.dataset.category || '' }));
    if (staticItems.length) renderGalleryFilters(staticItems, grid);
  }

  async function syncTestimonials() {
    const section = document.getElementById('testimonials');
    const grid = document.getElementById('testimonials-grid-container');
    if (!section || !grid) return;
    try {
      const d = await getJSON('/api/testimonials');
      const list = d.testimonials || [];
      if (list.length) {
        section.hidden = false;
        grid.innerHTML = list.map(t => `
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
    const section = document.getElementById('projects');
    const grid = document.getElementById('projects-grid-container');
    if (!section || !grid) return;
    try {
      const d = await getJSON('/api/projects');
      const list = d.projects || [];
      section.hidden = !list.length;
      if (list.length) {
        grid.innerHTML = list.map(p => cardHTML(p.image, p.title,
          [p.event_type, p.location].filter(Boolean).join(' • '), p.title,
          [p.event_date, p.description].filter(Boolean).join(' — '))).join('');
      }
    } catch (e) {}
  }

  async function syncFaqs() {
    const listEl = document.getElementById('faq-list-container');
    if (!listEl) return;
    try {
      const cat = listEl.dataset.faqCategory || 'general';
      const d = await getJSON('/api/faqs?category=' + encodeURIComponent(cat));
      if (d.faqs && d.faqs.length) {
        listEl.innerHTML = d.faqs.map(f => `
          <details class="faq-item">
            <summary>${esc(f.question)}</summary>
            <div class="faq-answer">${esc(f.answer)}</div>
          </details>`).join('');
      }
    } catch (e) {}
  }

  async function syncAll() {
    await Promise.all([syncContent(), syncServices(), syncGallery(), syncTestimonials(), syncProjects(), syncFaqs()]);
    initScrollReveals();
  }

  document.addEventListener('DOMContentLoaded', () => {
    new HeroScrollScrub();
    initHeaderScrollState();
    initMobileNav();
    initGalleryLightbox();
    initEnquiryForm();
    initScrollReveals();
    initConsentAndTracking();
    syncAll();
  });
})();
