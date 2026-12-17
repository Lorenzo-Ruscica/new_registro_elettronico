/* ═══════════════════════════════════════════════════════════════════════════
   EduTrack — Motore Stagionale Natalizio (8 Dicembre – 31 Dicembre)
   Attivazione automatica in base alla data locale, neve leggera su Canvas 2D
   rispettosa di prefers-reduced-motion e risparmio batteria quando la tab è nascosta.
   ═══════════════════════════════════════════════════════════════════════════ */
(function () {
  'use strict';

  const STORAGE_KEY = 'edu-xmas-disabled';
  let rafId = null;
  let snowFlakes = [];
  let canvas = null;
  let ctx = null;
  let lastSeasonState = null;

  function getUrlOverride() {
    try {
      const p = new URLSearchParams(window.location.search).get('xmas');
      if (p === '1' || p === 'true') return true;
      if (p === '0' || p === 'false') return false;
    } catch (e) {}
    return null;
  }

  function isChristmasWindow(now) {
    const ov = getUrlOverride();
    if (ov !== null) return ov;
    const d = now instanceof Date ? now : new Date();
    return d.getMonth() === 11 && d.getDate() >= 8 && d.getDate() <= 31;
  }

  function isUserDisabled() {
    const ov = getUrlOverride();
    if (ov === true) return false;
    try {
      return localStorage.getItem(STORAGE_KEY) === '1';
    } catch (e) {
      return false;
    }
  }

  function isActive(now) {
    return isChristmasWindow(now) && !isUserDisabled() && !isBirthdayTakingOver();
  }

  function getFestiveMessage(now) {
    const d = now instanceof Date ? now : new Date();
    if (d.getMonth() !== 11) return 'Edizione Natalizia';
    const day = d.getDate();
    if (day < 24) {
      const diff = 25 - day;
      return diff === 1 ? 'Domani è Natale!' : `-${diff} giorni a Natale`;
    }
    if (day === 24) return 'Buona Vigilia di Natale!';
    if (day === 25) return 'Buon Natale!';
    if (day === 26) return 'Buon Santo Stefano!';
    if (day === 31) return 'Buon Ultimo dell’Anno!';
    return 'Buone Feste!';
  }

  function prefersReducedMotion() {
    return Boolean(
      window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches
    );
  }

  function updateFestiveLabels() {
    const msg = getFestiveMessage(new Date());
    const loginTxt = document.getElementById('xmas-login-pill-txt');
    const tbTxt = document.getElementById('xmas-date-chip-txt');
    if (loginTxt) loginTxt.textContent = msg;
    if (tbTxt) tbTxt.textContent = msg;
  }

  function initFlakes(w, h) {
    const isMobile = w <= 768;
    const count = isMobile ? 16 : 28;
    snowFlakes = [];
    for (let i = 0; i < count; i++) {
      const depth = 0.35 + Math.random() * 0.75;
      snowFlakes.push({
        x: Math.random() * w,
        y: Math.random() * h,
        r: (isMobile ? 0.9 : 1.0) + depth * 1.4,
        vy: 0.22 + depth * 0.42,
        vx: (Math.random() - 0.5) * 0.16,
        phase: Math.random() * Math.PI * 2,
        swayAmp: 0.16 + Math.random() * 0.28,
        swayFreq: 0.006 + Math.random() * 0.009,
        alpha: 0.14 + depth * 0.28,
      });
    }
  }

  function resizeSnowCanvas() {
    if (!canvas) return;
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const w = window.innerWidth;
    const h = window.innerHeight;
    canvas.width = Math.floor(w * dpr);
    canvas.height = Math.floor(h * dpr);
    canvas.style.width = w + 'px';
    canvas.style.height = h + 'px';
    if (ctx) ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    if (!snowFlakes.length) initFlakes(w, h);
  }

  function stopSnow() {
    if (rafId !== null) {
      cancelAnimationFrame(rafId);
      rafId = null;
    }
    if (ctx && canvas) {
      ctx.clearRect(0, 0, window.innerWidth, window.innerHeight);
    }
  }

  function startSnow() {
    if (prefersReducedMotion() || document.hidden || !isActive()) {
      stopSnow();
      return;
    }
    if (!canvas) {
      canvas = document.getElementById('xmas-snow-canvas');
      if (!canvas) return;
      ctx = canvas.getContext('2d');
    }
    if (!ctx) return;
    if (rafId !== null) return;

    resizeSnowCanvas();

    const step = () => {
      if (!isActive() || document.hidden || prefersReducedMotion()) {
        stopSnow();
        return;
      }
      const w = window.innerWidth;
      const h = window.innerHeight;
      const isLight = document.documentElement.getAttribute('data-theme') === 'light';
      ctx.clearRect(0, 0, w, h);

      for (let i = 0; i < snowFlakes.length; i++) {
        const f = snowFlakes[i];
        f.phase += f.swayFreq;
        f.y += f.vy;
        f.x += f.vx + Math.sin(f.phase) * f.swayAmp;

        if (f.y > h + 8) {
          f.y = -8;
          f.x = Math.random() * w;
        }
        if (f.x > w + 8) f.x = -8;
        if (f.x < -8) f.x = w + 8;

        ctx.beginPath();
        ctx.arc(f.x, f.y, f.r, 0, Math.PI * 2);
        // Su tema chiaro usiamo fiocchi azzurro-ghiaccio delicati così restano visibili senza disturbare
        ctx.fillStyle = isLight
          ? `rgba(148, 179, 214, ${(f.alpha * 0.65).toFixed(3)})`
          : `rgba(241, 245, 249, ${f.alpha.toFixed(3)})`;
        ctx.fill();
      }
      rafId = requestAnimationFrame(step);
    };

    rafId = requestAnimationFrame(step);
  }

  function isBirthdayTakingOver() {
    return document.documentElement.dataset.season === 'birthday' ||
      Boolean(window.EduBirthday && typeof window.EduBirthday.isActive === 'function' && window.EduBirthday.isActive());
  }

  function syncSeasonState() {
    const inWin = isChristmasWindow();
    const bdayOverride = isBirthdayTakingOver();
    const active = inWin && !isUserDisabled() && !bdayOverride;
    const root = document.documentElement;

    if (inWin) root.dataset.xmasWindow = '1';
    else delete root.dataset.xmasWindow;

    if (active) {
      root.dataset.season = 'christmas';
    } else if (root.dataset.season === 'christmas') {
      delete root.dataset.season;
    }

    updateFestiveLabels();

    const toggle = document.getElementById('xmas-theme-toggle');
    if (toggle) toggle.checked = inWin && !isUserDisabled();

    if (active) startSnow();
    else stopSnow();

    lastSeasonState = active;
  }

  function setEnabled(enabled) {
    try {
      if (enabled) localStorage.removeItem(STORAGE_KEY);
      else localStorage.setItem(STORAGE_KEY, '1');
    } catch (e) {}
    syncSeasonState();
  }

  function init() {
    syncSeasonState();

    const toggle = document.getElementById('xmas-theme-toggle');
    if (toggle) {
      toggle.addEventListener('change', (e) => {
        setEnabled(Boolean(e.target.checked));
      });
    }

    window.addEventListener('resize', () => {
      if (isActive() && canvas) {
        snowFlakes = [];
        resizeSnowCanvas();
      }
    }, { passive: true });

    document.addEventListener('visibilitychange', () => {
      if (document.hidden) stopSnow();
      else if (isActive()) startSnow();
    });

    if (window.matchMedia) {
      const mq = window.matchMedia('(prefers-reduced-motion: reduce)');
      const onMotionChange = () => {
        if (mq.matches) stopSnow();
        else if (isActive()) startSnow();
      };
      if (mq.addEventListener) mq.addEventListener('change', onMotionChange);
    }

    // Controllo automatico ogni minuto (gestisce la mezzanotte del 7→8 dic e 31 dic→1 gen)
    setInterval(() => syncSeasonState(), 60000);
  }

  window.EduChristmas = {
    isChristmasWindow,
    isActive,
    setEnabled,
    sync: () => syncSeasonState(),
  };

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
