/* ═══════════════════════════════════════════════════════════════════════════
   EduTrack — Motore Stagionale Compleanno (Settimana del 13 Marzo — 7 giorni)
   • Si attiva automaticamente ogni anno per tutta la settimana (Lun–Dom) che
     include il 13 marzo (anniversario creazione EduTrack: 13 marzo 2026).
   • Disattivabile da Personalizza.
   • Anteprima segreta: digita "13marzo" ovunque (o "/compleanno" nella ricerca,
     oppure 5 tap rapidi su logo/titolo, oppure ?bday=1 nell'URL, oppure
     EduBirthday.preview(true) in console).
   ═══════════════════════════════════════════════════════════════════════════ */
(function () {
  'use strict';

  const FOUNDED_YEAR = 2026;
  const DISABLED_KEY = 'edu-bday-disabled';
  const PREVIEW_KEY  = 'edu-bday-preview';
  const WELCOMED_KEY = 'edu-bday-welcomed-day';

  const CONFETTI_COLORS_DARK  = ['#f59e0b', '#a855f7', '#38bdf8', '#fb7185', '#34d399', '#fde68a'];
  const CONFETTI_COLORS_LIGHT = ['#d97706', '#7e22ce', '#0284c7', '#e11d48', '#059669', '#f59e0b'];

  let rafId = null;
  let pieces = [];
  let canvas = null;
  let ctx = null;
  let keyBuffer = '';
  let keyResetTimer = null;

  function getUrlOverride() {
    try {
      const p = new URLSearchParams(window.location.search).get('bday');
      if (p === '1' || p === 'true') return true;
      if (p === '0' || p === 'false') return false;
    } catch (e) {}
    return null;
  }

  function isSecretPreview() {
    const ov = getUrlOverride();
    if (ov === true) return true;
    if (ov === false) return false;
    try {
      return sessionStorage.getItem(PREVIEW_KEY) === '1';
    } catch (e) {
      return false;
    }
  }

  function getBirthdayWeekBounds(year) {
    const mar13 = new Date(year, 2, 13); // 13 Marzo (mese 0-based = 2)
    const dow = (mar13.getDay() + 6) % 7; // Lunedì = 0 ... Domenica = 6
    const start = new Date(year, 2, 13 - dow, 0, 0, 0, 0);
    const end   = new Date(year, 2, 13 - dow + 6, 23, 59, 59, 999);
    return { start, end, mar13 };
  }

  function isInNaturalBirthdayWeek(now) {
    const d = now instanceof Date ? now : new Date();
    const { start, end } = getBirthdayWeekBounds(d.getFullYear());
    return d >= start && d <= end;
  }

  function isBirthdayWindow(now) {
    const ov = getUrlOverride();
    if (ov === false) return false;
    if (isSecretPreview()) return true;
    return isInNaturalBirthdayWeek(now);
  }

  function isUserDisabled() {
    try {
      return localStorage.getItem(DISABLED_KEY) === '1';
    } catch (e) {
      return false;
    }
  }

  function isActive(now) {
    return isBirthdayWindow(now) && !isUserDisabled();
  }

  function getAnniversaryNumber(year) {
    return Math.max(0, year - FOUNDED_YEAR);
  }

  function getBirthdayMessage(now) {
    const d = now instanceof Date ? now : new Date();
    const year = d.getFullYear();
    const age = getAnniversaryNumber(year);
    const ageLabel = age >= 1 ? `${age}° Compleanno EduTrack!` : 'Compleanno EduTrack!';

    // Se in anteprima segreta fuori dalla settimana reale del 13 marzo
    if (!isInNaturalBirthdayWeek(d) && isSecretPreview()) {
      return age >= 1 ? `Anteprima • ${ageLabel}` : 'Buon Compleanno EduTrack!';
    }

    const day = d.getDate();
    if (d.getMonth() === 2) {
      if (day < 13) {
        const diff = 13 - day;
        return diff === 1
          ? 'Domani è il compleanno di EduTrack!'
          : `-${diff} giorni al compleanno EduTrack!`;
      }
      if (day === 13) {
        return age >= 1 ? `Buon ${age}° Compleanno EduTrack!` : 'Buon Compleanno EduTrack!';
      }
      return age >= 1 ? `Settimana del ${age}° Compleanno!` : 'Settimana del Compleanno!';
    }
    return ageLabel;
  }

  function getWeekRangeLabel(now) {
    const d = now instanceof Date ? now : new Date();
    const targetYear = (d.getMonth() > 2 || (d.getMonth() === 2 && d.getDate() > 19))
      ? d.getFullYear() + 1
      : d.getFullYear();
    const { start, end } = getBirthdayWeekBounds(targetYear);
    return `${start.getDate()} – ${end.getDate()} Marzo ${targetYear}`;
  }

  function prefersReducedMotion() {
    return Boolean(
      window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches
    );
  }

  function fireMiniBurst() {
    if (prefersReducedMotion()) return;
    if (typeof window.confetti === 'function') {
      try {
        window.confetti({
          particleCount: 42,
          spread: 64,
          startVelocity: 26,
          scalar: 0.85,
          origin: { y: 0.25 },
          colors: CONFETTI_COLORS_DARK,
          disableForReducedMotion: true,
        });
      } catch (e) {}
    }
  }

  function updateLabels() {
    const now = new Date();
    const msg = getBirthdayMessage(now);
    const loginTxt = document.getElementById('bday-login-pill-txt');
    const tbTxt = document.getElementById('bday-date-chip-txt');
    const subTxt = document.getElementById('bday-settings-sub');
    if (loginTxt) loginTxt.textContent = msg;
    if (tbTxt) tbTxt.textContent = msg;
    if (subTxt) {
      const range = getWeekRangeLabel(now);
      const previewNote = (!isInNaturalBirthdayWeek(now) && isSecretPreview())
        ? ' (Modalità anteprima segreta attiva)'
        : '';
      subTxt.textContent = `Bandierine, cappellino da festa e coriandoli leggeri attivi automaticamente per i 7 giorni della settimana del 13 marzo (${range}), rispettando il tuo tema.${previewNote}`;
    }
  }

  // ── Coriandoli leggeri e discreti su Canvas 2D ────────────────────────────
  function initPieces(w, h) {
    const isMobile = w <= 768;
    const count = isMobile ? 13 : 22;
    const isLight = document.documentElement.getAttribute('data-theme') === 'light';
    const palette = isLight ? CONFETTI_COLORS_LIGHT : CONFETTI_COLORS_DARK;
    pieces = [];
    for (let i = 0; i < count; i++) {
      const depth = 0.4 + Math.random() * 0.7;
      pieces.push({
        x: Math.random() * w,
        y: Math.random() * h,
        w: (isMobile ? 4.2 : 5.0) * depth,
        h: (isMobile ? 2.4 : 2.8) * depth,
        shape: i % 3 === 0 ? 'dot' : 'rect',
        vy: 0.24 + depth * 0.40,
        vx: (Math.random() - 0.5) * 0.20,
        rot: Math.random() * Math.PI * 2,
        vrot: (Math.random() - 0.5) * 0.032,
        phase: Math.random() * Math.PI * 2,
        swayAmp: 0.16 + Math.random() * 0.26,
        swayFreq: 0.007 + Math.random() * 0.010,
        alpha: 0.16 + depth * 0.24,
        colorIdx: i % palette.length,
      });
    }
  }

  function resizeCanvas() {
    if (!canvas) return;
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const w = window.innerWidth;
    const h = window.innerHeight;
    canvas.width = Math.floor(w * dpr);
    canvas.height = Math.floor(h * dpr);
    canvas.style.width = w + 'px';
    canvas.style.height = h + 'px';
    if (ctx) ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    if (!pieces.length) initPieces(w, h);
  }

  function stopConfetti() {
    if (rafId !== null) {
      cancelAnimationFrame(rafId);
      rafId = null;
    }
    if (ctx && canvas) {
      ctx.clearRect(0, 0, window.innerWidth, window.innerHeight);
    }
  }

  function startConfetti() {
    if (prefersReducedMotion() || document.hidden || !isActive()) {
      stopConfetti();
      return;
    }
    if (!canvas) {
      canvas = document.getElementById('bday-confetti-canvas');
      if (!canvas) return;
      ctx = canvas.getContext('2d');
    }
    if (!ctx) return;
    if (rafId !== null) return;

    resizeCanvas();

    const step = () => {
      if (!isActive() || document.hidden || prefersReducedMotion()) {
        stopConfetti();
        return;
      }
      const w = window.innerWidth;
      const h = window.innerHeight;
      const isLight = document.documentElement.getAttribute('data-theme') === 'light';
      const palette = isLight ? CONFETTI_COLORS_LIGHT : CONFETTI_COLORS_DARK;
      ctx.clearRect(0, 0, w, h);

      for (let i = 0; i < pieces.length; i++) {
        const p = pieces[i];
        p.phase += p.swayFreq;
        p.rot += p.vrot;
        p.y += p.vy;
        p.x += p.vx + Math.sin(p.phase) * p.swayAmp;

        if (p.y > h + 10) {
          p.y = -10;
          p.x = Math.random() * w;
        }
        if (p.x > w + 10) p.x = -10;
        if (p.x < -10) p.x = w + 10;

        ctx.save();
        ctx.globalAlpha = isLight ? p.alpha * 0.85 : p.alpha;
        ctx.fillStyle = palette[p.colorIdx % palette.length];
        ctx.translate(p.x, p.y);
        if (p.shape === 'dot') {
          ctx.beginPath();
          ctx.arc(0, 0, p.h * 0.78, 0, Math.PI * 2);
          ctx.fill();
        } else {
          ctx.rotate(p.rot);
          ctx.fillRect(-p.w / 2, -p.h / 2, p.w, p.h);
        }
        ctx.restore();
      }
      rafId = requestAnimationFrame(step);
    };

    rafId = requestAnimationFrame(step);
  }

  function syncSeasonState() {
    const inWin = isBirthdayWindow();
    const active = inWin && !isUserDisabled();
    const previewOn = isSecretPreview();
    const root = document.documentElement;

    if (inWin) root.dataset.bdayWindow = '1';
    else delete root.dataset.bdayWindow;

    if (previewOn) root.dataset.bdayPreview = '1';
    else delete root.dataset.bdayPreview;

    if (active) {
      root.dataset.season = 'birthday';
    } else if (root.dataset.season === 'birthday') {
      delete root.dataset.season;
    }

    // Coordina con il tema natalizio (così l'anteprima a dicembre spegne temporaneamente la neve)
    if (window.EduChristmas && typeof window.EduChristmas.sync === 'function') {
      window.EduChristmas.sync();
    }

    updateLabels();

    const toggle = document.getElementById('bday-theme-toggle');
    if (toggle) toggle.checked = active;

    if (active) startConfetti();
    else stopConfetti();

    // Un solo festeggiamento automatico il giorno esatto 13 marzo
    const now = new Date();
    if (active && now.getMonth() === 2 && now.getDate() === 13) {
      const dayKey = `${now.getFullYear()}-03-13`;
      try {
        if (localStorage.getItem(WELCOMED_KEY) !== dayKey) {
          localStorage.setItem(WELCOMED_KEY, dayKey);
          setTimeout(fireMiniBurst, 700);
        }
      } catch (e) {}
    }
  }

  function setEnabled(enabled) {
    try {
      if (enabled) localStorage.removeItem(DISABLED_KEY);
      else localStorage.setItem(DISABLED_KEY, '1');
    } catch (e) {}
    syncSeasonState();
  }

  function setPreview(on, announce) {
    try {
      if (on) {
        sessionStorage.setItem(PREVIEW_KEY, '1');
        localStorage.removeItem(DISABLED_KEY);
      } else {
        sessionStorage.removeItem(PREVIEW_KEY);
        // Rimuove eventuale ?bday=1 dall'URL senza ricaricare
        const u = new URL(window.location.href);
        if (u.searchParams.has('bday')) {
          u.searchParams.delete('bday');
          history.replaceState(null, '', u.pathname + u.search + u.hash);
        }
      }
    } catch (e) {}

    syncSeasonState();

    if (on) {
      fireMiniBurst();
      if (announce && typeof window.showToast === 'function') {
        window.showToast('🎂 Anteprima Compleanno attivata! Ridigita "13marzo" per disattivarla.', 'success');
      }
    } else if (announce && typeof window.showToast === 'function') {
      window.showToast('Tema Compleanno disattivato.', 'info');
    }
  }

  function togglePreview() {
    setPreview(!isSecretPreview(), true);
  }

  // ── Trigger segreti (Desktop tastiera, barra ricerca, 5 tap su logo/titolo) ─
  function installSecretTriggers() {
    // 1. Sequenza tastiera segreta: "13marzo" (ovunque fuori dagli input)
    document.addEventListener('keydown', (e) => {
      const tag = (e.target && e.target.tagName) || '';
      if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT' || (e.target && e.target.isContentEditable)) {
        return;
      }
      if (!e.key || e.key.length !== 1 || e.ctrlKey || e.metaKey || e.altKey) return;
      keyBuffer = (keyBuffer + e.key.toLowerCase()).slice(-12);
      clearTimeout(keyResetTimer);
      keyResetTimer = setTimeout(() => { keyBuffer = ''; }, 2500);

      if (keyBuffer.endsWith('13marzo') || keyBuffer.endsWith('compleanno')) {
        keyBuffer = '';
        togglePreview();
      }
    });

    // 2. Comando segreto nella barra di ricerca: "/compleanno" o "/13marzo"
    const searchEl = document.getElementById('global-search');
    if (searchEl) {
      searchEl.addEventListener('keydown', (e) => {
        if (e.key !== 'Enter') return;
        const v = searchEl.value.trim().toLowerCase();
        if (v === '/compleanno' || v === '/13marzo' || v === '/bday') {
          e.preventDefault();
          searchEl.value = '';
          searchEl.blur();
          togglePreview();
        }
      });
    }

    // 3. Mobile-friendly: 5 tap rapidi sul logo sidebar, titolo topbar o titolo login
    const tapTargets = [
      document.getElementById('sb-brand'),
      document.getElementById('tb-page-title'),
      document.querySelector('.login-title'),
    ].filter(Boolean);

    tapTargets.forEach((el) => {
      let taps = 0;
      let timer = null;
      el.addEventListener('click', () => {
        taps += 1;
        clearTimeout(timer);
        if (taps >= 5) {
          taps = 0;
          togglePreview();
        } else {
          timer = setTimeout(() => { taps = 0; }, 1200);
        }
      });
    });
  }

  function init() {
    syncSeasonState();
    installSecretTriggers();

    const toggle = document.getElementById('bday-theme-toggle');
    if (toggle) {
      toggle.addEventListener('change', (e) => {
        setEnabled(Boolean(e.target.checked));
      });
    }

    const triggerCelebration = () => {
      fireMiniBurst();
      if (typeof window.showToast === 'function') {
        const age = getAnniversaryNumber(new Date().getFullYear());
        const txt = age >= 1
          ? `🎂 Buon ${age}° Compleanno EduTrack! Creato il 13 Marzo 2026.`
          : '🎂 Buon Compleanno EduTrack! Creato il 13 Marzo 2026.';
        window.showToast(txt, 'success');
      }
    };
    document.getElementById('bday-date-chip')?.addEventListener('click', triggerCelebration);
    document.getElementById('bday-login-pill')?.addEventListener('click', triggerCelebration);

    window.addEventListener('resize', () => {
      if (isActive() && canvas) {
        pieces = [];
        resizeCanvas();
      }
    }, { passive: true });

    document.addEventListener('visibilitychange', () => {
      if (document.hidden) stopConfetti();
      else if (isActive()) startConfetti();
    });

    if (window.matchMedia) {
      const mq = window.matchMedia('(prefers-reduced-motion: reduce)');
      const onMotionChange = () => {
        if (mq.matches) stopConfetti();
        else if (isActive()) startConfetti();
      };
      if (mq.addEventListener) mq.addEventListener('change', onMotionChange);
    }

    // Controllo automatico ogni minuto (gestisce cambio giorno/settimana a mezzanotte)
    setInterval(() => syncSeasonState(), 60000);
  }

  window.EduBirthday = {
    isBirthdayWindow,
    isActive,
    setEnabled,
    preview: (on = true) => setPreview(Boolean(on), true),
    togglePreview,
    celebrate: fireMiniBurst,
    sync: () => syncSeasonState(),
  };

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
