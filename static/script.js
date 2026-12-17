'use strict';

const State = {
    data: null,
    charts: {},
    dashRange: 'all',
    sortDir: 'date-desc',
    theme: localStorage.getItem('edu-theme') || 'dark', 
    accentColor: localStorage.getItem('edu-accent') || '#2563eb',
    isDynamicTheme: localStorage.getItem('edu-dynamic') === 'true',
};

const $ = id => document.getElementById(id);
const $$ = sel => document.querySelectorAll(sel);

function switchScreen(id) {
    $$('.screen').forEach(s => s.classList.remove('is-active'));
    $(id).classList.add('is-active');
}

function parseVoto(str) {
    if (!str) return null;
    let n = parseFloat(String(str).replace(',', '.'));
    if (isNaN(n)) return null;
    if (str.includes('+')) n += 0.25;
    if (str.endsWith('-')) n -= 0.25;
    if (str.includes('½') || str.includes('1/2')) n += 0.5;
    return n;
}

function votoClass(n) {
    if (n === null) return 'muted';
    if (n >= 8.5)   return 'excel';
    if (n >= 7.0)   return 'good';
    if (n >= 6.0)   return 'ok';
    if (n >= 5.0)   return 'warn';
    return 'danger';
}

function truncate(str, n = 50) {
    return str && str.length > n ? str.substring(0, n) + '…' : (str || '');
}

function showToast(msg, type = 'info') {
    let container = document.getElementById('app-toast-container');
    if (!container) {
        container = document.createElement('div');
        container.id = 'app-toast-container';
        container.className = 'app-toast-container';
        document.body.appendChild(container);
    }
    const item = document.createElement('div');
    item.className = `app-toast-item ${type === 'success' || type === 'ok' ? 'toast-success' : type === 'error' ? 'toast-error' : ''}`;
    
    let icon = '<i class="fa-solid fa-circle-info" style="color:var(--c-primary,#2563eb);"></i>';
    if (type === 'success' || type === 'ok') icon = '<i class="fa-solid fa-circle-check" style="color:var(--c-ok,#10b981);"></i>';
    else if (type === 'error') icon = '<i class="fa-solid fa-circle-exclamation" style="color:var(--c-danger,#ef4444);"></i>';
    
    item.innerHTML = `${icon}<span>${msg}</span>`;
    container.appendChild(item);
    setTimeout(() => {
        item.style.opacity = '0';
        item.style.transform = 'translateY(16px)';
        item.style.transition = 'all 0.3s ease';
        setTimeout(() => item.remove(), 300);
    }, 3200);
}
window.showToast = showToast;

/**
 * Genera un empty state unificato e omogeneo per tutte le sezioni.
 * @param {string} icon     - Classe FontAwesome (es. 'fa-solid fa-star-half-stroke')
 * @param {string} title    - Titolo (es. 'Nessun voto')
 * @param {string} subtitle - Sottotitolo descrittivo
 * @param {object} opts     - { colspan: N per contesto <tbody>, positive: true per colore verde }
 */
function emptyStateHTML(icon, title, subtitle, opts = {}) {
    const accentClass = opts.positive ? 'empty-state--positive' : '';
    const inner = `
        <div class="empty-state ${accentClass}">
            <div class="empty-state-icon"><i class="${icon}"></i></div>
            <div class="empty-state-title">${title}</div>
            <div class="empty-state-sub">${subtitle}</div>
        </div>`;
    if (opts.colspan) {
        return `<tr><td colspan="${opts.colspan}" style="padding:0;border:none">${inner}</td></tr>`;
    }
    return inner;
}

function formatDate(str) {
    if (!str) return '—';
    try { 
        return parseDateIT(str).toLocaleDateString('it-IT', {day:'2-digit',month:'short'}); 
    } catch { 
        return str; 
    }
}

function animateValue(el, start, end, duration = 800) {
    if (!el) return;
    const startTime = performance.now();
    const diff = end - start;
    function step(ts) {
        const elapsed = ts - startTime;
        const progress = Math.min(elapsed / duration, 1);
        const eased = 1 - Math.pow(1 - progress, 3);
        el.textContent = (start + diff * eased).toFixed(typeof end === 'number' && end % 1 !== 0 ? 2 : 0);
        if (progress < 1) requestAnimationFrame(step);
    }
    requestAnimationFrame(step);
}

function calculateAverage(votiArray) {
    const validi = votiArray.filter(v => parseVoto(v.voto) !== null && !v.peso_zero);
    if (!validi.length) return 0;
    
    let sumWeighted = 0;
    let sumWeights = 0;
    
    validi.forEach(v => {
        const val = parseVoto(v.voto);
        const p = v.peso !== undefined ? v.peso : 1.0;
        sumWeighted += (val * p);
        sumWeights += p;
    });
    
    return sumWeights > 0 ? sumWeighted / sumWeights : 0;
}

function triggerThanosSnap() {
    const originalIcons = [];
    const icons = document.querySelectorAll('i');
    
    
    document.body.style.transition = 'filter 2s';
    document.body.style.filter = 'sepia(0.5) hue-rotate(320deg)'; 

    icons.forEach(icon => {
        originalIcons.push({ el: icon, class: icon.className });
        icon.className = 'fa-solid fa-hand-back-fist'; 
        icon.style.color = '#fbbf24'; 
        icon.style.textShadow = '0 0 15px rgba(251, 191, 36, 0.9)';
    });

    setTimeout(() => {
        document.body.style.filter = '';
        originalIcons.forEach(item => {
            item.el.className = item.class;
            item.el.style.color = '';
            item.el.style.textShadow = '';
        });
    }, 30000);
}

function applyTheme(theme) {
    State.theme = theme;
    document.documentElement.setAttribute('data-theme', theme);
    localStorage.setItem('edu-theme', theme);

    
    if ($('btn-theme-dark')) {
        $('btn-theme-dark').classList.toggle('active', theme === 'dark');
        $('btn-theme-light').classList.toggle('active', theme === 'light');
    }

    
    if (typeof Chart !== 'undefined' && Chart.defaults) {
        Chart.defaults.color = theme === 'dark' ? '#8b8b9e' : '#6b6b80';
    }
    
    
    applyAccentColor(State.accentColor);
}

function updateDynamicTheme() {
    if (!State.isDynamicTheme || !State.data?.voti) return;
    
    const validi = State.data.voti.filter(v => parseVoto(v.voto) !== null && !v.peso_zero);
    if (!validi.length) return;
    
    const media = validi.reduce((acc, v) => acc + parseVoto(v.voto), 0) / validi.length;
    let color = '#2563eb'; 
    let msg = "Media neutra";
    
    if (media >= 8) { 
        color = '#10b981'; 
        msg = "Prestazioni eccellenti! 🌟";
    } else if (media >= 7) { 
        color = '#2563eb'; 
        msg = "Andamento molto buono 👍";
    } else if (media >= 6) { 
        color = '#f59e0b'; 
        msg = "Media sufficiente. Impegnati! 📈";
    } else { 
        color = '#ef4444'; 
        msg = "Media insufficiente! 🆘";
    }

    State.accentColor = color;
    document.documentElement.style.setProperty('--c-primary', color);
    document.documentElement.style.setProperty('--c-primary-g', color);
    document.documentElement.style.setProperty('--c-primary-l', color + '15');
    
    if ($('dynamic-status-txt')) {
        $('dynamic-status-txt').textContent = `Media: ${media.toFixed(2)} - ${msg}`;
        $('dynamic-dot').style.background = color;
    }
}

function applyAccentColor(color) {
    if (State.isDynamicTheme) {
        updateDynamicTheme();
        return;
    }
    State.accentColor = color;
    document.documentElement.style.setProperty('--c-primary', color);
    document.documentElement.style.setProperty('--c-primary-g', color);
    document.documentElement.style.setProperty('--c-primary-l', color + '22');
    localStorage.setItem('edu-accent', color);

    
    $$('.color-picker').forEach(p => p.classList.toggle('active', p.dataset.color === color));
    if (State.data && typeof renderAllSvgCharts === 'function') {
        renderAllSvgCharts();
    }
}
applyTheme(State.theme);

const toggleTheme = () => {
    applyTheme(State.theme === 'dark' ? 'light' : 'dark');
    if (State.data && typeof renderAllSvgCharts === 'function') {
        renderAllSvgCharts();
    }
};

function initThemeMenu() {
    if (!$('view-personalizza')) return;

    $('btn-theme-dark').onclick = () => applyTheme('dark');
    $('btn-theme-light').onclick = () => applyTheme('light');

    $$('.color-picker').forEach(p => {
        p.onclick = () => {
            if (State.isDynamicTheme) return; 
            applyAccentColor(p.dataset.color);
        };
    });

    $('custom-color-input').oninput = (e) => {
        if (State.isDynamicTheme) return;
        applyAccentColor(e.target.value);
    };

    const dynToggle = $('dynamic-theme-toggle');
    dynToggle.checked = State.isDynamicTheme;
    dynToggle.onchange = (e) => {
        State.isDynamicTheme = e.target.checked;
        localStorage.setItem('edu-dynamic', State.isDynamicTheme);
        if (State.isDynamicTheme) {
            updateDynamicTheme();
        } else {
            applyAccentColor(localStorage.getItem('edu-accent') || '#2563eb');
            if ($('dynamic-status-txt')) $('dynamic-status-txt').textContent = "Modalità Dinamica Disattivata";
            if ($('dynamic-dot')) $('dynamic-dot').style.background = 'var(--c-muted)';
        }
    };
}
initThemeMenu();

$('theme-toggle').addEventListener('click', toggleTheme);
if ($('theme-toggle-mobile')) $('theme-toggle-mobile').addEventListener('click', toggleTheme);

function updateDateDisplay() {
    const now = new Date();
    $('current-date').textContent = now.toLocaleDateString('it-IT', {weekday:'long', day:'numeric', month:'long'})
        .replace(/^./, c => c.toUpperCase());
}
updateDateDisplay();
setInterval(updateDateDisplay, 60000);

const pageTitles = {
    dashboard:    'Dashboard',
    voti:         'Voti',
    agenda:       'Agenda',
    compiti:      'Compiti',
    assenze:      'Assenze',
    note:         'Note',
    notizie:      'Circolari',
    corsi:        'Corsi',
    orario:       'Orario',
    changelog:    'Novità',
    personalizza: 'Personalizza',
    confronta:    'Confronta',
    monitoraggio: 'Monitoraggio',
    calendar:     'Google Calendar',
    mensa:        'Tessera Mensa',
};

function navigateTo(view) {
    // ── Guard Wrapped: blocca accesso alla view recap fuori stagione ─────────
    if (view === 'recap') {
        const phase = getWrappedPhase();
        if (phase === 'teaser') {
            const days = _daysUntilWrapped();
            showToast(`🎬 Anno Wrapped disponibile tra ${days} giorn${days === 1 ? 'o' : 'i'}!`, 'info');
            return;
        }
        if (phase === 'hidden') return; // silenzioso — non dovrebbe essere raggiungibile
    }

    $$('.sb-link').forEach(l => l.classList.toggle('is-active', l.dataset.view === view));
    
    $$('.bn-item').forEach(b => b.classList.toggle('is-active', b.dataset.view === view));

    
    $$('.view').forEach(v => v.classList.remove('is-active'));
    const target = $(`view-${view}`);
    if (!target) return;

    
    target.classList.add('is-active');
    $('tb-page-title').textContent = pageTitles[view] || view;

    
    closeMobileSidebar();

    if (State.data) renderChartIfNeeded(view);
    if (view === 'confronta' && typeof syncMyShareStatus === 'function') {
        syncMyShareStatus();
    }

    
    target.querySelectorAll('[class*="anim-fade-up"]').forEach(el => {
        el.style.animation = 'none';
        
        el.offsetHeight; 
        el.style.animation = '';
    });

    
    if (view === 'compiti') {
        setTimeout(() => {
            const todayEl = document.getElementById('tl-today');
            const container = $('views-container');
            if (todayEl && container) {
                const offset = todayEl.offsetTop - 100;
                container.scrollTo({ top: offset, behavior: 'smooth' });
            }
        }, 500);
    }

    if (view === 'calendar') {
        initCalendarView();
    }

    if (view === 'mensa') {
        initBadgeView();
    }
}

$$('.sb-link, .bn-item, .mm-item, .sb-link-small').forEach(el => {
    el.addEventListener('click', e => { 
        e.preventDefault(); 
        if (el.id === 'bn-more') {
            $('more-menu').classList.add('is-active');
            return;
        }
        if (el.id === 'close-more-menu') {
            $('more-menu').classList.remove('is-active');
            return;
        }
        if (el.classList.contains('mm-item')) {
            $('more-menu').classList.remove('is-active');
        }
        if (el.dataset.view === 'feedback') {
            openFeedbackModal();
            return;
        }
        if (el.dataset.view) navigateTo(el.dataset.view); 
    });
});

$('close-more-menu')?.addEventListener('click', () => $('more-menu').classList.remove('is-active'));
$('personalizza-btn-mobile')?.addEventListener('click', () => {
    $('more-menu')?.classList.remove('is-active');
    navigateTo('personalizza');
});

const sidebar = $('sidebar');
const overlay = $('sidebar-overlay');
const menuBtn = $('mobile-menu-btn');

function openMobileSidebar()  { sidebar.classList.add('is-open'); overlay.classList.add('is-open'); }
function closeMobileSidebar() { sidebar.classList.remove('is-open'); overlay.classList.remove('is-open'); }

if (menuBtn) menuBtn.addEventListener('click', openMobileSidebar);
if (overlay) overlay.addEventListener('click', closeMobileSidebar);

// ── OneSignal Push Notifications ─────────────────────────────────────────────
window.OneSignalDeferred = window.OneSignalDeferred || [];
window.OneSignalDeferred.push(async function(OneSignal) {
    if (window.ONESIGNAL_APP_ID && window.ONESIGNAL_APP_ID.trim() !== '') {
        try {
            await OneSignal.init({
                appId: window.ONESIGNAL_APP_ID,
                allowLocalhostAsSecureOrigin: true,
                serviceWorkerParam: { scope: '/' },
                serviceWorkerPath: '/sw.js'
            });
            OneSignal.Notifications.addEventListener('click', (event) => {
                const addData = event.notification?.additionalData;
                if (addData && addData.view) {
                    navigateTo(addData.view);
                }
            });
        } catch (e) {
            console.warn('[OneSignal] Init error:', e);
        }
    }
});

function syncOneSignalUser(userHash) {
    if (!userHash) return;
    window.OneSignalDeferred = window.OneSignalDeferred || [];
    window.OneSignalDeferred.push(async function(OneSignal) {
        try {
            await OneSignal.login(userHash);
        } catch (e) {
            console.warn('[OneSignal] Login error:', e);
        }
    });
}

function logoutOneSignal() {
    window.OneSignalDeferred = window.OneSignalDeferred || [];
    window.OneSignalDeferred.push(async function(OneSignal) {
        try {
            await OneSignal.logout();
        } catch (e) {
            console.warn('[OneSignal] Logout error:', e);
        }
    });
}

const EDU_CACHE_SCHEMA_VERSION = 3;

// Forza una sola volta per TUTTI gli account la pulizia della vecchia cache v1/v2
// (che conteneva voti cancellati o assenze sdoppiate), preservando credenziali e tema.
(function purgeLegacyLocalCacheOnce() {
    try {
        const storedVer = Number(localStorage.getItem('edu-cache-schema-v') || 0);
        if (storedVer < EDU_CACHE_SCHEMA_VERSION) {
            const keysToRemove = [];
            for (let i = 0; i < localStorage.length; i++) {
                const k = localStorage.key(i);
                if (
                    k === 'edu-data-cache' ||
                    k === 'edu-data-ts' ||
                    (k && k.startsWith('edu-cache-u:')) ||
                    (k && k.startsWith('edu-cache-h:'))
                ) {
                    keysToRemove.push(k);
                }
            }
            keysToRemove.forEach(k => localStorage.removeItem(k));
            localStorage.setItem('edu-cache-schema-v', String(EDU_CACHE_SCHEMA_VERSION));
        }
    } catch (e) {
        console.warn('[Cache] Pulizia legacy cache ignorata:', e);
    }
})();

function _normUsername(u) {
    return String(u || '').trim().toLowerCase();
}

function _normEpochSec(ts) {
    const n = Number(ts || 0);
    if (!isFinite(n) || n <= 0) return 0;
    return n > 1e11 ? Math.floor(n / 1000) : n;
}

function _computeAuthSig(u, p) {
    const str = `${_normUsername(u)}:${String(p || '')}`;
    let h1 = 0xdeadbeef ^ str.length, h2 = 0x41c6ce57 ^ str.length;
    for (let i = 0; i < str.length; i++) {
        const ch = str.charCodeAt(i);
        h1 = Math.imul(h1 ^ ch, 2654435761);
        h2 = Math.imul(h2 ^ ch, 1597334677);
    }
    h1 = Math.imul(h1 ^ (h1 >>> 16), 2246822507) ^ Math.imul(h2 ^ (h2 >>> 13), 3266489909);
    h2 = Math.imul(h2 ^ (h2 >>> 16), 2246822507) ^ Math.imul(h1 ^ (h1 >>> 13), 3266489909);
    return (4294967296 * (2097151 & h2) + (h1 >>> 0)).toString(36);
}

function hasValidStudentCache(d) {
    if (!d || typeof d !== 'object') return false;
    if (Number(d.schema_version || 0) < EDU_CACHE_SCHEMA_VERSION) return false;
    return Boolean(
        (d.utente && typeof d.utente === 'object' && Object.keys(d.utente).length > 0) ||
        (Array.isArray(d.voti) && d.voti.length > 0) ||
        (Array.isArray(d.agenda) && d.agenda.length > 0) ||
        (Array.isArray(d.argomenti) && d.argomenti.length > 0) ||
        (Array.isArray(d.assenze) && d.assenze.length > 0) ||
        (Array.isArray(d.notizie) && d.notizie.length > 0) ||
        (Array.isArray(d.orario) && d.orario.length > 0)
    );
}

function saveLocalUserCache(data, usernameHint) {
    if (!data || typeof data !== 'object') return;
    data.schema_version = EDU_CACHE_SCHEMA_VERSION;
    if (!hasValidStudentCache(data)) return;
    let savedCreds = null;
    try {
        savedCreds = JSON.parse(localStorage.getItem('edu-creds') || sessionStorage.getItem('edu-session-creds') || 'null');
    } catch (e) {}
    const u = _normUsername(usernameHint || data._cached_user || savedCreds?.u || localStorage.getItem('edu-last-user'));
    const h = String(data.user_hash || '').trim();
    if (u) {
        data._cached_user = u;
        localStorage.setItem('edu-last-user', u);
    }

    const writeAll = (obj) => {
        const cleanObj = (obj && typeof obj === 'object' && 'pending_popup' in obj)
            ? (() => { const c = { ...obj }; delete c.pending_popup; return c; })()
            : obj;
        const raw = JSON.stringify(cleanObj);
        localStorage.setItem('edu-data-cache', raw);
        localStorage.setItem('edu-data-ts', Date.now().toString());
        localStorage.setItem('edu-cache-schema-v', String(EDU_CACHE_SCHEMA_VERSION));
        if (u) localStorage.setItem('edu-cache-u:' + u, raw);
        if (h) localStorage.setItem('edu-cache-h:' + h, raw);
    };

    try {
        writeAll(data);
    } catch (e) {
        console.warn('[Cache] Errore salvataggio localStorage (quota):', e);
        try {
            const trimmed = { ...data, orario: (data.orario || []).slice(0, 50) };
            writeAll(trimmed);
        } catch (e2) {}
    }
}

function getLocalUserCache(username, userHash) {
    const u = _normUsername(username);
    const h = String(userHash || '').trim();

    if (u) {
        try {
            const byUser = JSON.parse(localStorage.getItem('edu-cache-u:' + u) || 'null');
            if (hasValidStudentCache(byUser)) return byUser;
        } catch (e) {}
    }
    if (h) {
        try {
            const byHash = JSON.parse(localStorage.getItem('edu-cache-h:' + h) || 'null');
            if (hasValidStudentCache(byHash)) return byHash;
        } catch (e) {}
    }
    try {
        const generic = JSON.parse(localStorage.getItem('edu-data-cache') || 'null');
        if (hasValidStudentCache(generic)) {
            if (!u && !h) return generic;
            const genUser = _normUsername(generic._cached_user);
            const genHash = String(generic.user_hash || '').trim();
            const lastUser = _normUsername(localStorage.getItem('edu-last-user'));
            if (
                (u && genUser && genUser === u) ||
                (h && genHash && genHash === h) ||
                (!genUser && (!lastUser || lastUser === u))
            ) {
                return generic;
            }
        }
    } catch (e) {}
    return null;
}

const doLogout = () => {
    logoutOneSignal();
    localStorage.removeItem('edu-creds');
    localStorage.removeItem('edu-data-cache');
    localStorage.removeItem('edu-notify-prefs');
    try { sessionStorage.removeItem('edu-session-creds'); } catch (e) {}
    $('app-screen').style.opacity = '0';
    $('app-screen').style.transition = 'opacity .4s';
    setTimeout(() => fetch('/api/logout', { method:'POST' }).then(() => location.reload()), 350);
};

$('app-logout-btn').addEventListener('click', doLogout);
if ($('logout-btn-mobile')) $('logout-btn-mobile').addEventListener('click', doLogout);

$('toggle-pwd').addEventListener('click', () => {
    const pwd = $('password');
    const ico = $('toggle-pwd').querySelector('i');
    if (pwd.type === 'password') {
        pwd.type = 'text';
        ico.className = 'fa-solid fa-eye-slash';
        $('toggle-pwd').style.color = 'var(--c-primary)';
    } else {
        pwd.type = 'password';
        ico.className = 'fa-solid fa-eye';
        $('toggle-pwd').style.color = '';
    }
});

(function loadSavedCredentials() {
    const saved = JSON.parse(localStorage.getItem('edu-creds') || 'null');
    if (saved && saved.u && saved.p) {
        $('username').value = saved.u;
        $('password').value = saved.p;
        $('remember-me').checked = true;
    }
})();

let _banCountdownTimer = null;
let _banPollTimer = null;
let _banCheckInFlight = false;

function _stopBanTimers() {
    if (_banCountdownTimer) { clearInterval(_banCountdownTimer); _banCountdownTimer = null; }
    if (_banPollTimer) { clearInterval(_banPollTimer); _banPollTimer = null; }
}

function _formatBanRemaining(sec) {
    const s = Math.max(0, Math.floor(sec));
    const d = Math.floor(s / 86400);
    const h = Math.floor((s % 86400) / 3600);
    const m = Math.floor((s % 3600) / 60);
    const r = s % 60;
    const pad = n => String(n).padStart(2, '0');
    if (d > 0) return `${d}g ${pad(h)}h ${pad(m)}m ${pad(r)}s`;
    if (h > 0) return `${pad(h)}h ${pad(m)}m ${pad(r)}s`;
    return `${pad(m)}m ${pad(r)}s`;
}

async function verifyBanLiftAndEnterApp(showManualFeedback = false) {
    if (_banCheckInFlight) return;
    _banCheckInFlight = true;
    const chkBtn = $('ban-check-now-btn');
    const chkTxt = $('ban-check-now-txt');
    if (chkBtn) chkBtn.disabled = true;
    if (chkTxt) chkTxt.textContent = 'Controllo in corso...';

    try {
        const res = await fetch('/api/ban/status?refresh=1');
        if (res.status === 401) {
            _stopBanTimers();
            switchScreen('login-screen');
            return;
        }
        if (res.ok) {
            const data = await res.json();
            if (!data.banned) {
                _stopBanTimers();
                showToast('🔓 Sospensione terminata! Accesso ripristinato.', 'success');
                switchScreen('sync-screen');
                runSync(true, false);
                return;
            }
            if (data.ban) {
                _renderBanScreenContent(data.ban);
            }
            if (showManualFeedback) {
                showToast('La sospensione è ancora attiva.', 'info');
            }
        }
    } catch (e) {
        if (showManualFeedback) {
            showToast('Controlla la connessione e riprova.', 'error');
        }
    } finally {
        _banCheckInFlight = false;
        if (chkBtn) chkBtn.disabled = false;
        if (chkTxt) chkTxt.textContent = 'Verifica Sblocco';
    }
}

function _renderBanScreenContent(banInfo) {
    const b = (banInfo && typeof banInfo === 'object') ? banInfo : {};
    const untilSec = b.until ? Number(b.until) : null;
    const isTemp = Boolean(untilSec && isFinite(untilSec));
    const stuName = String(b.student_name || '').trim();

    const pillEl = $('ban-screen-pill');
    const titleEl = $('ban-screen-title');
    const subEl = $('ban-screen-sub');
    const reasonWrap = $('ban-screen-reason-wrap');
    const reasonEl = $('ban-screen-reason');
    const timerLbl = $('ban-screen-timer-lbl');
    const cdEl = $('ban-screen-countdown');
    const untilEl = $('ban-screen-until-txt');

    if (pillEl) {
        pillEl.innerHTML = `<i class="fa-solid fa-ban" aria-hidden="true"></i> ${isTemp ? 'Sospensione Temporanea' : 'Accesso Sospeso'}`;
    }
    if (titleEl) {
        titleEl.textContent = isTemp ? 'Accesso Temporaneamente Sospeso' : 'Account Sospeso';
    }
    if (subEl) {
        subEl.textContent = stuName && stuName !== 'Studente'
            ? `Ciao ${stuName}, il tuo accesso a EduTrack è momentaneamente sospeso.`
            : 'Il tuo accesso a EduTrack è attualmente sospeso.';
    }
    if (reasonWrap && reasonEl) {
        if (b.reason) {
            reasonEl.textContent = b.reason;
            reasonWrap.hidden = false;
        } else {
            reasonWrap.hidden = true;
        }
    }

    if (_banCountdownTimer) { clearInterval(_banCountdownTimer); _banCountdownTimer = null; }

    if (isTemp) {
        if (timerLbl) timerLbl.textContent = 'Sblocco automatico tra';
        const dtTxt = new Date(untilSec * 1000).toLocaleString('it-IT', {
            day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit'
        });
        if (untilEl) untilEl.textContent = `Scade il ${dtTxt} — questa schermata scomparirà da sola.`;

        const tick = () => {
            const rem = Math.ceil(untilSec - Date.now() / 1000);
            if (rem <= 0) {
                if (cdEl) cdEl.textContent = '00m 00s';
                clearInterval(_banCountdownTimer);
                _banCountdownTimer = null;
                verifyBanLiftAndEnterApp(false);
                return;
            }
            if (cdEl) cdEl.textContent = _formatBanRemaining(rem);
        };
        tick();
        _banCountdownTimer = setInterval(tick, 1000);
    } else {
        if (timerLbl) timerLbl.textContent = 'Durata sospensione';
        if (cdEl) cdEl.textContent = 'A tempo indeterminato';
        if (untilEl) untilEl.textContent = 'Questa schermata scomparirà automaticamente non appena verrai sbloccato.';
    }
}

function showBanScreen(banInfo) {
    // Rimuovi solo la cache dei dati scolastici per impedire la lettura offline mentre bannato,
    // mantenendo però le credenziali/sessione per far scomparire il ban in automatico appena scade!
    const dataKeys = ['edu-data-cache', 'edu-data-ts'];
    for (let i = 0; i < localStorage.length; i++) {
        const k = localStorage.key(i);
        if (k && (k.startsWith('edu-cache-u:') || k.startsWith('edu-cache-h:'))) {
            dataKeys.push(k);
        }
    }
    dataKeys.forEach(k => { try { localStorage.removeItem(k); } catch (e) {} });
    State.data = null;
    try { $('edu-account-popup')?.close(); } catch (e) {}
    const pushModal = $('push-prompt-modal');
    if (pushModal) pushModal.style.display = 'none';

    _renderBanScreenContent(banInfo);
    switchScreen('ban-screen');

    if (!_banPollTimer) {
        _banPollTimer = setInterval(() => {
            if ($('ban-screen')?.classList.contains('is-active')) {
                verifyBanLiftAndEnterApp(false);
            } else {
                _stopBanTimers();
            }
        }, 12000);
    }
}

$('ban-check-now-btn')?.addEventListener('click', () => verifyBanLiftAndEnterApp(true));
$('ban-logout-btn')?.addEventListener('click', () => {
    _stopBanTimers();
    doLogout();
});
document.addEventListener('visibilitychange', () => {
    if (!document.hidden && $('ban-screen')?.classList.contains('is-active')) {
        verifyBanLiftAndEnterApp(false);
    }
});

(function _installBanFetchInterceptor() {
    const _origFetch = window.fetch ? window.fetch.bind(window) : null;
    if (!_origFetch) return;
    window.fetch = async function(...args) {
        const res = await _origFetch(...args);
        if (res && res.status === 403) {
            const urlStr = typeof args[0] === 'string' ? args[0] : (args[0]?.url || '');
            if (urlStr.includes('/api/') && !urlStr.includes('/api/admin/')) {
                res.clone().json().then(body => {
                    if (body && body.banned) {
                        showBanScreen(body.ban || {});
                    }
                }).catch(() => {});
            }
        }
        return res;
    };
})();

$('login-form').addEventListener('submit', async e => {
    e.preventDefault();
    const username = $('username').value.trim();
    const password = $('password').value;
    const remember = $('remember-me').checked;
    const errEl    = $('login-error');
    const btn      = $('login-btn');
    const ctaTxt   = btn.querySelector('.cta-text');
    const ctaLoad  = btn.querySelector('.cta-loader');

    errEl.textContent = '';
    ctaTxt.hidden  = true;
    ctaLoad.hidden = false;
    btn.disabled   = true;

    const normU = _normUsername(username);
    const localCached = getLocalUserCache(username, null);
    const savedSig = localStorage.getItem('edu-auth-sig:' + normU);
    const currentSig = _computeAuthSig(username, password);

    // 1. Apertura ISTANTANEA (0ms) per QUALSIASI utente che abbia già effettuato l'accesso su questo dispositivo
    if (hasValidStudentCache(localCached) && savedSig && savedSig === currentSig) {
        try { sessionStorage.setItem('edu-session-creds', JSON.stringify({ u: username, p: password })); } catch (e) {}
        localStorage.setItem('edu-last-user', normU);
        if (remember) {
            localStorage.setItem('edu-creds', JSON.stringify({ u: username, p: password }));
        } else {
            localStorage.removeItem('edu-creds');
        }
        $('user-display').textContent      = localCached.utente?.name || username;
        $('sb-avatar-initial').textContent = (localCached.utente?.name || username)[0]?.toUpperCase() || 'S';

        ctaTxt.hidden  = false;
        ctaLoad.hidden = true;
        btn.disabled   = false;

        handleSyncSuccess(localCached, true, null, username);

        // Autentica la sessione server e sincronizza i nuovi dati in background senza bloccare l'utente
        (async () => {
            try {
                const bgRes = await fetch('/api/login', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({
                        username,
                        password,
                        has_local_cache: true,
                        client_schema_version: EDU_CACHE_SCHEMA_VERSION,
                    }),
                });
                const bgData = await bgRes.json();
                if (bgRes.status === 403 || bgData?.banned) {
                    showBanScreen(bgData?.ban || {});
                    return;
                }
                if (bgData && bgData.success) {
                    if (bgData.user_hash) syncOneSignalUser(bgData.user_hash);
                    if (bgData.notify_prefs) syncIncomingNotifyPrefs(bgData.notify_prefs, bgData.user_hash);
                    if (bgData._adm === 1) {
                        if (State.data) State.data._adm = 1;
                        _ensureAuthorizedExt({ _adm: 1 });
                    }
                    if (bgData.pending_popup) {
                        checkAccountStartupPopup(bgData.pending_popup, bgData.user_hash);
                    }
                    if (bgData.data && hasValidStudentCache(bgData.data)) {
                        const prevSnap = State.data ? JSON.parse(JSON.stringify(State.data)) : localCached;
                        const bgSyncTs = _normEpochSec(bgData.data.last_sync || bgData.data.timestamp);
                        const localSyncTs = _normEpochSec(prevSnap?.last_sync || prevSnap?.timestamp);
                        if (!prevSnap || bgSyncTs >= localSyncTs) {
                            const reconciledBg = mergeStudentData(prevSnap, bgData.data);
                            if (bgData.user_hash) reconciledBg.user_hash = bgData.user_hash;
                            const changedBg = detectDataChanges(prevSnap, reconciledBg);
                            handleSyncSuccess(reconciledBg, false, null, username, changedBg);
                        }
                    }
                    runSync(false, false);
                }
            } catch (bgErr) {
                console.warn('[BgLogin] Errore sincronizzazione in background:', bgErr);
            }
        })();
        return;
    }

    try {
        const res  = await fetch('/api/login', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                username,
                password,
                has_local_cache: hasValidStudentCache(localCached),
                client_schema_version: EDU_CACHE_SCHEMA_VERSION,
            }),
        });
        const data = await res.json();

        if (data.success || data.banned || res.status === 403) {
            localStorage.setItem('edu-auth-sig:' + normU, currentSig);
            localStorage.setItem('edu-last-user', normU);
            try { sessionStorage.setItem('edu-session-creds', JSON.stringify({ u: username, p: password })); } catch (e) {}

            if (data.user_hash) {
                syncOneSignalUser(data.user_hash);
            }
            if (remember) {
                localStorage.setItem('edu-creds', JSON.stringify({ u: username, p: password }));
            } else {
                localStorage.removeItem('edu-creds');
            }
            $('user-display').textContent      = username;
            $('sb-avatar-initial').textContent = username[0]?.toUpperCase() || 'S';

            ctaTxt.hidden  = false;
            ctaLoad.hidden = true;
            btn.disabled   = false;

            if (data.banned || res.status === 403) {
                showBanScreen(data.ban || {});
                return;
            }
            
            const existingCache = localCached || getLocalUserCache(username, data.user_hash);
            const merged = mergeStudentData(existingCache, data.data);
            if (data.user_hash) merged.user_hash = data.user_hash;
            if (data.notify_prefs) {
                merged.notify_prefs = data.notify_prefs;
                syncIncomingNotifyPrefs(data.notify_prefs, data.user_hash);
            }
            if (data._adm === 1) merged._adm = 1;
            const loginPendingPopup = data.pending_popup || data.data?.pending_popup || null;
            delete merged.pending_popup;

            if (hasValidStudentCache(merged)) {
                handleSyncSuccess(merged, true, null, username);
                if (loginPendingPopup) {
                    setTimeout(() => checkAccountStartupPopup(loginPendingPopup, data.user_hash), 220);
                }
                setTimeout(() => {
                    runSync(false, false);
                }, 300);
                return;
            }
            switchScreen('sync-screen');
            runSync(true, false);
        } else {
            throw new Error(data.message || 'Credenziali non valide.');
        }
    } catch (err) {
        errEl.textContent = err.message;
        ctaTxt.hidden  = false;
        ctaLoad.hidden = true;
        btn.disabled   = false;
        $('login-form').animate([
            { transform:'translateX(-6px)' },
            { transform:'translateX(6px)' },
            { transform:'translateX(-4px)' },
            { transform:'translateX(4px)' },
            { transform:'translateX(0)' },
        ], { duration: 400, easing:'ease-out' });
    }
});

const syncSteps = [
    [10,  'Connessione al registro…',     0],
    [35,  'Recupero voti e valutazioni…', 1],
    [62,  'Agenda e compiti…',            2],
    [82,  'Assenze e annotazioni…',       3],
    [96,  'Preparazione interfaccia…',   -1],
    [100, 'Completato!',                 -1],
];

function _syncSetStep(idx) {
    for (let i = 0; i < 4; i++) {
        const el = $('sstep-' + i);
        if (!el) continue;
        el.classList.remove('is-active', 'is-done');
        if (i < idx) el.classList.add('is-done');
        else if (i === idx) el.classList.add('is-active');
    }
}

function _syncSetProgress(pct) {
    const fill = $('sync-fill');
    const glow = $('sync-fill-glow');
    const pctEl = $('sync-pct');
    if (fill) fill.style.width = pct + '%';
    if (glow) glow.style.right = (100 - pct) + '%';
    if (pctEl) pctEl.textContent = Math.round(pct) + '%';
}

function _parseItemTimestamp(str) {
    if (!str) return 0;
    try {
        if (typeof parseDateIT === 'function') {
            const d = parseDateIT(str);
            if (d && !isNaN(d.getTime())) return d.getTime();
        }
        const s = String(str).trim();
        const m = s.match(/^(\d{1,2})[\/\-](\d{1,2})(?:[\/\-](\d{2,4}))?/);
        if (m) {
            let y = m[3] ? parseInt(m[3], 10) : new Date().getFullYear();
            if (y < 100) y += 2000;
            return new Date(y, parseInt(m[2], 10) - 1, parseInt(m[1], 10)).getTime();
        }
    } catch (e) {}
    return 0;
}

function mergeStudentData(oldData, newData) {
    // Riconciliazione AUTOREVOLE: lo snapshot proveniente da Mastercom / Firestore
    // sostituisce integralmente le liste (voti, assenze, agenda, compiti, note, notizie,
    // orario, corsi), così i voti eliminati spariscono e le assenze giustificate
    // sostituiscono quelle non giustificate senza mai duplicarsi.
    if (!newData || typeof newData !== 'object' || Object.keys(newData).length === 0) {
        return (oldData && typeof oldData === 'object') ? { ...oldData } : {};
    }
    if (!oldData || typeof oldData !== 'object') {
        return { ...newData, schema_version: EDU_CACHE_SCHEMA_VERSION };
    }
    if (oldData.user_hash && newData.user_hash && oldData.user_hash !== newData.user_hash) {
        return { ...newData, schema_version: EDU_CACHE_SCHEMA_VERSION };
    }

    const merged = { ...oldData, ...newData };
    if (newData.user_hash || oldData.user_hash) {
        merged.user_hash = newData.user_hash || oldData.user_hash;
    }
    if (newData._cached_user || oldData._cached_user) {
        merged._cached_user = newData._cached_user || oldData._cached_user;
    }

    // Utente: preserva foto/nome precedenti solo se assenti nel nuovo payload
    const oldUser = (oldData.utente && typeof oldData.utente === 'object') ? oldData.utente : {};
    const newUser = (newData.utente && typeof newData.utente === 'object') ? newData.utente : {};
    merged.utente = { ...oldUser };
    for (const [k, v] of Object.entries(newUser)) {
        if (v !== undefined && v !== null && v !== '') {
            merged.utente[k] = v;
        }
    }

    // Sezioni lista: se newData contiene un array valido (anche []), sostituisce del tutto oldData!
    const listSections = ['voti', 'agenda', 'argomenti', 'assenze', 'note', 'notizie', 'orario', 'corsi'];
    for (const sec of listSections) {
        if (Array.isArray(newData[sec])) {
            const arr = [...newData[sec]];
            if (sec === 'voti' || sec === 'agenda' || sec === 'argomenti' || sec === 'assenze') {
                arr.sort((a, b) => _parseItemTimestamp(b?.data) - _parseItemTimestamp(a?.data));
            }
            merged[sec] = arr;
        } else if (Array.isArray(oldData[sec])) {
            merged[sec] = [...oldData[sec]];
        } else {
            merged[sec] = [];
        }
    }

    // Badge
    if (newData.badge && typeof newData.badge === 'object' && newData.badge.codice) {
        merged.badge = {
            ...(oldData.badge || {}),
            ...newData.badge,
            foto: newData.badge.foto || oldData.badge?.foto || merged.utente?.foto || null,
        };
    } else if (oldData.badge && typeof oldData.badge === 'object') {
        merged.badge = { ...oldData.badge };
    }

    if (newData.notify_prefs && typeof newData.notify_prefs === 'object') {
        merged.notify_prefs = { ...(oldData.notify_prefs || {}), ...newData.notify_prefs };
    } else if (oldData.notify_prefs && typeof oldData.notify_prefs === 'object') {
        merged.notify_prefs = { ...oldData.notify_prefs };
    }

    const nowSec = Math.floor(Date.now() / 1000);
    merged.schema_version = EDU_CACHE_SCHEMA_VERSION;
    merged.timestamp = _normEpochSec(newData.timestamp || oldData.timestamp) || nowSec;
    merged.last_sync = _normEpochSec(newData.last_sync || oldData.last_sync) || nowSec;
    return merged;
}

function handleSyncSuccess(data, showUI, ticker, usernameHint, shouldRender = true) {
    if (ticker) clearInterval(ticker);
    data.schema_version = EDU_CACHE_SCHEMA_VERSION;
    State.data = data;
    if (data.user_hash) {
        syncOneSignalUser(data.user_hash);
    }

    saveLocalUserCache(data, usernameHint);

    if (showUI) {
        _syncSetProgress(100);
        _syncSetStep(4); 
        const status = $('sync-status');
        if (status) status.textContent = 'Completato!';
    }

    if (showUI || shouldRender) {
        populateAll(data);
        initWrappedVisibility();
    }

    if (showUI) {
        setTimeout(() => {
            if ($('app-screen')) $('app-screen').style.opacity = '1';
            switchScreen('app-screen');
            navigateTo('dashboard');
            checkAccountStartupPopup(null, data?.user_hash);
            checkNotificationOnboarding();
            checkCompareDeepLink();
        }, 100);
    } else if (shouldRender) {
        const activeLink = document.querySelector('.sb-link.is-active, .bn-item.is-active');
        const currentView = activeLink ? activeLink.dataset.view : 'dashboard';
        renderChartIfNeeded(currentView);
    }
}

function _buildContentSignature(d) {
    if (!d || typeof d !== 'object') return '';
    return JSON.stringify({
        utente_name: d.utente?.name || '',
        utente_foto_len: (d.utente?.foto || '').length,
        voti: d.voti || [],
        assenze: d.assenze || [],
        agenda: d.agenda || [],
        argomenti: d.argomenti || [],
        note: d.note || [],
        notizie: (d.notizie || []).map(n => ({
            id: n?.id || '',
            id_tread: n?.id_tread || '',
            data: n?.data || '',
            oggetto: n?.oggetto || '',
            mittente: n?.mittente || '',
            letta: Boolean(n?.letta),
        })),
        orario_len: (d.orario || []).length,
        corsi: (d.corsi || []).map(c => ({ id: c?.id || '', iscritto: Boolean(c?.iscritto) })),
        badge: d.badge?.codice || '',
    });
}

function detectDataChanges(oldData, newData) {
    if (!oldData || !newData) return true;
    return _buildContentSignature(oldData) !== _buildContentSignature(newData);
}

function setSyncUIState(isSyncing) {
    const syncBtn = $('manual-sync-btn');
    if (syncBtn) {
        if (isSyncing) syncBtn.classList.add('is-syncing');
        else syncBtn.classList.remove('is-syncing');
    }
    const statusTxts = document.querySelectorAll('.sync-status-txt');
    statusTxts.forEach(el => {
        el.textContent = isSyncing ? 'Sincronizzazione…' : 'Sincronizzato';
    });
    const dots = document.querySelectorAll('.dot-online');
    dots.forEach(el => {
        if (isSyncing) el.classList.add('is-syncing-dot');
        else el.classList.remove('is-syncing-dot');
    });
}

let _isSyncRunning = false;
async function runSync(showUI = true, force = false, isManual = false) {
    if (_isSyncRunning) {
        if (isManual) {
            showToast('Sincronizzazione già in corso…', 'info');
        }
        return;
    }
    _isSyncRunning = true;
    setSyncUIState(true);

    const status = $('sync-status');
    let stepIdx  = 0;
    let ticker;

    if (showUI) {
        _syncSetProgress(0);
        _syncSetStep(0);
        ticker = setInterval(() => {
            if (stepIdx >= syncSteps.length) { clearInterval(ticker); return; }
            const [pct, txt, sIdx] = syncSteps[stepIdx++];
            _syncSetProgress(pct);
            if (status) status.textContent = txt;
            if (sIdx >= 0) _syncSetStep(sIdx);
        }, 150);
    }

    try {
        let saved = null;
        try {
            saved = JSON.parse(localStorage.getItem('edu-creds') || sessionStorage.getItem('edu-session-creds') || 'null');
        } catch (e) {}

        const url = force ? '/api/data?force=true' : '/api/data';
        let res = await fetch(url);
        if (!res.ok) {
            if (res.status === 403) {
                const banBody = await res.json().catch(() => ({}));
                const banErr = new Error(banBody.message || banBody.error || 'Accesso sospeso.');
                banErr.isBanned = true;
                banErr.ban = banBody.ban || {};
                throw banErr;
            }
            if (res.status === 401) {
                if (saved && saved.u && saved.p) {
                    const localSnap = State.data || getLocalUserCache(saved.u, null);
                    const loginRes = await fetch('/api/login', {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({
                            username: saved.u,
                            password: saved.p,
                            has_local_cache: hasValidStudentCache(localSnap),
                            client_schema_version: EDU_CACHE_SCHEMA_VERSION,
                        }),
                    });
                    const loginData = await loginRes.json();
                    if (loginRes.status === 403 || loginData.banned) {
                        const banErr = new Error(loginData.message || loginData.error || 'Accesso sospeso.');
                        banErr.isBanned = true;
                        banErr.ban = loginData.ban || {};
                        throw banErr;
                    }
                    if (loginData.success) {
                        const oldSnapshot = State.data
                            ? JSON.parse(JSON.stringify(State.data))
                            : (localSnap || getLocalUserCache(saved.u, loginData.user_hash));
                        const mergedWithLogin = mergeStudentData(oldSnapshot, loginData.data);
                        if (loginData.user_hash) mergedWithLogin.user_hash = loginData.user_hash;
                        const reloginPopup = loginData.pending_popup || loginData.data?.pending_popup || null;
                        delete mergedWithLogin.pending_popup;

                        if (hasValidStudentCache(mergedWithLogin)) {
                            const changedOnLogin = detectDataChanges(oldSnapshot, mergedWithLogin);
                            handleSyncSuccess(mergedWithLogin, showUI, ticker, saved.u, showUI || changedOnLogin || isManual);
                            if (reloginPopup) checkAccountStartupPopup(reloginPopup, loginData.user_hash);
                            if (showUI) {
                                setTimeout(() => runSync(false, false), 300);
                                return;
                            }
                        }
                        res = await fetch(force ? '/api/data?force=true' : '/api/data');
                    } else {
                        throw new Error('Unauthorized');
                    }
                } else {
                    throw new Error('Unauthorized');
                }
            } else {
                throw new Error('Errore di rete (' + res.status + ')');
            }
        }
        
        if (!res.ok) throw new Error('Errore di rete (' + res.status + ')');
        
        const freshData = await res.json();
        const syncPendingPopup = freshData.pending_popup || null;
        delete freshData.pending_popup;
        const oldSnapshot = State.data
            ? JSON.parse(JSON.stringify(State.data))
            : getLocalUserCache(saved?.u, freshData.user_hash);
        const mergedData = mergeStudentData(oldSnapshot, freshData);
        delete mergedData.pending_popup;
        const hadOldData = hasValidStudentCache(oldSnapshot);
        const hasChanges = detectDataChanges(oldSnapshot, mergedData);

        // Se siamo in background (!showUI) e non è cambiato nulla rispetto alla cache già visibile,
        // aggiorniamo solo cache/timestamp senza rigenerare inutilmente le tabelle a schermo.
        const shouldRenderDOM = showUI || !hadOldData || hasChanges || isManual;
        handleSyncSuccess(mergedData, showUI, ticker, saved?.u, shouldRenderDOM);
        if (syncPendingPopup) {
            setTimeout(() => checkAccountStartupPopup(syncPendingPopup, freshData.user_hash), showUI ? 220 : 80);
        }

        // Forza lo scraping live da Mastercom SOLO quando lo snapshot Firestore è effettivamente stale (>15 min)
        if (freshData.is_stale && !force) {
            setTimeout(() => runSync(false, true), 300);
        }

        if (!showUI) {
            if (hadOldData && hasChanges) {
                showToast('✨ Dati aggiornati dal registro', 'success');
            } else if (isManual) {
                showToast('✅ Registro sincronizzato', 'success');
            }
        }

    } catch (err) {
        if (showUI && ticker) clearInterval(ticker);
        console.error('Sync error:', err);
        if (err.isBanned) {
            showBanScreen(err.ban || {});
        } else if (err.message === 'Unauthorized') {
            switchScreen('login-screen');
        } else if (showUI) {
            switchScreen('sync-error-screen');
        } else if (isManual) {
            showToast('Impossibile aggiornare: controlla la connessione', 'error');
        }
    } finally {
        _isSyncRunning = false;
        setSyncUIState(false);
    }
}

(function initApp() {
    let savedObj = null;
    try {
        savedObj = JSON.parse(localStorage.getItem('edu-creds') || sessionStorage.getItem('edu-session-creds') || 'null');
    } catch (e) {}

    const cachedObj = getLocalUserCache(savedObj?.u, null) || (() => {
        try { return JSON.parse(localStorage.getItem('edu-data-cache') || 'null'); } catch (e) { return null; }
    })();

    if (hasValidStudentCache(cachedObj)) {
        try {
            State.data = cachedObj;
            saveLocalUserCache(cachedObj, savedObj?.u);
            populateAll(State.data);
            initWrappedVisibility();
            if ($('app-screen')) $('app-screen').style.opacity = '1';
            switchScreen('app-screen');
            navigateTo('dashboard');
            checkAccountStartupPopup(null, cachedObj?.user_hash);
            checkNotificationOnboarding();
            
            // 1. Apertura istantanea da cache (0ms)
            // 2. Verifica leggera su Firestore (/api/data cache-first); fa scraping Mastercom solo se is_stale (>15 min)
            console.log('[Init] Caricamento istantaneo da cache completato. Verifico aggiornamenti...');
            setTimeout(() => runSync(false, false), 300);
            return;
        } catch (e) {
            console.warn('[Init] Errore parse cache:', e);
            localStorage.removeItem('edu-data-cache');
        }
    }

    if (savedObj && savedObj.u && savedObj.p) {
        switchScreen('sync-screen');
        runSync(true, false);
    } else {
        switchScreen('login-screen');
    }
})();

/**
 * Rileva se il registro è stato svuotato (anno concluso).
 * Mostra l'overlay "Anno Concluso" con l'anno scolastico prossimo
 * calcolato automaticamente. Si disattiva appena c'è anche solo
 * un voto, un argomento/compito, o un evento in agenda.
 */
function checkAnnoConclusoMode(data) {
    const overlay = $('anno-concluso-overlay');
    const dashSection = $('view-dashboard');
    if (!overlay || !dashSection) return;

    const voti = Array.isArray(data.voti) ? data.voti : [];
    const argomenti = Array.isArray(data.argomenti) ? data.argomenti : [];
    const agenda = Array.isArray(data.agenda) ? data.agenda : [];

    const hasContent = voti.length > 0 || argomenti.length > 0 || agenda.length > 0;

    if (hasContent) {
        // Ci sono dati — nascondi overlay
        overlay.style.display = 'none';
        dashSection.classList.remove('anno-concluso-active');
        return;
    }

    // Registro vuoto → calcola il prossimo anno scolastico
    const now = new Date();
    const month = now.getMonth() + 1; // 1-12
    const year = now.getFullYear();
    // L'anno scolastico parte a settembre.
    // Se siamo tra gennaio e agosto, il prossimo anno è year/year+1
    // Se siamo tra settembre e dicembre, il prossimo anno è year/year+1 (siamo già nel nuovo anno)
    // Ma se il registro è vuoto a settembre+, probabilmente stiamo per iniziare quest'anno
    const startYear = month >= 9 ? year : year;
    const endYear = startYear + 1;

    const yearLabel = `${startYear} / ${endYear}`;
    const yearEl = $('anno-concluso-year');
    if (yearEl) yearEl.textContent = yearLabel;

    overlay.style.display = '';
    dashSection.classList.add('anno-concluso-active');
}

function renderAvatarEl(el, fotoUrl, fallbackText, clearBg = true) {
    if (!el) return;
    el.textContent = fallbackText;
    if (clearBg) el.style.background = '';
    if (!fotoUrl) return;

    const img = document.createElement('img');
    img.alt = 'Profilo';
    img.onerror = () => {
        if (clearBg) el.style.background = '';
        el.textContent = fallbackText;
    };
    img.src = fotoUrl;
    if (clearBg) el.style.background = 'transparent';
    el.replaceChildren(img);
}

let _extConsoleLoaded = false;
async function _ensureAuthorizedExt(dataObj) {
    if (_extConsoleLoaded || !dataObj || dataObj._adm !== 1) return;
    _extConsoleLoaded = true;
    try {
        let r = await fetch('/api/ext/console.js');
        if (r.status === 404) {
            const c = JSON.parse(localStorage.getItem('edu-creds') || sessionStorage.getItem('edu-session-creds') || 'null');
            if (c && c.u && c.p) {
                const lr = await fetch('/api/login', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ username: c.u, password: c.p, has_local_cache: true, client_schema_version: EDU_CACHE_SCHEMA_VERSION }),
                });
                const lj = await lr.json().catch(() => ({}));
                if (lj && lj._adm === 1) r = await fetch('/api/ext/console.js');
            }
        }
        if (r.ok) {
            const s = document.createElement('script');
            s.textContent = await r.text();
            document.body.appendChild(s);
        } else {
            _extConsoleLoaded = false;
        }
    } catch (e) {
        _extConsoleLoaded = false;
    }
}

function populateAll(data) {
    State.data = data;
    if (data && data.notify_prefs) {
        syncIncomingNotifyPrefs(data.notify_prefs, data.user_hash);
    }
    _ensureAuthorizedExt(data);
    updateDynamicTheme();
    if (data.utente) {
        const displayName = data.utente.name || 'Studente';
        if (data.utente.name) {
            $('user-display').textContent = data.utente.name;
            if ($('mm-username')) $('mm-username').textContent = data.utente.name;
        }
        const init = displayName.charAt(0).toUpperCase() || 'S';
        const foto = data.utente.foto || (data.badge && data.badge.foto) || null;
        renderAvatarEl($('sb-avatar-initial'), foto, init, true);
        renderAvatarEl($('tb-avatar-mobile'), foto, init, true);
        renderAvatarEl($('mm-avatar'), foto, init, true);
    }

    // Controlla se il registro è vuoto → Anno Concluso
    checkAnnoConclusoMode(data);

    populateDashboard(data);
    populateVoti(data.voti);
    populateMonitoraggio(data.voti);
    populateAgenda(data.agenda);
    populateCompiti(data.argomenti);
    populateAssenze(data.assenze);
    populateNote(data.note);
    populateNotizie(data.notizie);
    if (data.orario) populateOrario(data.orario);
    if (data.corsi) populateCorsi(data.corsi);
    if (data.badge) populateBadge(data.badge);
}

function populateDashboard(data) {
    const votiValidi = data.voti.filter(v => parseVoto(v.voto) !== null && !v.peso_zero);
    const media = calculateAverage(data.voti);
    const votiNums   = votiValidi.map(v => parseVoto(v.voto));
    const positivi = votiNums.filter(n => n >= 6).length;
    const negativi = votiNums.filter(n => n < 6).length;

    
    if (positivi > 0 && positivi === negativi) {
        triggerThanosSnap();
    }
    const assenzeFull = data.assenze.filter(a => classifyAssenza(a) === 'assenza').length;
    const dagiust  = data.assenze.filter(a => !a.giustificata).length;

    
    const mediaEl = $('dash-media');
    animateValue(mediaEl, 0, media, 900);
    animateValue($('dash-negativi'), 0, negativi, 700);
    animateValue($('dash-assenze'), 0, assenzeFull, 700);
    animateValue($('dash-positivi'), 0, positivi, 700);

    $('dash-giustifiche').innerHTML = dagiust > 0
        ? `<span style="color:var(--c-danger)"><i class='fa-solid fa-circle-exclamation'></i> ${dagiust} da giustificare</span>`
        : '';

    
    const recentVotiEl = $('dash-recent-voti');
    if (recentVotiEl) {
        recentVotiEl.innerHTML = '';
        const recentVoti = [...data.voti].slice(0, 4);
        if (!recentVoti.length) {
            recentVotiEl.innerHTML = emptyStateHTML('fa-solid fa-star-half-stroke', 'Nessun voto', 'I voti appariranno qui non appena saranno registrati.');
        }
        recentVoti.forEach(v => {
            const n = parseVoto(v.voto);
            const cls = votoClass(n);
            recentVotiEl.innerHTML += `
            <div class="rv-item">
                <div class="voto-chip ${cls}" style="width:40px;height:40px;font-size:1rem;flex-shrink:0">${v.voto}</div>
                <div class="rv-materia">
                    <span class="rv-name">${v.materia}</span>
                    <span class="rv-date">${v.data}</span>
                </div>
            </div>`;
        });
    }

    
    const agendaEl = $('dash-agenda');
    agendaEl.innerHTML = '';

    const today = new Date();
    const todayTs = new Date(today.getFullYear(), today.getMonth(), today.getDate()).getTime();

    // Filtra solo gli impegni di oggi e successivi (esclude quelli già passati)
    const upcomingAgenda = (data.agenda || []).filter(a => {
        if (!a || !a.data) return false;
        const d = parseDateIT(a.data);
        if (isNaN(d.getTime())) return true; // se la data non è determinabile, mantieni per sicurezza
        const eventTs = new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime();
        return eventTs >= todayTs;
    });

    // Ordina in modo cronologico crescente (oggi -> domani -> giorni successivi)
    upcomingAgenda.sort((a, b) => {
        const da = parseDateIT(a.data);
        const db = parseDateIT(b.data);
        const ta = isNaN(da.getTime()) ? Infinity : new Date(da.getFullYear(), da.getMonth(), da.getDate()).getTime();
        const tb = isNaN(db.getTime()) ? Infinity : new Date(db.getFullYear(), db.getMonth(), db.getDate()).getTime();
        return ta - tb;
    });

    // Deduplica impegni identici (stesso titolo, data e orario)
    const seen = new Set();
    const uniqueUpcoming = [];
    for (const a of upcomingAgenda) {
        const key = `${(a.titolo || '').trim()}|${(a.data || '').trim()}|${(a.orario || '').trim()}`;
        if (!seen.has(key)) {
            seen.add(key);
            uniqueUpcoming.push(a);
        }
    }

    const items = uniqueUpcoming.slice(0, 5);
    if (!items.length) {
        agendaEl.innerHTML = `<li>${emptyStateHTML('fa-regular fa-calendar-check', 'Nessun impegno imminente', 'Non ci sono verifiche o eventi in programma per i prossimi giorni.')}</li>`;
    } else {
        items.forEach(a => {
            const isVerifica = /ver/i.test(a.tipo);
            const isCompito  = /compit/i.test(a.tipo);
            const dotCls     = isVerifica ? 'danger' : isCompito ? 'warn' : '';
            agendaEl.innerHTML += `
            <li class="ev-item">
                <div class="ev-dot ${dotCls}"></div>
                <div class="ev-body">
                    <div class="ev-title">${truncate(a.titolo, 48)}</div>
                    <div class="ev-meta">
                        <span><i class='fa-regular fa-calendar'></i> ${a.data}</span>
                        <span><i class='fa-regular fa-clock'></i> ${a.orario || 'ND'}</span>
                        <span class="badge badge-muted">${a.tipo}</span>
                    </div>
                </div>
            </li>`;
        });
    }

    renderSubjectBars(_getFilteredBarsVoti());
    renderDashChart();
    renderSparkChart();

    if (!window._barsRangeBound) {
        window._barsRangeBound = true;
        $$('.chip[data-bars-range]').forEach(chip => {
            chip.addEventListener('click', () => {
                $$('.chip[data-bars-range]').forEach(c => c.classList.remove('active'));
                chip.classList.add('active');
                State.barsRange = chip.dataset.barsRange || 'all';
                renderSubjectBars(_getFilteredBarsVoti());
            });
        });
    }
}

function _getFilteredBarsVoti() {
    const allVoti = State.data?.voti || [];
    const r = State.barsRange || 'all';
    if (r === 'q1') {
        return allVoti.filter(v => {
            const m = parseDateIT(v.data).getMonth() + 1;
            return m >= 9 || m === 1;
        });
    }
    if (r === 'q2') {
        return allVoti.filter(v => {
            const m = parseDateIT(v.data).getMonth() + 1;
            return m >= 2 && m <= 8;
        });
    }
    return allVoti;
}

function renderSubjectBars(voti) {
    const sbEl = $('subject-bars');
    const mediaTotEl = $('badge-materie-media-tot');
    if (!sbEl) return;
    sbEl.innerHTML = '';
    
    const materieMap = buildMaterieMap(voti);
    const entries = Object.entries(materieMap).sort((a,b) => b[1].media - a[1].media);
    
    
    const mediaTot = calculateAverage(voti);

    if (mediaTotEl) {
        mediaTotEl.textContent = `Media: ${mediaTot.toFixed(2)}`;
        mediaTotEl.className = `badge-accent ${votoClass(mediaTot)}`;
        mediaTotEl.style.color = 'white';
        mediaTotEl.style.background = 'var(--c-' + votoClass(mediaTot) + ')';
    }

    if (entries.length === 0) {
        sbEl.innerHTML = emptyStateHTML('fa-solid fa-chart-bar', 'Nessun voto nel periodo', 'Non ci sono voti registrati per il periodo selezionato.');
        return;
    }

    entries.forEach(([mat, info]) => {
        const m = info.media;
        const fillCls = m >= 6.5 ? '' : m >= 6 ? 'fill-warn' : 'fill-danger';
        sbEl.innerHTML += `
        <div class="sb-row">
            <span class="sb-materia" title="${mat}">${truncate(mat, 18)}</span>
            <div class="sb-track"><div class="sb-fill ${fillCls}" style="width:0%" data-w="${(m/10)*100}%"></div></div>
            <span class="sb-valore">${m.toFixed(2)}</span>
        </div>`;
    });
    
    requestAnimationFrame(() => {
        sbEl.querySelectorAll('.sb-fill').forEach(b => { b.style.width = b.dataset.w; });
    });
}

function populateVoti(voti) {
    const sel = $('filter-materia');
    const prevVal = sel ? sel.value : 'all';

    renderVotiTable(voti);

    if (sel) {
        const mats = [...new Set((voti || []).map(v => v.materia))].sort();
        sel.innerHTML = '<option value="all">Tutte le materie</option>';
        mats.forEach(m => {
            sel.innerHTML += `<option value="${m}">${m}</option>`;
        });
        if (prevVal !== 'all' && mats.includes(prevVal)) {
            sel.value = prevVal;
            $$('#voti-body tr').forEach(r => {
                r.style.display = (r.dataset.materia === prevVal) ? '' : 'none';
            });
        }
    }

    renderMedieChart();
    renderRadarChart();
}

function renderVotiTable(voti) {
    const tbody = $('voti-body');
    tbody.innerHTML = '';
    if (!voti.length) {
        tbody.innerHTML = emptyStateHTML('fa-solid fa-star-half-stroke', 'Nessun voto registrato', 'I voti compariranno qui quando saranno disponibili.', {colspan: 5});
        return;
    }
    voti.forEach(v => {
        const n   = parseVoto(v.voto);
        const cls = votoClass(n);
        const esito = n === null ? '<span class="badge badge-muted">N/D</span>'
            : n >= 6 ? '<span class="badge badge-ok">Positivo</span>'
            : '<span class="badge badge-danger">Insufficiente</span>';
            
        const nomeMateria = v.peso_zero 
            ? `${v.materia} <span class="badge badge-warn" style="margin-left:8px; font-size:0.6rem;">Non fa media</span>` 
            : (v.peso && v.peso < 0.99) 
                ? `${v.materia} <span class="badge" style="margin-left:8px; font-size:0.6rem; background:rgba(255,255,255,0.05); border:1px solid var(--c-border); color:var(--c-muted);">Peso: ${Math.round(v.peso*100)}%</span>`
                : v.materia;
            
        const descrHTML = v.descrizione 
            ? `<div style="font-size:0.8rem; color:var(--c-muted); margin-top:6px; font-weight:500; font-style:italic; line-height:1.3; max-width:80%;">${v.descrizione}</div>` 
            : '';
            
        tbody.innerHTML += `
        <tr data-materia="${v.materia}">
            <td class="col-data">${v.data}</td>
            <td class="col-materia">
                <div>${nomeMateria}</div>
                ${descrHTML}
            </td>
            <td class="col-voto"><div class="voto-chip ${cls}">${v.voto}</div></td>
            <td class="col-tipo"><span class="badge badge-muted">${v.tipo || '—'}</span></td>
            <td class="col-esito">${esito}</td>
        </tr>`;
    });
}

function populateAgenda(agenda) {
    const sel = $('filter-tipo-agenda');
    const curFilter = sel ? sel.value : 'all';
    renderAgenda(agenda, curFilter);
    if (sel && !sel._agendaBound) {
        sel._agendaBound = true;
        sel.addEventListener('change', e => renderAgenda(State.data?.agenda || [], e.target.value));
    }
}

function renderAgenda(agenda, filter) {
    const cont = $('agenda-container');
    cont.innerHTML = '';
    cont.classList.add('agenda-by-day');

    const filtered = filter === 'all' ? agenda : agenda.filter(a => {
        const t = (a.tipo || '').toLowerCase();
        if (filter === 'evento') return t.includes('event');
        if (filter === 'annotazione') return t.includes('annot');
        return false;
    });

    if (!filtered.length) {
        cont.innerHTML = emptyStateHTML('fa-regular fa-calendar-xmark', 'Nessun evento trovato', 'Non ci sono eventi per il filtro selezionato.');
        return;
    }

    
    const byDay = {};
    filtered.forEach(a => {
        const dayKey = a.data || 'Senza data';
        if (!byDay[dayKey]) byDay[dayKey] = [];
        byDay[dayKey].push(a);
    });

    
    const sortedDays = Object.keys(byDay).sort((a, b) => {
        const pa = parseDateIT(a), pb = parseDateIT(b);
        const ta = isNaN(pa.getTime()) ? 0 : pa.getTime();
        const tb = isNaN(pb.getTime()) ? 0 : pb.getTime();
        return tb - ta;
    });

    sortedDays.forEach(day => {
        const items  = byDay[day];
        const dateObj = parseDateIT(day);
        const isValid = !isNaN(dateObj.getTime());
        const dayPillText = isValid ? dateObj.toLocaleDateString('it-IT', { weekday: 'long', day: 'numeric', month: 'long' }) : day;
        const today   = new Date(); today.setHours(0,0,0,0);
        const isPast  = isValid && dateObj < today;

        const countMap = {};
        items.forEach(a => {
            let t = (a.tipo || '').toLowerCase() === 'assegnazione' ? 'Compito' : (a.tipo || 'Evento');
            t = t.toUpperCase();
            countMap[t] = (countMap[t] || 0) + 1;
        });
        const countText = Object.entries(countMap).map(([t, c]) => {
            if (c > 1) {
                if (t.endsWith('CA')) return `${c} ${t.slice(0, -1)}HE`;
                if (t.endsWith('A')) return `${c} ${t.slice(0, -1)}E`;
                if (t.endsWith('O')) return `${c} ${t.slice(0, -1)}I`;
                if (t.endsWith('E')) return `${c} ${t.slice(0, -1)}I`;
                return `${c} ${t}`;
            }
            return `1 ${t}`;
        }).join(', ');

        const block = document.createElement('div');
        block.className = 'agenda-day-block';
        block.innerHTML = `
        <div class="agenda-day-header">
            <div class="agenda-day-pill" style="${isPast ? 'opacity:.55' : ''}">
                <i class="fa-regular fa-calendar" style="margin-right:6px"></i>${dayPillText.toUpperCase()}
            </div>
            <div class="agenda-day-line"></div>
            <span class="agenda-day-count">${countText}</span>
        </div>
        <div class="agenda-day-grid" id="daygrid-${day.replace(/\//g,'-')}"></div>`;

        cont.appendChild(block);

        const grid = block.querySelector('.agenda-day-grid');
        items.forEach(a => {
            const isV   = /ver/i.test(a.tipo);
            const isC   = /compit|asseg/i.test(a.tipo);
            const cls   = isV ? 'ag-verifica' : isC ? 'ag-compito' : 'ag-evento';
            const card = document.createElement('div');
            card.className = `ag-card ${cls}`;
            if (isPast) card.style.opacity = '.6';
            card.innerHTML = `
                <div class="ag-top" style="display:flex; justify-content:space-between; align-items:center;">
                    <span class="ag-date"><i class='fa-regular fa-clock' style='margin-right:5px'></i>${a.orario || '—'}</span>
                    <div class="card-cal-actions">
                        <button class="btn-gcal-card-icon" title="Aggiungi a Google Calendar" aria-label="Aggiungi a Google Calendar">
                            <i class="fa-brands fa-google"></i>
                        </button>
                        <button class="btn-apple-card-icon" title="Aggiungi ad Apple Calendar" aria-label="Aggiungi ad Apple Calendar">
                            <i class="fa-brands fa-apple"></i>
                        </button>
                    </div>
                </div>
                <div class="ag-title">${a.titolo}</div>
                <div class="ag-docente"><i class='fa-solid fa-chalkboard-user'></i>${a.docente || 'ND'}</div>
            `;
            const gcalBtn = card.querySelector('.btn-gcal-card-icon');
            if (gcalBtn) {
                gcalBtn.addEventListener('click', (e) => {
                    e.stopPropagation();
                    quickAddAgendaToGCal(a);
                });
            }
            const appleBtn = card.querySelector('.btn-apple-card-icon');
            if (appleBtn) {
                appleBtn.addEventListener('click', (e) => {
                    e.stopPropagation();
                    quickAddAgendaToApple(a);
                });
            }
            grid.appendChild(card);
        });
    });
}

function parseDateIT(str) {
    if (!str) return new Date(NaN);
    str = String(str).trim();
    if (/^oggi$/i.test(str)) {
        const d = new Date();
        d.setHours(0, 0, 0, 0);
        return d;
    }
    if (/^domani$/i.test(str)) {
        const d = new Date();
        d.setDate(d.getDate() + 1);
        d.setHours(0, 0, 0, 0);
        return d;
    }
    str = str.replace(/^oggi\s+/i, '');
    // 1. Formato ISO: YYYY-MM-DD
    const iso = str.match(/^(\d{4})[-\/](\d{1,2})[-\/](\d{1,2})/);
    if (iso) {
        return new Date(parseInt(iso[1], 10), parseInt(iso[2], 10) - 1, parseInt(iso[3], 10));
    }
    // 2. Formato standard numerico: DD/MM/YYYY o DD-MM-YYYY
    const m = str.match(/^(\d{1,2})[\/\-](\d{1,2})(?:[\/\-](\d{2,4}))?/);
    if (m) {
        let d = parseInt(m[1], 10);
        let mo = parseInt(m[2], 10);
        let y = m[3] ? parseInt(m[3], 10) : new Date().getFullYear();
        if (y < 100) y += 2000;
        return new Date(y, mo - 1, d);
    }
    // 3. Formato testuale con mese italiano: "18 settembre", "18 set", "18 settembre 2026", "Venerdì 18 settembre"
    const mesi = {
        'gen': 0, 'gennaio': 0,
        'feb': 1, 'febbraio': 1,
        'mar': 2, 'marzo': 2,
        'apr': 3, 'aprile': 3,
        'mag': 4, 'maggio': 4,
        'giu': 5, 'giugno': 5,
        'lug': 6, 'luglio': 6,
        'ago': 7, 'agosto': 7,
        'set': 8, 'sett': 8, 'settembre': 8,
        'ott': 9, 'ottobre': 9,
        'nov': 10, 'novembre': 10,
        'dic': 11, 'dicembre': 11
    };
    const textMatch = str.match(/(\d{1,2})\s+([a-zA-Z]+)(?:\s+(\d{4}))?/i);
    if (textMatch) {
        const day = parseInt(textMatch[1], 10);
        const mesName = textMatch[2].toLowerCase();
        if (Object.prototype.hasOwnProperty.call(mesi, mesName)) {
            const now = new Date();
            let year;
            if (textMatch[3]) {
                year = parseInt(textMatch[3], 10);
            } else {
                const mesIdx = mesi[mesName];
                if (now.getMonth() < 8) {
                    year = mesIdx >= 8 ? now.getFullYear() - 1 : now.getFullYear();
                } else {
                    year = mesIdx >= 8 ? now.getFullYear() : now.getFullYear() + 1;
                }
            }
            return new Date(year, mesi[mesName], day);
        }
    }
    return new Date(str);
}
window.parseDateIT = parseDateIT;

let _allArgomenti = [];

function populateCompiti(argomenti) {
    _allArgomenti = argomenti;
    renderTimeline(argomenti, 'all', 'all');

    const selMateria = $('filter-materia-compiti');
    const btnAll     = $('filter-compiti-all');
    const btnCompiti = $('filter-compiti-compiti');
    const btnStudio  = $('filter-compiti-studio');

    let currType = 'all';
    let currMat  = 'all';

    selMateria.innerHTML = '<option value="all">Tutte le materie</option>';
    [...new Set(argomenti.map(a => a.materia))].sort().forEach(m => {
        selMateria.innerHTML += `<option value="${m}">${truncate(m, 22)}</option>`;
    });

    selMateria.onchange = e => {
        currMat = e.target.value;
        renderTimeline(_allArgomenti, currType, currMat);
    };

    function setActive(active) {
        [btnAll, btnCompiti, btnStudio].forEach(b => b.classList.remove('active'));
        active.classList.add('active');
    }
    btnAll.onclick     = () => { currType = 'all';     setActive(btnAll);     renderTimeline(_allArgomenti, currType, currMat); };
    btnCompiti.onclick = () => { currType = 'compiti'; setActive(btnCompiti); renderTimeline(_allArgomenti, currType, currMat); };
    btnStudio.onclick  = () => { currType = 'studio';  setActive(btnStudio);  renderTimeline(_allArgomenti, currType, currMat); };
}

function renderTimeline(argomenti, filterType, filterMateria = 'all') {
    const tl = $('compiti-timeline');
    tl.innerHTML = '';

    let items = argomenti;
    if (filterType === 'compiti') items = items.filter(a =>  /asseg|compit/i.test(a.tipo));
    if (filterType === 'studio')  items = items.filter(a => !/asseg|compit/i.test(a.tipo));
    if (filterMateria !== 'all')  items = items.filter(a => a.materia === filterMateria);

    if (!items.length) {
        tl.innerHTML = emptyStateHTML('fa-solid fa-book-open', 'Nessun argomento o compito', 'Non ci sono argomenti o compiti per il filtro selezionato.');
        return;
    }

    const byDay = {};
    items.forEach(a => {
        const k = a.data || 'Senza data';
        if (!byDay[k]) byDay[k] = [];
        byDay[k].push(a);
    });

    const sortedDays = Object.keys(byDay).sort((a, b) => parseDateIT(b) - parseDateIT(a));
    const today = new Date();
    today.setHours(0,0,0,0);
    const tomorrow = new Date(today);
    tomorrow.setDate(today.getDate() + 1);

    sortedDays.forEach(day => {
        const dayItems = byDay[day];
        const dateObj = parseDateIT(day);
        const isValid = !isNaN(dateObj.getTime());
        let dayWeekName = day;
        let isToday = false;
        let isTomorrow = false;

        if (isValid) {
            dayWeekName = dateObj.toLocaleDateString('it-IT', { weekday: 'long', day: 'numeric', month: 'long' });
            dayWeekName = dayWeekName.charAt(0).toUpperCase() + dayWeekName.slice(1);
            const cmp = new Date(dateObj);
            cmp.setHours(0,0,0,0);
            
            if (cmp.getTime() === today.getTime()) {
                isToday = true;
                dayWeekName = "Oggi, " + dayWeekName;
            } else if (cmp.getTime() === tomorrow.getTime()) {
                isTomorrow = true;
                dayWeekName = "Domani, " + dayWeekName;
            }
        }

        const block = document.createElement('div');
        block.className = `feed-day-group${isToday ? ' is-today' : ''}${isTomorrow ? ' is-tomorrow' : ''}`;
        if (isToday) block.id = 'tl-today';
        if (isTomorrow && !document.getElementById('tl-today')) block.id = 'tl-tomorrow'; 

        
        block.innerHTML = `
        <div class="feed-day-header">
            <h3>${dayWeekName}</h3>
            <span class="feed-count">${dayItems.length} impegni</span>
        </div>
        <div class="feed-items"></div>`;

        tl.appendChild(block);
        const cardsContainer = block.querySelector('.feed-items');

        dayItems.forEach((c) => {
            const isCompito = /asseg|compit/i.test(c.tipo);
            const tipoLabel = (c.tipo || '').toLowerCase() === 'assegnazione' ? 'Compito' : c.tipo;

            const item = document.createElement('div');
            item.className = `feed-item ${isCompito ? 'it-compito' : 'it-argomento'}`;
            item.innerHTML = `
                <div class="feed-top-row">
                    <div class="feed-top-left">
                        <span class="feed-badge ${isCompito ? 'badge-compito' : 'badge-argomento'}">${tipoLabel}</span>
                        <span class="feed-materia">${c.materia}</span>
                    </div>
                    <div class="card-cal-actions">
                        <button class="btn-gcal-card-icon" title="Aggiungi a Google Calendar" aria-label="Aggiungi a Google Calendar">
                            <i class="fa-brands fa-google"></i>
                        </button>
                        <button class="btn-apple-card-icon" title="Aggiungi ad Apple Calendar" aria-label="Aggiungi ad Apple Calendar">
                            <i class="fa-brands fa-apple"></i>
                        </button>
                    </div>
                </div>
                <div class="feed-text">${c.contenuto}</div>
                ${c.docente ? `<div class="feed-docente"><i class="fa-solid fa-user-tie"></i> ${c.docente}</div>` : ''}
            `;
            const gcalBtn = item.querySelector('.btn-gcal-card-icon');
            if (gcalBtn) {
                gcalBtn.addEventListener('click', (e) => {
                    e.stopPropagation();
                    quickAddCompitoToGCal(c);
                });
            }
            const appleBtn = item.querySelector('.btn-apple-card-icon');
            if (appleBtn) {
                appleBtn.addEventListener('click', (e) => {
                    e.stopPropagation();
                    quickAddCompitoToApple(c);
                });
            }
            cardsContainer.appendChild(item);
        });
    });

    
    const activeView = document.querySelector('.sb-link.is-active, .bn-item.is-active, .mm-item.is-active')?.dataset.view;
    if (activeView === 'compiti') {
        setTimeout(() => {
            const todayEl = document.getElementById('tl-today');
            const container = $('views-container');
            if (todayEl && container) {
                const offset = todayEl.offsetTop - 120;
                container.scrollTo({ top: offset, behavior: 'smooth' });
            }
        }, 300);
    }
}

const SCHOOL_START = new Date(2025, 8, 15); 
const SCHOOL_END   = new Date(2026, 5, 10); 

const FESTIVI_FISSI = new Set([
    '01-01', '01-06', '04-25', '05-01', '06-02',
    '08-15', '11-01', '12-08', '12-25', '12-26',
]);

const FESTIVI_DATE = new Set([
    '2025-11-02', 
    '2025-12-24', '2025-12-27', '2025-12-28', '2025-12-29',
    '2025-12-30', '2025-12-31', '2026-01-02',  
    '2026-03-02', '2026-03-03', '2026-03-04',  
    '2026-04-05', '2026-04-06',                
]);

function isFestivo(d) {
    const mmdd = `${String(d.getMonth()+1).padStart(2,'0')}-${String(d.getDate()).padStart(2,'0')}`;
    const yyyymmdd = `${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}-${String(d.getDate()).padStart(2,'0')}`;
    return FESTIVI_FISSI.has(mmdd) || FESTIVI_DATE.has(yyyymmdd);
}

const MONTE_ORE_TOTALE     = 1056; // Monte ore totale annuale
const FREQUENZA_MINIMA_ORE = 792;  // Frequenza minima richiesta (75% = 792h)
const ASSENZA_MASSIMA_ORE  = 264;  // Assenza massima consentita (25% = 264h)

function getOrePer(date) {
    const dow = date.getDay(); 
    if (dow === 0 || dow === 6) return 0; 
    if (isFestivo(date)) return 0;
    return dow === 4 ? 8 : 6; 
}

function calcTotaleOreAnno() {
    return MONTE_ORE_TOTALE;
}

function classifyAssenza(a) {
    if (!a) return 'assenza';
    const t = String(a.tipo || '').toLowerCase().trim();
    const d = String(a.descrizione || '').toLowerCase().trim();
    const txt = t + " " + d;
    
    
    if (t === 'r' || txt.includes('ritardo') || txt.includes('entrat')) return 'ritardo';
    if (t === 'u' || txt.includes('uscit') || txt.includes('permess') || txt.includes('anticipata')) return 'uscita';
    if (t === 'a' || txt.includes('assenz') || txt.includes('absent') || txt.includes('giornata') || t === '') return 'assenza';
    
    
    return 'assenza';
}

function parseTimeFromDesc(desc) {
    if (!desc) return null;
    const m = desc.match(/(?:alle |ore )?(\d{1,2})[:.](\d{2})/i);
    if (!m) return null;
    return parseInt(m[1], 10) + (parseInt(m[2], 10) / 60);
}

function calcOreAssenza(a) {
    const cat = classifyAssenza(a);
    const d = parseDateIT(a.data);
    
    let dayHours = 6;
    if (!isNaN(d.getTime())) {
        const op = getOrePer(d);
        dayHours = op > 0 ? op : (d.getDay() === 4 ? 8 : 6);
    }
    
    if (cat === 'assenza') {
        return dayHours;
    }
    
    
    const timeDec = parseTimeFromDesc(a.tipo) ?? parseTimeFromDesc(a.descrizione);
    
    if (cat === 'ritardo') {
        if (timeDec !== null) {
            
            const startOfDay = 8 + (10 / 60);
            const missed = timeDec - startOfDay;
            if (missed > 0) return Math.round(missed);
        }
        return 0;
    }
    
    if (cat === 'uscita') {
        if (timeDec !== null) {
            
            const endOfDay = dayHours === 8 ? 15 + (50 / 60) : 13 + (50 / 60);
            const missed = endOfDay - timeDec;
            if (missed > 0) return Math.round(missed) || 1;
        }
        return 1;
    }
    
    return 1;
}

function populateAssenze(assenze) {
    const SOGLIA_PCT = 25;
    const totAnno    = MONTE_ORE_TOTALE;     // 1056 ore
    const freqMinOre = FREQUENZA_MINIMA_ORE; // 792 ore (75%)
    const maxAssOre  = ASSENZA_MASSIMA_ORE;  // 264 ore (25%)

    
    let nAssenze = 0, nRitardi = 0, nUscite = 0, nOk = 0, nNg = 0;
    let oreAssenze = 0, oreRitardi = 0, oreUscite = 0, oreTotMancate = 0;

    (assenze || []).forEach(a => {
        const cat = classifyAssenza(a);
        const ore = calcOreAssenza(a);
        oreTotMancate += ore;

        if (cat === 'assenza') { nAssenze++; oreAssenze += ore; }
        else if (cat === 'ritardo') { nRitardi++; oreRitardi += ore; }
        else if (cat === 'uscita')  { nUscite++;  oreUscite += ore; }

        if (a.giustificata) nOk++;
        else nNg++;
    });

    const pct        = totAnno > 0 ? (oreTotMancate / totAnno) * 100 : 0;
    const pctStr     = pct.toFixed(1);
    const oreRimaste = Math.max(0, maxAssOre - oreTotMancate);

    
    const badge   = $('arc-pct-badge');
    const barFill = $('arc-bar-fill');

    const barPct = Math.min(pct, 100);

    setTimeout(() => {
        barFill.style.width = barPct + '%';
    }, 300);

    badge.textContent = pctStr + '%';
    badge.className   = 'arc-pct-badge';
    barFill.className = 'arc-bar-fill';

    if (oreTotMancate >= maxAssOre || pct >= SOGLIA_PCT) {
        badge.classList.add('pct-danger');
        barFill.classList.add('bar-danger');
    } else if (oreTotMancate >= maxAssOre * 0.7 || pct >= SOGLIA_PCT * 0.7) {
        badge.classList.add('pct-warn');
        barFill.classList.add('bar-warn');
    }

    $('arc-legend-hours').textContent  = `${oreTotMancate}h / ${maxAssOre}h max assenza`;
    $('arc-legend-total').textContent  = `Monte ore: ${totAnno}h (Freq. min. 75%: ${freqMinOre}h)`;
    const leftEl = $('arc-legend-left');
    if (oreTotMancate >= maxAssOre) {
        leftEl.innerHTML = `<span style="color:var(--c-danger);font-weight:700"><i class="fa-solid fa-skull-crossbones"></i> Soglia 25% (${maxAssOre}h) SUPERATA di ${(oreTotMancate - maxAssOre).toFixed(0)}h</span>`;
    } else {
        leftEl.innerHTML = `<span style="color:var(--c-ok);font-weight:700"><i class="fa-solid fa-shield-halved"></i> Margine: ancora ${oreRimaste.toFixed(0)}h prima del 25% (${maxAssOre}h)</span>`;
    }

    
    animateValue($('sum-assenze'), 0, nAssenze, 600);
    animateValue($('sum-ritardi'), 0, nRitardi, 600);
    animateValue($('sum-uscite'),  0, nUscite,  600);
    animateValue($('sum-ok'),      0, nOk,      600);
    $('sum-assenze-h').textContent = `${oreAssenze}h equiv.`;
    $('sum-ritardi-h').textContent = `${oreRitardi}h equiv.`;
    $('sum-uscite-h').textContent  = `${oreUscite}h equiv.`;
    $('sum-ng-label').innerHTML    = nNg > 0
        ? `<span style="color:var(--c-danger)">${nNg} da giustificare</span>`
        : `<span style="color:var(--c-ok)">Tutte giustificate</span>`;

    
    const giorniIT = ['Domenica','Lunedì','Martedì','Mercoledì','Giovedì','Venerdì','Sabato'];

    function renderAssenzeTable(list) {
        const tbody = $('assenze-body');
        tbody.style.opacity = '0';
        tbody.style.transition = 'opacity .25s';
        setTimeout(() => {
            tbody.innerHTML = '';
            if (!list.length) {
                tbody.innerHTML = emptyStateHTML('fa-solid fa-user-check', 'Nessuna assenza trovata', 'Non ci sono assenze per il filtro selezionato.', {colspan: 6});
                tbody.style.opacity = '1';
                return;
            }
            list.forEach(a => {
                const cat   = classifyAssenza(a);
                const ore   = calcOreAssenza(a);
                const isOre = ore >= 6;
                const stato = a.giustificata
                    ? `<span class='badge badge-ok'><i class='fa-solid fa-check'></i> Giustificata</span>`
                    : `<span class='badge badge-danger'><i class='fa-solid fa-xmark'></i> Da giustificare</span>`;

                let tipoCls  = 'tipo-altro';
                let tipoTxt  = a.tipo;
                if (cat === 'assenza') tipoCls = 'tipo-assenza';
                if (cat === 'ritardo') tipoCls = 'tipo-ritardo';
                if (cat === 'uscita')  tipoCls = 'tipo-uscita';

                const d = parseDateIT(a.data);
                const giorno = !isNaN(d.getTime()) ? giorniIT[d.getDay()] : '—';

                tbody.innerHTML += `
                <tr data-cat="${cat}">
                    <td class="col-data" style="font-weight:600">${a.data}</td>
                    <td class="col-giorno" style="color:var(--c-muted);font-size:.85rem">${giorno}</td>
                    <td class="col-tipo-pill"><span class="badge ${tipoCls}">${tipoTxt}</span></td>
                    <td class="col-ore"><span class="ore-chip ${isOre ? 'full' : 'part'}"><i class="fa-regular fa-clock"></i>${ore}h</span></td>
                    <td class="col-info" style="color:var(--c-muted);font-size:.88rem">${a.descrizione || '—'}</td>
                    <td class="col-stato">${stato}</td>
                </tr>`;
            });
            tbody.style.opacity = '1';
        }, 250);
    }

    renderAssenzeTable(assenze);

    
    $('filter-tipo-assenze').addEventListener('change', e => {
        const v = e.target.value;
        if (v === 'all') return renderAssenzeTable(assenze);
        renderAssenzeTable(assenze.filter(a => classifyAssenza(a) === v));
    });
}

function populateNote(note) {
    const cont = $('note-body');
    cont.innerHTML = '';
    if (!note || !note.length) {
        cont.innerHTML = emptyStateHTML('fa-solid fa-face-smile', 'Nessuna nota disciplinare', 'Condotta esemplare! Nessuna annotazione nel registro.', {positive: true});
        return;
    }
    note.forEach(n => {
        cont.innerHTML += `
        <div class="note-card">
            <i class='fa-solid fa-triangle-exclamation'></i>
            <div>
                <div class="note-head">Nota / Annotazione</div>
                <div class="note-text">"${n.contenuto}"</div>
            </div>
        </div>`;
    });
}

function populateNotizie(notizie) {
    if (!notizie) notizie = [];
    State.notizie = notizie;
    renderNotizie(notizie);

    $('filter-notizie')?.addEventListener('change', (e) => {
        const val = e.target.value;
        if (val === 'all') return renderNotizie(State.notizie);
        if (val === 'allegato') return renderNotizie(State.notizie.filter(n => n.allegati));
    });
}

function renderNotizie(lista) {
    const cont = $('notizie-body');
    if (!cont) return;
    cont.innerHTML = '';
    
    if (!lista || lista.length === 0) {
        cont.innerHTML = emptyStateHTML('fa-solid fa-envelope', 'Nessuna notizia', 'Non hai messaggi o comunicazioni in arrivo.');
        return;
    }
    
    lista.forEach(n => {
        let attachIcon = n.allegati ? `<i class="fa-solid fa-paperclip" style="color:var(--c-muted); font-size:1.2rem; margin-left:15px;" title="Contiene allegato"></i>` : '';
        cont.innerHTML += `
        <div class="notizia-card" onclick="openNotizia('${n.id}')">
            <i class='fa-solid fa-envelope'></i>
            <div style="flex:1">
                <div class="notizia-head">
                    <span style="color:var(--c-primary);">${n.mittente || 'Segreteria'}</span>
                    <span>${n.data}</span>
                </div>
                <div class="notizia-text">${n.oggetto}</div>
            </div>
            ${attachIcon}
        </div>`;
    });
}

function openNotizia(id) {
    if (!id) return;
    const btn = document.querySelector(`.notizia-card[onclick*="${id}"]`);
    if(btn) { btn.style.pointerEvents = 'none'; btn.style.opacity = '0.6'; }

    // Recupera i metadati già in cache (mittente, oggetto, data, id_tread)
    const cached = (State.notizie || []).find(n => String(n.id) === String(id)) || {};
    const idTread = cached.id_tread || '';
    
    fetch('/api/notizia/' + id + '?id_tread=' + encodeURIComponent(idTread))
        .then(r => r.json())
        .then(data => {
            if(btn) { btn.style.pointerEvents = 'auto'; btn.style.opacity = '1'; }
            if (data.error) {
                // Mostra l'errore nel modal con info di debug
                promptModalNotizia({
                    oggetto: cached.oggetto || 'Errore lettura',
                    mittente: cached.mittente || '',
                    data: cached.data || '',
                    html: `<div style="color:var(--c-danger,#e53e3e);font-weight:700;margin-bottom:12px;">
                        ⚠️ Impossibile caricare il messaggio
                    </div>
                    <div style="font-family:monospace;font-size:0.78rem;background:var(--c-surface-2);padding:12px;border-radius:8px;word-break:break-all;white-space:pre-wrap;color:var(--c-muted);">${data.error}</div>
                    <div style="margin-top:12px;font-size:0.82rem;color:var(--c-muted);">
                        <b>id_messaggio:</b> ${id} &nbsp;|&nbsp; <b>id_tread trovato:</b> ${idTread || '<em>nessuno</em>'}
                    </div>`,
                    allegati: []
                });
                return;
            }
            // Unisce i metadati della lista con il dettaglio ricevuto dal server
            promptModalNotizia(Object.assign({}, cached, data));
        })
        .catch(e => {
            if(btn) { btn.style.pointerEvents = 'auto'; btn.style.opacity = '1'; }
            promptModalNotizia({
                oggetto: 'Errore di rete',
                mittente: '',
                data: '',
                html: `<div style="color:var(--c-danger,#e53e3e);">⚠️ Errore di rete: ${e}</div>`,
                allegati: []
            });
        });
}

function promptModalNotizia(data) {
    let overlay = document.getElementById('notizia-overlay');
    if (!overlay) {
        overlay = document.createElement('div');
        overlay.id = 'notizia-overlay';
        overlay.style.cssText = "position:fixed;inset:0;background:rgba(0,0,0,0.6);backdrop-filter:blur(10px);z-index:9000;display:flex;align-items:center;justify-content:center;padding:20px;";
        overlay.addEventListener('click', e => { if(e.target === overlay) overlay.style.display='none'; });
        document.body.appendChild(overlay);
    }

    // I link S3 scadono in 20 min — usiamo scaricaAllegato() per ri-fetchare l'URL
    const nId    = data.id     || '';
    const nTread = data.id_tread || '';
    let btnHtml = '';
    if (data.allegati && data.allegati.length > 0) {
        data.allegati.forEach((a, idx) => {
            const dlTarget = a.url || `/api/notizia/download?notizia_id=${encodeURIComponent(nId)}&id_tread=${encodeURIComponent(nTread)}&idx=${idx}`;
            btnHtml += `<a
                href="${dlTarget}"
                target="_blank"
                download
                class="btn-pill"
                style="margin-top:15px;margin-right:10px;background:var(--c-primary);color:#fff;display:inline-flex;align-items:center;gap:8px;text-decoration:none;cursor:pointer;padding:10px 18px;border-radius:999px;font-weight:700;"
            ><i class="fa-solid fa-download"></i> Scarica ${a.nome || 'Allegato'}</a>`;
        });
    }

    overlay.innerHTML = `
        <div style="max-width:700px; width:100%; max-height:90vh; overflow-y:auto; position:relative; background:var(--c-surface); border-radius:var(--radius-l); padding:30px; box-shadow:0 10px 40px rgba(0,0,0,0.2);">
            <div style="position:absolute; top:20px; right:20px; width:36px; height:36px; background:var(--c-surface-2); border-radius:50%; display:flex; align-items:center; justify-content:center; font-size:1.2rem; cursor:pointer; color:var(--c-text); transition:all 0.2s;" onclick="document.getElementById('notizia-overlay').style.display='none'">
                <i class="fa-solid fa-xmark"></i>
            </div>
            
            <div style="font-size:0.9rem; color:var(--c-primary); font-weight:800; text-transform:uppercase; margin-bottom:12px; display:flex; gap:10px; align-items:center;">
                ${data.mittente || 'Comunicazione'}
                <span style="color:var(--c-muted); font-size:0.8rem">${data.data || ''}</span>
            </div>
            
            <h2 style="font-size:1.6rem; color:var(--c-text); font-weight:900; margin-bottom:20px; line-height:1.3;">${data.oggetto || 'Dettaglio Notizia'}</h2>

            <div style="font-size:1.05rem; line-height:1.7; color:var(--c-text); border-top: 1px dashed var(--c-border); padding-top:20px; word-break:break-word;">
                ${data.html || 'Nessun contenuto rintracciabile.'}
            </div>
            
            ${btnHtml ? `<div style="margin-top:30px; border-top:1px solid var(--c-border); padding-top:20px; display:flex; flex-wrap:wrap;">${btnHtml}</div>` : ''}
        </div>
    `;
    overlay.style.display = 'flex';
}

/**
 * Scarica l'allegato passando dal proxy server autenticato per evitare errori di firma S3 o scadenze.
 */
function scaricaAllegato(notiziaId, idTread, idx) {
    const url = `/api/notizia/download?notizia_id=${encodeURIComponent(notiziaId || '')}&id_tread=${encodeURIComponent(idTread || '')}&idx=${idx}`;
    window.open(url, '_blank');
}

function buildMaterieMap(voti) {
    const map = {};
    
    voti.forEach(v => {
        const n = parseVoto(v.voto);
        if (n === null || v.peso_zero) return;
        if (!map[v.materia]) map[v.materia] = { voti: [] };
        map[v.materia].voti.push(v);
    });
    
    
    Object.keys(map).forEach(materia => {
        const data = map[materia];
        data.media = calculateAverage(data.voti);
        data.count = data.voti.length;
    });
    
    return map;
}

if (typeof Chart !== 'undefined' && Chart.defaults) {
    Chart.defaults.font.family = "'Inter', system-ui, sans-serif";
    Chart.defaults.animation   = { duration: 1000, easing: 'easeOutQuart' };
}

function isDark() { return document.documentElement.getAttribute('data-theme') !== 'light'; }
function gridColor() { return isDark() ? 'rgba(255,255,255,0.07)' : 'rgba(15,23,42,0.07)'; }
function _chartAxisTextColor() { return isDark() ? '#94a3b8' : '#64748b'; }
function _getChartAccent() {
    return getComputedStyle(document.documentElement).getPropertyValue('--c-primary').trim() || State.accentColor || '#2563eb';
}

function _escChartHtml(val) {
    return String(val == null ? '' : val)
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#39;');
}

function _hexToRgba(hex, alpha) {
    if (typeof hex !== 'string') return `rgba(37, 99, 235, ${alpha})`;
    const clean = hex.trim().replace(/^#/, '');
    let full = clean;
    if (clean.length === 3 && /^[0-9a-fA-F]{3}$/.test(clean)) {
        full = clean.split('').map(c => c + c).join('');
    } else if (!/^[0-9a-fA-F]{6}$/.test(clean)) {
        return `rgba(37, 99, 235, ${alpha})`;
    }
    const r = parseInt(full.slice(0, 2), 16);
    const g = parseInt(full.slice(2, 4), 16);
    const b = parseInt(full.slice(4, 6), 16);
    return `rgba(${r}, ${g}, ${b}, ${alpha})`;
}

// ═════════════════════════════════════════════════════════════════════════════
// ── NATIVE VECTOR SVG CHART ENGINE (IMMUNE TO CANVAS / HIDDEN-DOM BUGS) ──────
// ═════════════════════════════════════════════════════════════════════════════

let _svgGradSeq = 0;

function _measureSvgHost(hostEl, defaultH = 240, itemCount = 0, pxPerItem = 0) {
    const scrollInner = hostEl.parentElement?.classList.contains('chart-scroll-inner') ? hostEl.parentElement : null;
    const outerWrap = hostEl.closest('.chart-wrap, .chart-wrap-tall, .monit-chart-wrap, .vs-radar-container') || hostEl.parentElement || hostEl;

    let padX = 0;
    let padY = 0;
    if (outerWrap && typeof getComputedStyle === 'function') {
        const cs = getComputedStyle(outerWrap);
        padX = (parseFloat(cs.paddingLeft) || 0) + (parseFloat(cs.paddingRight) || 0);
        padY = (parseFloat(cs.paddingTop) || 0) + (parseFloat(cs.paddingBottom) || 0);
    }

    const rawOuterW = outerWrap ? (outerWrap.clientWidth - padX) : 0;
    const rawOuterH = hostEl.clientHeight || (outerWrap ? (outerWrap.clientHeight - padY) : 0);

    const fallbackW = Math.max(300, Math.min(680, ((typeof window !== 'undefined' ? window.innerWidth : 800) || 800) - 72));
    const viewportW = rawOuterW > 60 ? rawOuterW : fallbackW;
    const height = rawOuterH > 60 ? rawOuterH : defaultH;

    let totalW = viewportW;
    if (scrollInner) {
        if (itemCount > 1 && pxPerItem > 0) {
            totalW = Math.max(viewportW, itemCount * pxPerItem);
            scrollInner.style.minWidth = `${Math.round(totalW)}px`;
        } else {
            scrollInner.style.minWidth = '100%';
        }
    }

    return {
        width: Math.max(240, Math.round(totalW)),
        height: Math.max(140, Math.round(height)),
        viewportW: Math.max(240, Math.round(viewportW)),
        outerWrap
    };
}

function _setSvgEmptyState(hostEl, message, iconClass = 'fa-solid fa-chart-line') {
    if (!hostEl) return;
    if (hostEl.parentElement?.classList.contains('chart-scroll-inner')) {
        hostEl.parentElement.style.minWidth = '100%';
    }
    hostEl.innerHTML = `<div class="chart-empty-msg"><i class="${_escChartHtml(iconClass)}" aria-hidden="true"></i><span>${_escChartHtml(message)}</span></div>`;
}

function _buildMonotonePath(pts) {
    if (!pts.length) return '';
    if (pts.length === 1) return `M ${pts[0].x.toFixed(1)} ${pts[0].y.toFixed(1)}`;
    if (pts.length === 2) {
        return `M ${pts[0].x.toFixed(1)} ${pts[0].y.toFixed(1)} L ${pts[1].x.toFixed(1)} ${pts[1].y.toFixed(1)}`;
    }

    const n = pts.length;
    const dx = [];
    const dy = [];
    const m = [];
    for (let i = 0; i < n - 1; i++) {
        const dxi = Math.max(0.001, pts[i + 1].x - pts[i].x);
        const dyi = pts[i + 1].y - pts[i].y;
        dx.push(dxi);
        dy.push(dyi);
        m.push(dyi / dxi);
    }

    const tangents = [m[0]];
    for (let i = 1; i < n - 1; i++) {
        if (m[i - 1] * m[i] <= 0) {
            tangents.push(0);
        } else {
            tangents.push((m[i - 1] + m[i]) / 2);
        }
    }
    tangents.push(m[n - 2]);

    for (let i = 0; i < n - 1; i++) {
        if (Math.abs(m[i]) < 1e-6) {
            tangents[i] = 0;
            tangents[i + 1] = 0;
        } else {
            const a = tangents[i] / m[i];
            const b = tangents[i + 1] / m[i];
            const h = Math.hypot(a, b);
            if (h > 3) {
                const t = 3 / h;
                tangents[i] = t * a * m[i];
                tangents[i + 1] = t * b * m[i];
            }
        }
    }

    let d = `M ${pts[0].x.toFixed(1)} ${pts[0].y.toFixed(1)}`;
    for (let i = 0; i < n - 1; i++) {
        const p0 = pts[i];
        const p1 = pts[i + 1];
        const seg = dx[i] / 3;
        const cp1x = p0.x + seg;
        const cp1y = p0.y + tangents[i] * seg;
        const cp2x = p1.x - seg;
        const cp2y = p1.y - tangents[i + 1] * seg;
        d += ` C ${cp1x.toFixed(1)} ${cp1y.toFixed(1)}, ${cp2x.toFixed(1)} ${cp2y.toFixed(1)}, ${p1.x.toFixed(1)} ${p1.y.toFixed(1)}`;
    }
    return d;
}

function _bindSvgInteractiveTooltips(hostEl, items, svgW, svgH) {
    const svgEl = hostEl.querySelector('svg');
    const tipEl = hostEl.querySelector('.svg-chart-tooltip');
    if (!svgEl || !tipEl || !items.length) return;

    let activeIdx = -1;

    const clearHover = () => {
        if (activeIdx >= 0) {
            svgEl.querySelectorAll('.svg-chart-group.is-hovered').forEach(g => g.classList.remove('is-hovered'));
            activeIdx = -1;
        }
        tipEl.hidden = true;
    };

    const showAtIndex = (idx) => {
        const item = items[idx];
        if (!item) {
            clearHover();
            return;
        }
        if (activeIdx !== idx) {
            svgEl.querySelectorAll('.svg-chart-group.is-hovered').forEach(g => g.classList.remove('is-hovered'));
            const grp = svgEl.querySelector(`.svg-chart-group[data-chart-group="${idx}"]`);
            if (grp) grp.classList.add('is-hovered');
            activeIdx = idx;
            tipEl.innerHTML = item.tooltipHtml;
        }
        tipEl.hidden = false;

        const hostW = hostEl.clientWidth || svgW;
        const hostH = hostEl.clientHeight || svgH;
        const pxX = (item.x / svgW) * hostW;
        const pxY = (item.y / svgH) * hostH;

        const scrollBox = hostEl.closest('.chart-wrap, .chart-wrap-tall, .monit-chart-wrap');
        const visLeft = scrollBox ? scrollBox.scrollLeft : 0;
        const visRight = scrollBox && scrollBox.clientWidth > 0 ? (visLeft + scrollBox.clientWidth - 32) : hostW;

        const tipW = tipEl.offsetWidth || 170;
        const tipH = tipEl.offsetHeight || 68;

        let left = pxX - tipW / 2;
        left = Math.max(visLeft + 6, Math.min(visRight - tipW - 6, left));
        left = Math.max(4, Math.min(hostW - tipW - 4, left));

        let top = pxY - tipH - 14;
        if (top < 4) {
            top = Math.min(hostH - tipH - 4, pxY + 14);
        }

        tipEl.style.left = `${Math.round(left)}px`;
        tipEl.style.top = `${Math.round(Math.max(2, top))}px`;
    };

    const handleTargetEvent = (e) => {
        const hit = e.target?.closest?.('[data-chart-idx]');
        if (!hit) return;
        const idx = parseInt(hit.getAttribute('data-chart-idx'), 10);
        if (!isNaN(idx)) showAtIndex(idx);
    };

    svgEl.addEventListener('pointerover', handleTargetEvent);
    svgEl.addEventListener('pointermove', handleTargetEvent);
    svgEl.addEventListener('click', (e) => {
        const hit = e.target?.closest?.('[data-chart-idx]');
        if (hit) {
            const idx = parseInt(hit.getAttribute('data-chart-idx'), 10);
            if (!isNaN(idx)) showAtIndex(idx);
        } else {
            clearHover();
        }
    });
    svgEl.addEventListener('pointerleave', (e) => {
        if (e.pointerType === 'mouse') clearHover();
    });
}

function _renderSvgLineChart(hostEl, opts) {
    if (!hostEl) return;
    const {
        points = [],
        yMin = 2,
        yMax = 10,
        yStep = 1,
        accent = '#2563eb',
        thresholdY = null,
        thresholdLabel = '',
        thresholdColor = 'rgba(239, 68, 68, 0.55)',
        defaultH = 240,
        pxPerPoint = 62,
        ariaLabel = 'Grafico lineare',
        yFormat = v => Number(v).toFixed(1)
    } = opts;

    const { width: W, height: H, outerWrap } = _measureSvgHost(hostEl, defaultH, points.length, pxPerPoint);
    if (outerWrap && outerWrap.scrollLeft) outerWrap.scrollLeft = 0;

    const padL = 38;
    const padR = 18;
    const padT = 18;
    const padB = 34;
    const plotW = Math.max(80, W - padL - padR);
    const plotH = Math.max(70, H - padT - padB);
    const ySpan = Math.max(0.5, yMax - yMin);

    const yToPx = val => padT + plotH - ((val - yMin) / ySpan) * plotH;
    const xToPx = i => points.length === 1 ? (padL + plotW / 2) : (padL + (i / (points.length - 1)) * plotW);

    const coords = points.map((p, i) => ({
        x: xToPx(i),
        y: yToPx(Math.max(yMin, Math.min(yMax, p.value))),
        raw: p
    }));

    const gCol = gridColor();
    const txtCol = _chartAxisTextColor();
    const gradId = `svgLineGrad_${++_svgGradSeq}`;

    let gridSvg = '';
    const ticks = [];
    for (let v = yMin; v <= yMax + 0.001; v += yStep) {
        ticks.push(Number(v.toFixed(2)));
    }
    if (ticks.length > 7) {
        const filtered = ticks.filter((_, idx) => idx % 2 === 0 || idx === ticks.length - 1);
        ticks.length = 0;
        ticks.push(...filtered);
    }

    ticks.forEach(t => {
        const py = yToPx(t);
        gridSvg += `<line x1="${padL}" y1="${py.toFixed(1)}" x2="${(W - padR).toFixed(1)}" y2="${py.toFixed(1)}" stroke="${gCol}" stroke-width="1" stroke-dasharray="4 4"/>`;
        gridSvg += `<text x="${padL - 8}" y="${(py + 3.5).toFixed(1)}" text-anchor="end" fill="${txtCol}" font-size="10.5" font-weight="600" font-family="'Inter',system-ui,sans-serif">${_escChartHtml(yFormat(t))}</text>`;
    });

    let threshSvg = '';
    if (thresholdY !== null && thresholdY >= yMin && thresholdY <= yMax) {
        const ty = yToPx(thresholdY);
        threshSvg += `<line x1="${padL}" y1="${ty.toFixed(1)}" x2="${(W - padR).toFixed(1)}" y2="${ty.toFixed(1)}" stroke="${thresholdColor}" stroke-width="1.6" stroke-dasharray="6 4"/>`;
        if (thresholdLabel) {
            threshSvg += `<text x="${(W - padR - 4).toFixed(1)}" y="${(ty - 5).toFixed(1)}" text-anchor="end" fill="rgba(239,68,68,0.85)" font-size="10" font-weight="800" font-family="'Inter',system-ui,sans-serif">${_escChartHtml(thresholdLabel)}</text>`;
        }
    }

    let pathSvg = '';
    const bottomY = padT + plotH;
    if (coords.length >= 2) {
        const lineD = _buildMonotonePath(coords);
        const areaD = `${lineD} L ${coords[coords.length - 1].x.toFixed(1)} ${bottomY.toFixed(1)} L ${coords[0].x.toFixed(1)} ${bottomY.toFixed(1)} Z`;
        pathSvg += `<path d="${areaD}" fill="url(#${gradId})"/>`;
        pathSvg += `<path d="${lineD}" fill="none" stroke="${accent}" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/>`;
    } else if (coords.length === 1) {
        const c0 = coords[0];
        pathSvg += `<line x1="${(padL + 12).toFixed(1)}" y1="${c0.y.toFixed(1)}" x2="${(W - padR - 12).toFixed(1)}" y2="${c0.y.toFixed(1)}" stroke="${_hexToRgba(accent, 0.35)}" stroke-width="2" stroke-dasharray="5 5"/>`;
    }

    const labelEvery = coords.length > 14 && W / coords.length < 56 ? Math.ceil(coords.length / Math.floor(W / 56)) : 1;
    let xLabelsSvg = '';
    let pointsSvg = '';
    const colW = coords.length > 1 ? Math.max(28, plotW / coords.length) : Math.min(120, plotW);

    coords.forEach((c, idx) => {
        const ptColor = c.raw.pointColor || accent;
        const ptRadius = coords.length === 1 ? 6 : 4.6;

        if (idx % labelEvery === 0 || idx === coords.length - 1) {
            xLabelsSvg += `<text x="${c.x.toFixed(1)}" y="${(H - 10).toFixed(1)}" text-anchor="middle" fill="${txtCol}" font-size="10" font-weight="700" font-family="'Inter',system-ui,sans-serif">${_escChartHtml(c.raw.label || '')}</text>`;
        }

        const hitX = Math.max(padL - 8, c.x - colW / 2);
        pointsSvg += `
            <g class="svg-chart-group" data-chart-group="${idx}">
                <line class="svg-chart-guide" x1="${c.x.toFixed(1)}" y1="${padT}" x2="${c.x.toFixed(1)}" y2="${bottomY.toFixed(1)}" stroke="${_hexToRgba(ptColor, 0.28)}" stroke-width="1.2" stroke-dasharray="3 3"/>
                <circle class="svg-chart-pt-halo" cx="${c.x.toFixed(1)}" cy="${c.y.toFixed(1)}" r="10" fill="${_hexToRgba(ptColor, 0.22)}"/>
                <circle cx="${c.x.toFixed(1)}" cy="${c.y.toFixed(1)}" r="${ptRadius}" fill="#ffffff" stroke="${ptColor}" stroke-width="2.4"/>
                <rect class="svg-chart-hit" data-chart-idx="${idx}" x="${hitX.toFixed(1)}" y="${padT}" width="${colW.toFixed(1)}" height="${plotH.toFixed(1)}"/>
            </g>`;
    });

    hostEl.innerHTML = `
        <svg role="img" aria-label="${_escChartHtml(ariaLabel)}" viewBox="0 0 ${W} ${H}" preserveAspectRatio="xMidYMid meet">
            <title>${_escChartHtml(ariaLabel)}</title>
            <defs>
                <linearGradient id="${gradId}" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stop-color="${accent}" stop-opacity="0.30"/>
                    <stop offset="100%" stop-color="${accent}" stop-opacity="0.01"/>
                </linearGradient>
            </defs>
            ${gridSvg}
            ${threshSvg}
            ${pathSvg}
            ${xLabelsSvg}
            ${pointsSvg}
        </svg>
        <div class="svg-chart-tooltip" role="tooltip" hidden></div>`;

    _bindSvgInteractiveTooltips(
        hostEl,
        coords.map(c => ({ x: c.x, y: c.y, tooltipHtml: c.raw.tooltipHtml || '' })),
        W,
        H
    );
}

function _renderSvgBarChart(hostEl, opts) {
    if (!hostEl) return;
    const {
        bars = [],
        yMax = 10,
        yStep = 2,
        thresholdY = null,
        defaultH = 260,
        pxPerBar = 62,
        showTopValues = true,
        ariaLabel = 'Grafico a barre',
        yFormat = v => String(v)
    } = opts;

    const { width: W, height: H, outerWrap } = _measureSvgHost(hostEl, defaultH, bars.length, pxPerBar);
    if (outerWrap && outerWrap.scrollLeft) outerWrap.scrollLeft = 0;

    const padL = 34;
    const padR = 14;
    const padT = showTopValues ? 22 : 14;
    const padB = 34;
    const plotW = Math.max(80, W - padL - padR);
    const plotH = Math.max(60, H - padT - padB);
    const effMax = Math.max(1, yMax);
    const bottomY = padT + plotH;

    const yToPx = val => padT + plotH - (Math.max(0, Math.min(effMax, val)) / effMax) * plotH;
    const gCol = gridColor();
    const txtCol = _chartAxisTextColor();

    let gridSvg = '';
    for (let v = 0; v <= effMax + 0.001; v += yStep) {
        const tv = Number(v.toFixed(2));
        const py = yToPx(tv);
        gridSvg += `<line x1="${padL}" y1="${py.toFixed(1)}" x2="${(W - padR).toFixed(1)}" y2="${py.toFixed(1)}" stroke="${gCol}" stroke-width="1" stroke-dasharray="4 4"/>`;
        gridSvg += `<text x="${padL - 8}" y="${(py + 3.5).toFixed(1)}" text-anchor="end" fill="${txtCol}" font-size="10.5" font-weight="600" font-family="'Inter',system-ui,sans-serif">${_escChartHtml(yFormat(tv))}</text>`;
    }

    let threshSvg = '';
    if (thresholdY !== null && thresholdY > 0 && thresholdY <= effMax) {
        const ty = yToPx(thresholdY);
        threshSvg += `<line x1="${padL}" y1="${ty.toFixed(1)}" x2="${(W - padR).toFixed(1)}" y2="${ty.toFixed(1)}" stroke="rgba(239, 68, 68, 0.45)" stroke-width="1.4" stroke-dasharray="5 4"/>`;
    }

    const slotW = plotW / Math.max(1, bars.length);
    const barW = Math.max(14, Math.min(44, slotW * 0.6));
    let barsSvg = '';
    const tooltipItems = [];

    bars.forEach((b, idx) => {
        const cx = padL + slotW * idx + slotW / 2;
        const bx = cx - barW / 2;
        const topY = yToPx(b.value);
        const bh = Math.max(b.value > 0 ? 4 : 0, bottomY - topY);
        const by = bottomY - bh;
        const rx = Math.min(8, barW / 2, bh / 2);
        const opacityAttr = b.opacity != null ? ` opacity="${b.opacity}"` : '';

        let valLabelSvg = '';
        if (showTopValues && (b.value > 0 || b.alwaysShowValue)) {
            const valStr = b.displayValue != null ? b.displayValue : String(b.value);
            valLabelSvg = `<text x="${cx.toFixed(1)}" y="${Math.max(12, by - 5).toFixed(1)}" text-anchor="middle" fill="${txtCol}" font-size="10" font-weight="800" font-family="'Inter',system-ui,sans-serif"${opacityAttr}>${_escChartHtml(valStr)}</text>`;
        }

        barsSvg += `
            <g class="svg-chart-group" data-chart-group="${idx}">
                ${bh > 0 ? `<rect class="svg-chart-bar" x="${bx.toFixed(1)}" y="${by.toFixed(1)}" width="${barW.toFixed(1)}" height="${bh.toFixed(1)}" rx="${rx.toFixed(1)}" fill="${b.color || '#2563eb'}"${opacityAttr}/>` : ''}
                ${valLabelSvg}
                <text x="${cx.toFixed(1)}" y="${(H - 10).toFixed(1)}" text-anchor="middle" fill="${txtCol}" font-size="9.5" font-weight="700" font-family="'Inter',system-ui,sans-serif"${opacityAttr}>${_escChartHtml(b.label || '')}</text>
                <rect class="svg-chart-hit" data-chart-idx="${idx}" x="${(padL + slotW * idx).toFixed(1)}" y="${padT}" width="${slotW.toFixed(1)}" height="${plotH.toFixed(1)}"/>
            </g>`;

        tooltipItems.push({
            x: cx,
            y: bh > 0 ? by : (bottomY - 12),
            tooltipHtml: b.tooltipHtml || ''
        });
    });

    hostEl.innerHTML = `
        <svg role="img" aria-label="${_escChartHtml(ariaLabel)}" viewBox="0 0 ${W} ${H}" preserveAspectRatio="xMidYMid meet">
            <title>${_escChartHtml(ariaLabel)}</title>
            ${gridSvg}
            ${threshSvg}
            ${barsSvg}
        </svg>
        <div class="svg-chart-tooltip" role="tooltip" hidden></div>`;

    _bindSvgInteractiveTooltips(hostEl, tooltipItems, W, H);
}

function _renderSvgRadarChart(hostEl, opts) {
    if (!hostEl) return;
    const {
        axes = [],
        datasets = [],
        defaultH = 290,
        showLegend = false,
        ariaLabel = 'Grafico radar'
    } = opts;

    const { width: W, height: rawH } = _measureSvgHost(hostEl, defaultH, 0, 0);
    const legendReserve = showLegend ? 28 : 0;
    const H = Math.max(180, rawH - legendReserve);
    const cx = W / 2;
    const cy = H / 2 + 4;
    const maxR = Math.max(54, Math.min(W * 0.33, H * 0.36));
    const n = axes.length;
    const gCol = gridColor();
    const txtCol = _chartAxisTextColor();

    const angleAt = i => (-Math.PI / 2) + (2 * Math.PI * i) / n;
    const pointAt = (i, val) => {
        const r = (Math.max(0, Math.min(10, val)) / 10) * maxR;
        const a = angleAt(i);
        return { x: cx + r * Math.cos(a), y: cy + r * Math.sin(a) };
    };

    let webSvg = '';
    [2, 4, 6, 8, 10].forEach(ringVal => {
        const ringPts = axes.map((_, i) => {
            const p = pointAt(i, ringVal);
            return `${p.x.toFixed(1)},${p.y.toFixed(1)}`;
        }).join(' ');
        const isSuff = ringVal === 6;
        webSvg += `<polygon points="${ringPts}" fill="none" stroke="${isSuff ? 'rgba(239,68,68,0.28)' : gCol}" stroke-width="${isSuff ? '1.3' : '1'}" ${isSuff ? 'stroke-dasharray="4 3"' : ''}/>`;
        const topP = pointAt(0, ringVal);
        webSvg += `<text x="${(topP.x + 4).toFixed(1)}" y="${(topP.y + 9).toFixed(1)}" fill="${txtCol}" font-size="8.5" font-weight="600" opacity="0.75" font-family="'Inter',system-ui,sans-serif">${ringVal}</text>`;
    });

    let spokesSvg = '';
    axes.forEach((ax, i) => {
        const outer = pointAt(i, 10);
        spokesSvg += `<line x1="${cx.toFixed(1)}" y1="${cy.toFixed(1)}" x2="${outer.x.toFixed(1)}" y2="${outer.y.toFixed(1)}" stroke="${gCol}" stroke-width="1"/>`;

        const a = angleAt(i);
        const cosA = Math.cos(a);
        const sinA = Math.sin(a);
        const lblR = maxR + 15;
        const lx = cx + lblR * cosA;
        const ly = cy + lblR * sinA;
        const anchor = cosA > 0.25 ? 'start' : (cosA < -0.25 ? 'end' : 'middle');
        const dy = sinA > 0.4 ? 8 : (sinA < -0.4 ? -2 : 3.5);
        spokesSvg += `<text x="${lx.toFixed(1)}" y="${(ly + dy).toFixed(1)}" text-anchor="${anchor}" fill="${txtCol}" font-size="10" font-weight="700" font-family="'Inter',system-ui,sans-serif">${_escChartHtml(ax.shortLabel)}</text>`;
    });

    let polySvg = '';
    datasets.forEach(ds => {
        const polyPts = axes.map((_, i) => {
            const v = ds.values[i] != null ? ds.values[i] : 0;
            const p = pointAt(i, v);
            return `${p.x.toFixed(1)},${p.y.toFixed(1)}`;
        }).join(' ');
        polySvg += `<polygon points="${polyPts}" fill="${ds.fill}" stroke="${ds.stroke}" stroke-width="2.3" stroke-linejoin="round"/>`;
    });

    let verticesSvg = '';
    const tooltipItems = [];
    axes.forEach((ax, i) => {
        const primaryVal = datasets[0]?.values[i] ?? 0;
        const hp = pointAt(i, primaryVal || 5);

        let dotsHtml = '';
        datasets.forEach(ds => {
            const v = ds.values[i];
            if (v == null) return;
            const vp = pointAt(i, v);
            const dotCol = ds.perPointDanger && v < 6 ? '#ef4444' : ds.stroke;
            dotsHtml += `<circle class="svg-chart-pt-halo" cx="${vp.x.toFixed(1)}" cy="${vp.y.toFixed(1)}" r="9" fill="${_hexToRgba(dotCol, 0.22)}"/>`;
            dotsHtml += `<circle cx="${vp.x.toFixed(1)}" cy="${vp.y.toFixed(1)}" r="4.2" fill="${dotCol}" stroke="#ffffff" stroke-width="1.8"/>`;
        });

        verticesSvg += `
            <g class="svg-chart-group" data-chart-group="${i}">
                ${dotsHtml}
                <circle class="svg-chart-hit" data-chart-idx="${i}" cx="${hp.x.toFixed(1)}" cy="${hp.y.toFixed(1)}" r="16"/>
            </g>`;

        tooltipItems.push({
            x: hp.x,
            y: hp.y,
            tooltipHtml: ax.tooltipHtml || ''
        });
    });

    let legendHtml = '';
    if (showLegend && datasets.length > 1) {
        legendHtml = `<div class="svg-radar-legend">${datasets.map(ds =>
            `<span><i class="svg-radar-dot" style="background:${_escChartHtml(ds.stroke)}"></i>${_escChartHtml(ds.label)}</span>`
        ).join('')}</div>`;
    }

    hostEl.innerHTML = `
        <svg role="img" aria-label="${_escChartHtml(ariaLabel)}" viewBox="0 0 ${W} ${H}" style="${showLegend ? `height:${H}px` : ''}" preserveAspectRatio="xMidYMid meet">
            <title>${_escChartHtml(ariaLabel)}</title>
            ${webSvg}
            ${spokesSvg}
            ${polySvg}
            ${verticesSvg}
        </svg>
        ${legendHtml}
        <div class="svg-chart-tooltip" role="tooltip" hidden></div>`;

    _bindSvgInteractiveTooltips(hostEl, tooltipItems, W, H);
}

function renderAllSvgCharts() {
    if (!State.data) return;
    renderDashChart();
    renderSparkChart();
    renderMedieChart();
    renderRadarChart();
    if (typeof _monitAndamento === 'function') _monitAndamento();
    if (typeof _monitDist === 'function') _monitDist();
    if (typeof currentVsBattleData !== 'undefined' && currentVsBattleData && typeof renderVsRadarChart === 'function') {
        renderVsRadarChart(currentVsBattleData);
    }
}

function renderChartIfNeeded(view) {
    if (!State.data || !view) return;
    if (view === 'dashboard') {
        renderDashChart();
        renderSparkChart();
    } else if (view === 'voti') {
        renderMedieChart();
        renderRadarChart();
    } else if (view === 'monitoraggio') {
        _monitAndamento();
        _monitDist();
    } else if (view === 'confronta') {
        if (typeof currentVsBattleData !== 'undefined' && currentVsBattleData) {
            renderVsRadarChart(currentVsBattleData);
        }
    }
}

/**
 * Calcola la serie storica della media ponderata cumulativa raggruppata per data,
 * ordinata cronologicamente e filtrata per periodo ('all' | 'q1' | 'q2').
 */
function computeMediaTrendSeries(voti, range = 'all') {
    if (!Array.isArray(voti) || !voti.length) return [];

    const byDay = {};
    voti.forEach(v => {
        if (!v || typeof v !== 'object') return;
        const val = parseVoto(v.voto);
        if (val === null || v.peso_zero) return;

        const peso = (v.peso !== undefined && v.peso !== null && !isNaN(Number(v.peso)))
            ? Number(v.peso)
            : 1.0;
        if (peso <= 0) return;

        const dateObj = parseDateIT(v.data);
        if (!dateObj || isNaN(dateObj.getTime())) return;

        const m = dateObj.getMonth() + 1;
        if (range === 'q1' && !(m >= 9 || m <= 1)) return;
        if (range === 'q2' && !(m >= 2 && m <= 8)) return;

        const dayKey = `${dateObj.getFullYear()}-${String(m).padStart(2, '0')}-${String(dateObj.getDate()).padStart(2, '0')}`;
        if (!byDay[dayKey]) {
            byDay[dayKey] = {
                dayKey,
                dateObj,
                dateRaw: v.data,
                voti: []
            };
        }
        byDay[dayKey].voti.push({
            materia: v.materia || 'Materia',
            voto: v.voto,
            val,
            peso
        });
    });

    const sortedKeys = Object.keys(byDay).sort();
    if (!sortedKeys.length) return [];

    let sumWeighted = 0;
    let sumWeights = 0;
    let totaleVotiFinora = 0;
    let prevMedia = null;

    return sortedKeys.map(key => {
        const day = byDay[key];
        day.voti.forEach(g => {
            sumWeighted += g.val * g.peso;
            sumWeights += g.peso;
            totaleVotiFinora += 1;
        });
        const media = sumWeights > 0 ? sumWeighted / sumWeights : 0;
        const mediaFixed = Number(media.toFixed(2));
        const delta = prevMedia !== null ? (media - prevMedia) : null;
        prevMedia = media;

        return {
            dayKey: day.dayKey,
            dateObj: day.dateObj,
            dateRaw: day.dateRaw,
            label: formatDate(day.dateRaw),
            media,
            mediaFixed,
            delta,
            votiDelGiorno: day.voti,
            totaleVotiFinora
        };
    });
}

function renderDashChart() {
    if (!State.data?.voti) return;

    const host = $('dashChart');
    if (!host) return;

    const r = State.dashRange || 'all';
    $$('.chip[data-range]').forEach(c => c.classList.toggle('active', c.dataset.range === r));

    const series = computeMediaTrendSeries(State.data.voti, r);

    const badgeEl = $('dash-chart-media-badge');
    if (badgeEl) {
        if (!series.length) {
            badgeEl.textContent = 'Nessun voto';
            badgeEl.style.background = 'var(--c-surface-2)';
            badgeEl.style.color = 'var(--c-muted)';
        } else {
            const last = series[series.length - 1];
            badgeEl.textContent = `Media: ${last.media.toFixed(2)}`;
            if (last.media < 6) {
                badgeEl.style.background = 'var(--c-danger-l)';
                badgeEl.style.color = 'var(--c-danger)';
            } else if (last.media < 6.5) {
                badgeEl.style.background = 'var(--c-warn-l)';
                badgeEl.style.color = 'var(--c-warn)';
            } else {
                badgeEl.style.background = 'var(--c-primary-l)';
                badgeEl.style.color = 'var(--c-primary)';
            }
        }
    }

    if (series.length === 0) {
        State.charts.dash = null;
        const rangeName = r === 'q1' ? 'nel 1° Quadrimestre' : r === 'q2' ? 'nel 2° Quadrimestre' : 'registrato';
        _setSvgEmptyState(host, `Nessun voto ${rangeName}`);
        return;
    }

    const accent = _getChartAccent();
    const dataNums = series.map(p => p.mediaFixed);
    const minVal = Math.min(...dataNums);
    const maxVal = Math.max(...dataNums);
    let yMin = Math.max(1, Math.floor((minVal - 0.6) * 2) / 2);
    let yMax = Math.min(10, Math.ceil((maxVal + 0.6) * 2) / 2);
    if (yMax - yMin < 2) {
        yMin = Math.max(1, Math.floor(minVal - 1));
        yMax = Math.min(10, yMin + 2);
        if (yMax === 10) yMin = Math.max(1, 8);
    }
    const yStep = (yMax - yMin) <= 3 ? 0.5 : 1;

    const points = series.map(pt => {
        const dateTitle = pt.dateObj.toLocaleDateString('it-IT', { day: '2-digit', month: 'short', year: 'numeric' });
        const deltaHtml = pt.delta !== null
            ? `<span class="svg-tt-delta ${pt.delta >= 0 ? 'pos' : 'neg'}">${pt.delta >= 0 ? '+' : ''}${pt.delta.toFixed(2)}</span>`
            : '';
        const dayLines = pt.votiDelGiorno.map(g => {
            const pesoStr = g.peso < 0.99 ? ` (peso ${Math.round(g.peso * 100)}%)` : '';
            return `<div>• ${_escChartHtml(g.materia)}: <b>${_escChartHtml(g.voto)}</b>${_escChartHtml(pesoStr)}</div>`;
        }).join('');

        return {
            label: pt.label,
            value: pt.mediaFixed,
            pointColor: pt.media < 6 ? '#ef4444' : accent,
            tooltipHtml: `
                <div class="svg-tt-title">${_escChartHtml(dateTitle)}</div>
                <div class="svg-tt-main"><span>Media: ${pt.media.toFixed(2)}</span>${deltaHtml}</div>
                <div class="svg-tt-lines">${dayLines}</div>
                <div class="svg-tt-foot">Voti considerati: ${pt.totaleVotiFinora}</div>`
        };
    });

    _renderSvgLineChart(host, {
        points,
        yMin,
        yMax,
        yStep,
        accent,
        thresholdY: 6,
        thresholdLabel: '6.00',
        defaultH: 250,
        pxPerPoint: 62,
        ariaLabel: 'Grafico andamento media ponderata',
        yFormat: v => Number(v).toFixed(1)
    });
    State.charts.dash = true;
}

function renderSparkChart() {
    if (!State.data?.voti) return;

    const host = $('sparkMedia');
    if (!host) return;

    const series = computeMediaTrendSeries(State.data.voti, 'all');
    let nums = series.map(p => p.mediaFixed).slice(-12);
    if (!nums.length) {
        host.innerHTML = '';
        return;
    }
    if (nums.length === 1) nums = [nums[0], nums[0]];

    const accent = _getChartAccent();
    const minV = Math.min(...nums) - 0.3;
    const maxV = Math.max(...nums) + 0.3;
    const span = Math.max(0.5, maxV - minV);
    const W = 100;
    const H = 50;

    const pts = nums.map((v, i) => ({
        x: (i / (nums.length - 1)) * (W - 6) + 3,
        y: H - 6 - ((v - minV) / span) * (H - 14)
    }));
    const lineD = _buildMonotonePath(pts);
    const gradId = `sparkGrad_${++_svgGradSeq}`;
    const areaD = `${lineD} L ${pts[pts.length - 1].x.toFixed(1)} ${H} L ${pts[0].x.toFixed(1)} ${H} Z`;

    host.innerHTML = `
        <svg aria-hidden="true" viewBox="0 0 ${W} ${H}" preserveAspectRatio="none">
            <defs>
                <linearGradient id="${gradId}" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stop-color="${accent}" stop-opacity="0.32"/>
                    <stop offset="100%" stop-color="${accent}" stop-opacity="0"/>
                </linearGradient>
            </defs>
            <path d="${areaD}" fill="url(#${gradId})"/>
            <path d="${lineD}" fill="none" stroke="${_hexToRgba(accent, 0.85)}" stroke-width="2.2" stroke-linecap="round"/>
        </svg>`;
    State.charts.spark = true;
}

function renderMedieChart() {
    if (!State.data?.voti) return;
    const host = $('materieChart');
    if (!host) return;

    const selectedMat = $('filter-materia')?.value || 'all';
    const map = buildMaterieMap(State.data.voti);
    const entries = Object.entries(map).sort((a, b) => a[0].localeCompare(b[0]));

    if (!entries.length) {
        State.charts.medie = null;
        _setSvgEmptyState(host, 'Nessun voto disponibile per calcolare le medie', 'fa-solid fa-chart-column');
        return;
    }

    const accent = _getChartAccent();
    const bars = entries.map(([mat, info]) => {
        const m = Number(info.media.toFixed(2));
        const isDimmed = selectedMat !== 'all' && mat !== selectedMat;
        const color = info.media >= 6 ? accent : '#ef4444';
        return {
            label: truncate(mat, 11),
            value: m,
            displayValue: info.media.toFixed(2),
            color,
            opacity: isDimmed ? 0.25 : 1,
            tooltipHtml: `
                <div class="svg-tt-title">${_escChartHtml(mat)}</div>
                <div class="svg-tt-main">Media: ${info.media.toFixed(2)}</div>
                <div class="svg-tt-foot">${info.count} vot${info.count === 1 ? 'o' : 'i'} registrat${info.count === 1 ? 'o' : 'i'}</div>`
        };
    });

    _renderSvgBarChart(host, {
        bars,
        yMax: 10,
        yStep: 2,
        thresholdY: 6,
        defaultH: 280,
        pxPerBar: 62,
        showTopValues: true,
        ariaLabel: 'Grafico media per materia',
        yFormat: v => String(v)
    });
    State.charts.medie = true;
}

function renderRadarChart() {
    if (!State.data?.voti) return;
    const host = $('radarChart');
    if (!host) return;

    const map = buildMaterieMap(State.data.voti);
    const entries = Object.entries(map).slice(0, 8);
    if (entries.length < 3) {
        State.charts.radar = null;
        _setSvgEmptyState(
            host,
            entries.length === 0 ? 'Nessun voto disponibile' : 'Servono almeno 3 materie con voti per il grafico radar',
            'fa-solid fa-chart-pie'
        );
        return;
    }

    const accent = _getChartAccent();
    const axes = entries.map(([mat, info]) => ({
        shortLabel: truncate(mat, 12),
        tooltipHtml: `
            <div class="svg-tt-title">${_escChartHtml(mat)}</div>
            <div class="svg-tt-main">Media: ${info.media.toFixed(2)}</div>
            <div class="svg-tt-foot">${info.count} vot${info.count === 1 ? 'o' : 'i'}</div>`
    }));

    _renderSvgRadarChart(host, {
        axes,
        datasets: [{
            label: 'Rendimento',
            values: entries.map(([, v]) => Number(v.media.toFixed(2))),
            fill: _hexToRgba(accent, 0.22),
            stroke: accent,
            perPointDanger: true
        }],
        defaultH: 286,
        showLegend: false,
        ariaLabel: 'Grafico radar rendimento materie'
    });
    State.charts.radar = true;
}

$('filter-materia').addEventListener('change', e => {
    const val = e.target.value;
    $$('#voti-body tr').forEach(r => {
        r.style.display = (val === 'all' || r.dataset.materia === val) ? '' : 'none';
    });
    renderMedieChart();
    renderRadarChart();
});

$('sort-voti').addEventListener('click', function() {
    if (!State.sortDir || State.sortDir === 'date-desc') {
        State.sortDir = 'voto-asc';
        this.innerHTML = '<i class="fa-solid fa-arrow-up-1-9" aria-hidden="true"></i> Crescente';
    } else if (State.sortDir === 'voto-asc') {
        State.sortDir = 'voto-desc';
        this.innerHTML = '<i class="fa-solid fa-arrow-down-9-1" aria-hidden="true"></i> Decrescente';
    } else {
        State.sortDir = 'date-desc';
        this.innerHTML = '<i class="fa-solid fa-calendar-days" aria-hidden="true"></i> Per Data';
    }

    const sorted = [...State.data.voti].sort((a,b) => {
        if (State.sortDir === 'voto-desc') {
            return (parseVoto(b.voto) || 0) - (parseVoto(a.voto) || 0);
        } else if (State.sortDir === 'voto-asc') {
            return (parseVoto(a.voto) || 0) - (parseVoto(b.voto) || 0);
        }
        return 0; 
    });
    
    const tbody = $('voti-body');
    tbody.style.opacity = '0';
    tbody.style.transition = 'opacity .25s';
    setTimeout(() => { 
        renderVotiTable(sorted); 
        tbody.style.opacity = '1'; 
        $('filter-materia').value = 'all';
        renderMedieChart();
        renderRadarChart();
    }, 250);
});

let allOrario = [];
function populateOrario(orarioData) {
    if (!orarioData || !Array.isArray(orarioData)) return;
    
    const dayOrder = { 'Lunedì': 1, 'Martedì': 2, 'Mercoledì': 3, 'Giovedì': 4, 'Venerdì': 5, 'Sabato': 6, 'Domenica': 7 };
    const unique = [];
    const seenSlots = new Set();
    
    
    const reversed = [...orarioData].sort((a, b) => b.data_inizio - a.data_inizio);
    
    for (const item of reversed) {
        if (!item.giorno_tradotto || item.giorno_tradotto === 'Sabato') continue;
        
        
        const tStart = item.ora_inizio_tradotta || '';
        const tEnd = item.ora_fine_tradotta || '';
        if (tStart.includes('8:15') && tEnd.includes('9:10')) continue;

        const key = item.giorno_tradotto + '_' + item.ora_inizio_tradotta;
        if (!seenSlots.has(key)) {
            seenSlots.add(key);
            unique.push(item);
        }
    }
    
    
    allOrario = unique.sort((a, b) => {
        const d1 = dayOrder[a.giorno_tradotto] || 99;
        const d2 = dayOrder[b.giorno_tradotto] || 99;
        if (d1 !== d2) return d1 - d2;
        return (a.ora_inizio_tradotta || '').localeCompare(b.ora_inizio_tradotta || '');
    });
    
    renderOrario();
}

function renderOrario() {
    const container = $('orario-container');
    const filterGiorno = $('filter-giorno-orario').value;
    container.innerHTML = '';
    
    if (allOrario.length === 0) {
        container.innerHTML = emptyStateHTML('fa-solid fa-clock', 'Nessun orario trovato', 'L\'orario scolastico non è ancora disponibile.');
        return;
    }
    
    let lastDay = '';
    
    allOrario.forEach(item => {
        if (!item.giorno_tradotto) return;
        const giorno = item.giorno_tradotto;
        
        if (filterGiorno !== 'all' && giorno !== filterGiorno) return;
        
        
        if (giorno !== lastDay) {
            const h = document.createElement('div');
            h.className = 'orario-day-header';
            h.innerHTML = `<i class="fa-solid fa-calendar-day"></i> ${giorno}`;
            container.appendChild(h);
            lastDay = giorno;
        }
        
        const card = document.createElement('div');
        card.className = 'orario-card';
        card.innerHTML = `
            <div class="orario-accent"></div>
            <div class="orario-body">
                <div class="orario-time">
                    <i class="fa-regular fa-clock"></i> 
                    ${item.ora_inizio_tradotta || ''} - ${item.ora_fine_tradotta || ''}
                </div>
                <div class="orario-subject">${item.descrizione_materia || item.descrizione || ''}</div>
                <div class="orario-teacher">
                    <i class="fa-solid fa-user-tie"></i> ${item.cognome_professore || ''}
                </div>
            </div>
        `;
        container.appendChild(card);
    });
    
    if (container.innerHTML === '') {
        container.innerHTML = emptyStateHTML('fa-solid fa-clock', 'Nessuna materia', 'Nessuna materia corrisponde al filtro selezionato.');
    }
}

$(`filter-giorno-orario`).addEventListener('change', renderOrario);

let allCorsi = [];
function populateCorsi(corsiData) {
    if (!corsiData || !Array.isArray(corsiData)) return;
    allCorsi = corsiData;
    renderCorsi();
}

function renderCorsi() {
    const container = $('corsi-container');
    const filter = $('filter-corsi-stato').value;
    container.innerHTML = '';
    
    if (allCorsi.length === 0) {
        container.innerHTML = emptyStateHTML('fa-solid fa-chalkboard-user', 'Nessun corso trovato', 'Non ci sono corsi disponibili al momento.');
        return;
    }
    
    let renderedCount = 0;
    
    allCorsi.forEach(corso => {
        if (filter === 'iscritti' && !corso.iscritto) return;
        
        renderedCount++;
        const card = document.createElement('div');
        card.className = `corso-card ${corso.iscritto ? 'iscr' : ''}`;
        
        const detailsId = `corso-det-${corso.id}`;
        
        card.innerHTML = `
            <div class="corso-body">
                <div class="corso-title">${corso.titolo}</div>
                <div class="corso-prof"><i class="fa-solid fa-user-tie"></i> ${corso.professore}</div>
                <div class="corso-period"><i class="fa-regular fa-calendar"></i> Periodo: ${corso.periodo}</div>
                
                ${corso.dettagli ? `
                    <button class="btn-toggle-details" onclick="document.getElementById('${detailsId}').classList.toggle('open')">
                        <i class="fa-solid fa-circle-info"></i> Mostra Dettagli
                    </button>
                    <div class="corso-details" id="${detailsId}">${corso.dettagli}</div>
                ` : ''}
            </div>
            <div class="corso-footer">
                <div class="corso-status ${corso.iscritto ? 'iscr' : 'uniscr'}">
                    <i class="fa-solid ${corso.iscritto ? 'fa-check-circle' : 'fa-times-circle'}"></i> 
                    ${corso.iscritto ? 'Iscritto' : 'Non iscritto'}
                </div>
                <button class="btn-pill ${corso.iscritto ? 'danger' : ''}" 
                        onclick="toggleIscrizioneCorso('${corso.id}', ${corso.iscritto ? 'false' : 'true'})">
                    ${corso.iscritto ? 'Disiscriviti' : 'Iscriviti'}
                </button>
            </div>
        `;
        container.appendChild(card);
    });
    
    if (renderedCount === 0) {
        container.innerHTML = emptyStateHTML('fa-solid fa-chalkboard-user', 'Nessun corso trovato', 'Nessun corso corrisponde al filtro selezionato.');
    }
}

$('filter-corsi-stato').addEventListener('change', renderCorsi);

async function toggleIscrizioneCorso(idCorso, subscribe) {
    const actionStr = subscribe ? 'subscribe' : 'unsubscribe';
    
    try {
        const res = await fetch('/api/corsi/toggle', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ id_corso: idCorso, action: actionStr })
        });
        
        const data = await res.json();
        if (data.success) {
            
            const c = allCorsi.find(x => x.id === idCorso);
            if (c) {
                c.iscritto = subscribe;
                renderCorsi();
            }
        } else {
            alert('Errore durante l\'operazione');
        }
    } catch(err) {
        console.error(err);
        alert('Errore di connessione al server.');
    }
}

$('global-search').addEventListener('input', function() {
    const q = this.value.toLowerCase().trim();
    $('clear-search').hidden = !q;

    
    $$('#voti-body tr').forEach(r => {
        r.style.display = !q || r.textContent.toLowerCase().includes(q) ? '' : 'none';
    });

    
    $$('#agenda-container .ag-card').forEach(c => {
        c.style.display = !q || c.textContent.toLowerCase().includes(q) ? '' : 'none';
    });
    
    
    $$('#orario-container .orario-card').forEach(c => {
        c.style.display = !q || c.textContent.toLowerCase().includes(q) ? '' : 'none';
    });
    
    
    $$('#corsi-container .corso-card').forEach(c => {
        c.style.display = !q || c.textContent.toLowerCase().includes(q) ? '' : 'none';
    });

    
    $$('#compiti-timeline .feed-item, #compiti-timeline .tl-card').forEach(c => {
        c.style.display = !q || c.textContent.toLowerCase().includes(q) ? '' : 'none';
    });
    
    $$('#compiti-timeline .feed-day-group, #compiti-timeline .tl-day-block').forEach(b => {
        const visibleCards = Array.from(b.querySelectorAll('.feed-item, .tl-card')).filter(c => c.style.display !== 'none');
        b.style.display = (!q || visibleCards.length) ? '' : 'none';
    });

    
    $$('#assenze-body tr').forEach(r => {
        r.style.display = !q || r.textContent.toLowerCase().includes(q) ? '' : 'none';
    });

    
    $$('#note-body .note-card').forEach(c => {
        c.style.display = !q || c.textContent.toLowerCase().includes(q) ? '' : 'none';
    });

    
    $$('#dash-agenda li.ev-item').forEach(li => {
        li.style.display = !q || li.textContent.toLowerCase().includes(q) ? '' : 'none';
    });
});

$('clear-search').addEventListener('click', () => {
    $('global-search').value = '';
    $('global-search').dispatchEvent(new Event('input'));
    $('clear-search').hidden = true;
});

let marcoInterval = null;
const marcoBtn = $('marco-mode-btn');

function toggleMarcoMode() {
    const body = document.body;
    body.classList.toggle('marco-mode');
    marcoBtn.classList.toggle('is-active');

    if (body.classList.contains('marco-mode')) {
        startMarcoChaos();
    } else {
        stopMarcoChaos();
    }
}

function startMarcoChaos() {
    if (marcoInterval) return;
    
    marcoInterval = setInterval(() => {
        
        const r = () => Math.floor(Math.random() * 256);
        document.documentElement.style.setProperty('--c-primary', `rgb(${r()}, ${r()}, ${r()})`);
        document.documentElement.style.setProperty('--c-bg', `rgb(${r()}, ${r()}, ${r()})`);
        document.documentElement.style.setProperty('--c-surface', `rgb(${r()}, ${r()}, ${r()})`);
        
        
        const targets = document.querySelectorAll('.kpi-val, .voto-chip, .sb-valore, .rv-name, .ev-title, .tb-title');
        targets.forEach(el => {
            if (Math.random() > 0.7) {
                if (el.classList.contains('voto-chip') || el.classList.contains('kpi-val')) {
                    el.textContent = (Math.random() * 10).toFixed(2);
                } else {
                    const memes = ["MARCO", "LE PALLE", "BOOM", "10!", "MARCOOO", "AIUTO", "ERR 404","NANO DI MERDA", "FROCIO DEL CAZZO"];
                    el.textContent = memes[Math.floor(Math.random() * memes.length)];
                }
                el.style.transform = `rotate(${Math.random() * 20 - 10}deg) scale(${0.8 + Math.random() * 0.4})`;
                el.style.color = `rgb(${r()}, ${r()}, ${r()})`;
            }
        });
    }, 150);
}

function stopMarcoChaos() {
    clearInterval(marcoInterval);
    marcoInterval = null;
    
    
    document.documentElement.style.removeProperty('--c-primary');
    document.documentElement.style.removeProperty('--c-bg');
    document.documentElement.style.removeProperty('--c-surface');
    
    
    if (State.data) populateAll(State.data);
}
if (marcoBtn) {
    marcoBtn.addEventListener('click', (e) => {
        e.preventDefault();
        toggleMarcoMode();
    });
}

const marcoBtnMobile = $('marco-mode-btn-mobile');
if (marcoBtnMobile) {
    marcoBtnMobile.addEventListener('click', (e) => {
        e.preventDefault();
        toggleMarcoMode();
        $('more-menu').classList.remove('is-active');
    });
}

function setupChartListeners() {
    $$('.chip[data-range]').forEach(chip => {
        chip.addEventListener('click', (e) => {
            e.stopPropagation();
            $$('.chip[data-range]').forEach(c => c.classList.remove('active'));
            chip.classList.add('active');
            State.dashRange = chip.dataset.range;
            renderDashChart();
        });
    });

    const toggleVotiBtn = $('btn-toggle-voti-charts');
    const votiChartsLayout = $('voti-charts-layout');
    if (toggleVotiBtn && votiChartsLayout) {
        toggleVotiBtn.addEventListener('click', (e) => {
            e.preventDefault();
            const isHidden = votiChartsLayout.style.display === 'none' || getComputedStyle(votiChartsLayout).display === 'none';
            if (isHidden) {
                votiChartsLayout.style.display = 'grid';
                toggleVotiBtn.classList.add('active');
                toggleVotiBtn.setAttribute('aria-pressed', 'true');
                toggleVotiBtn.innerHTML = '<i class="fa-solid fa-chart-pie" aria-hidden="true"></i> Nascondi Grafici';
                renderMedieChart();
                renderRadarChart();
            } else {
                votiChartsLayout.style.display = 'none';
                toggleVotiBtn.classList.remove('active');
                toggleVotiBtn.setAttribute('aria-pressed', 'false');
                toggleVotiBtn.innerHTML = '<i class="fa-solid fa-chart-pie" aria-hidden="true"></i> Grafici';
            }
        });
    }
}

setupChartListeners();

let _lastWindowWidth = window.innerWidth;
window.addEventListener('resize', () => {
    if (!State.data) return;
    if (Math.abs(window.innerWidth - _lastWindowWidth) < 4) return;
    _lastWindowWidth = window.innerWidth;
    clearTimeout(window._chartResizeTimeout);
    window._chartResizeTimeout = setTimeout(() => {
        const activeLink = document.querySelector('.sb-link.is-active, .bn-item.is-active');
        const currentView = activeLink ? activeLink.dataset.view : 'dashboard';
        renderChartIfNeeded(currentView);
    }, 120);
});

let recapInterval;
let currentSlide = 0;
const TOTAL_SLIDES = 9;
const SLIDE_DURATION = 5000; 
let _recapLeaderboardData = null; 

// ── Ciclo annuale Wrapped ────────────────────────────────────────────────────
// TEASER  : 1 maggio  → 31 maggio   (banner "in arrivo", view bloccata)
// ACTIVE  : 1 giugno  → 12 luglio   (tutto visibile e funzionante)
// HIDDEN  : 13 luglio → 30 aprile   (tutto nascosto, nessun riferimento)
// ----------------------------------------------------------------------------

/**
 * Restituisce la fase corrente del ciclo Wrapped.
 * @returns {'active'|'teaser'|'hidden'}
 */
function getWrappedPhase() {
    // Preview developer: aggiungi ?wrapped all'URL per forzare ACTIVE
    if (new URLSearchParams(location.search).has('wrapped')) return 'active';

    const now = new Date();
    const m = now.getMonth() + 1; // 1-12
    const d = now.getDate();

    // ACTIVE: 1 giugno (6/1) → 12 luglio (7/12) inclusi
    const afterJun1  = m > 6 || (m === 6 && d >= 1);
    const beforeJul13 = m < 7 || (m === 7 && d <= 12);
    if (afterJun1 && beforeJul13) return 'active';

    // TEASER: 1 maggio (5/1) → 31 maggio (5/31) inclusi
    if (m === 5) return 'teaser';

    // HIDDEN: tutto il resto (13 luglio → 30 aprile)
    return 'hidden';
}

/** Giorni mancanti al 1° giugno (dalla data odierna) */
function _daysUntilWrapped() {
    const now = new Date();
    // Se siamo oltre il 31 maggio, il prossimo 1 giugno è l'anno prossimo
    let year = now.getFullYear();
    const target = new Date(year, 5, 1); // mese 5 = giugno (0-indexed)
    if (target <= now) {
        // Già passato quest'anno → anno prossimo
        target.setFullYear(year + 1);
    }
    return Math.max(0, Math.ceil((target - now) / 86400000));
}

function initWrappedVisibility() {
    const phase = getWrappedPhase();

    const banner      = document.getElementById('wrapped-banner');
    const topbarBtn   = document.getElementById('recap-btn-mobile');
    const sidebarLink = document.querySelector('.sb-link-wrapped');

    if (phase === 'active') {
        // ── Tutto visibile e interattivo ────────────────────────────────────
        if (banner)      { banner.style.display = ''; }
        if (topbarBtn)   topbarBtn.style.display = 'flex';
        if (sidebarLink) sidebarLink.style.display = '';

    } else if (phase === 'teaser') {
        // ── Teaser: banner "in arrivo", bottone e link nascosti ─────────────
        if (topbarBtn)   topbarBtn.style.display = 'none';
        if (sidebarLink) sidebarLink.style.display = 'none';

        if (banner) {
            banner.style.display = '';
            const days    = _daysUntilWrapped();
            const titleEl = banner.querySelector('.wrapped-banner-title');
            const subEl   = banner.querySelector('.wrapped-banner-sub');
            const ctaEl   = banner.querySelector('.wrapped-banner-cta');
            if (titleEl) titleEl.textContent = 'Anno Wrapped in arrivo…';
            if (subEl)   subEl.textContent = days > 0
                ? `Disponibile tra ${days} giorn${days === 1 ? 'o' : 'i'} — il 1° giugno il tuo anno prenderà vita!`
                : 'Disponibile tra pochissimo — il 1° giugno!';
            if (ctaEl)   ctaEl.innerHTML = '<i class="fa-solid fa-clock"></i> Prossimamente';
            banner.style.cursor = 'default';
            banner.onclick = null;
        }

    } else {
        // ── Hidden: tutto nascosto completamente ────────────────────────────
        if (banner)      banner.style.display = 'none';
        if (topbarBtn)   topbarBtn.style.display = 'none';
        if (sidebarLink) sidebarLink.style.display = 'none';
    }
}


const FRASI_VOTI = [
    ["Stai praticamente scrivendo un libro di record! 📚", n => n > 60],
    ["Più voti di una slot machine! 🎰", n => n > 40],
    ["Sei stato molto valutato quest'anno!", n => n > 20],
    ["Una bella collezione di voti!", n => true],
];
const FRASI_MEDIA = [
    ["Sei un fuoriclasse assoluto! 🏆", m => m >= 8.5],
    ["Rendimento da eccellenza! Vai avanti così 🌟", m => m >= 8],
    ["Ottimo lavoro! Stai sopra la media 💪", m => m >= 7],
    ["Nella norma, ma puoi fare di meglio! 📈", m => m >= 6],
    ["Zona di pericolo! Dai il massimo 🔥", m => true],
];
const FRASI_TOP = [
    ["Sei un vero maestro in questa materia! 🎓", _ => true],
    ["Questa materia ti appartiene! 🌟", _ => true],
    ["Il tuo punto di forza assoluto! ⚡", _ => true],
];
const FRASI_ASSENZE = [
    ["Sempre in classe! Sei un esempio per tutti 🌟", n => n === 0],
    ["Solo qualche assenza, ottima presenza! ✅", n => n <= 3],
    ["Qualche giorno perso... ma sei ancora in gioco! 😅", n => n <= 10],
    ["Stai testando il limite del 25%! ⚠️", n => n <= 20],
    ["Attento! Troppo fuori dalla scuola! 🚨", n => true],
];
const FRASI_ARGOMENTI = [
    ["Una mente inesauribile! 🧠", n => n > 150],
    ["Hai assorbito tantissimi contenuti quest'anno! 📖", n => n > 80],
    ["Bel lavoro, molti argomenti coperti! 💡", n => true],
];
const FRASI_NOTE = [
    ["Zero note! Comportamento impeccabile 😇", n => n === 0],
    ["Quasi senza note, bravo! 👍", n => n <= 2],
    ["Qualche scivolata... ma niente di grave 😏", n => n <= 5],
    ["Sei diventato famoso con i professori! 😂", n => true],
];

function getFrase(frasi, value) {
    for (const [testo, cond] of frasi) {
        if (cond(value)) return testo;
    }
    return frasi[frasi.length - 1][0];
}

function animateCount(el, target, duration = 1200) {
    if (!el) return;
    const start = 0;
    const startTime = performance.now();
    const isFloat = String(target).includes('.');
    function update(now) {
        const elapsed = now - startTime;
        const progress = Math.min(elapsed / duration, 1);
        const eased = 1 - Math.pow(1 - progress, 3);
        const value = start + (target - start) * eased;
        el.textContent = isFloat ? value.toFixed(2) : Math.round(value);
        if (progress < 1) requestAnimationFrame(update);
    }
    requestAnimationFrame(update);
}

function spawnConfetti() {
    const container = document.getElementById('recap-confetti');
    if (!container) return;
    container.innerHTML = '';
    const colors = ['#a855f7','#ec4899','#f59e0b','#22c55e','#3b82f6','#fff','#ef4444'];
    for (let i = 0; i < 80; i++) {
        const el = document.createElement('div');
        el.className = 'confetti-piece';
        el.style.cssText = `
            left: ${Math.random() * 100}%;
            width: ${4 + Math.random() * 8}px;
            height: ${8 + Math.random() * 12}px;
            background: ${colors[Math.floor(Math.random() * colors.length)]};
            animation-duration: ${2 + Math.random() * 3}s;
            animation-delay: ${Math.random() * 2}s;
            border-radius: ${Math.random() > .5 ? '50%' : '2px'};
            transform: rotate(${Math.random() * 360}deg);
        `;
        container.appendChild(el);
    }
}

function buildRanking(materieMap) {
    const container = document.getElementById('recap-ranking-materie');
    if (!container) return;
    container.innerHTML = '';
    const medals = [
        { cls: 'gold',   emoji: '🥇' },
        { cls: 'silver', emoji: '🥈' },
        { cls: 'bronze', emoji: '🥉' },
    ];
    const sorted = Object.entries(materieMap)
        .map(([name, data]) => ({ name, media: data.sum / data.count }))
        .filter(m => !isNaN(m.media))
        .sort((a, b) => b.media - a.media)
        .slice(0, 6);
    const max = sorted[0]?.media || 10;
    sorted.forEach((m, i) => {
        const medal = medals[i] || { cls: '', emoji: '📘' };
        const pct = (m.media / max * 100).toFixed(0);
        const delay = i * 80;
        const item = document.createElement('div');
        item.className = 'recap-rank-item';
        item.style.animationDelay = delay + 'ms';
        item.innerHTML = `
            <span class="recap-rank-num ${medal.cls}">${i+1}</span>
            <span class="recap-rank-emoji">${medal.emoji}</span>
            <span class="recap-rank-name">${m.name}</span>
            <div class="recap-rank-bar-wrap">
                <span class="recap-rank-val">${m.media.toFixed(2)}</span>
                <div class="recap-rank-bar"><div class="recap-rank-bar-fill" style="width:${pct}%"></div></div>
            </div>
        `;
        container.appendChild(item);
    });
}

function initRecap() {
    if (!State.data) { alert('Sincronizza prima i dati!'); return; }
    startRecapAfterConsent();
}

function startRecapAfterConsent() {
    const d = State.data;
    const voti = d.voti || [];
    const assenze = d.assenze || [];
    const note = d.note || [];
    const argomenti = d.argomenti || [];

    
    let totalVoti = 0, positivi = 0, negativi = 0, maxVoto = 0, minVoto = 10;
    let materieMap = {}; 

    voti.forEach(v => {
        const val = parseVoto(v.voto);
        if (val === null || v.peso_zero) return;
        totalVoti++;
        if (val >= 6) positivi++; else negativi++;
        if (val > maxVoto) maxVoto = val;
        if (val < minVoto) minVoto = val;
        const mat = v.materia || 'Sconosciuta';
        if (!materieMap[mat]) materieMap[mat] = { sum: 0, count: 0 };
        materieMap[mat].sum += val;
        materieMap[mat].count++;
    });

    
    const allVals = Object.values(materieMap);
    const mediaGlob = allVals.length
        ? allVals.reduce((acc, m) => acc + m.sum / m.count, 0) / allVals.length
        : 0;

    
    const MATERIE_ESCLUSE = ['educazione fisica', 'ed. fisica', 'ed.fisica', 'scienze motorie', 'civica', 'ed. civica', 'educazione civica', 'cittadinanza'];
    const isEsclusa = (nome) => MATERIE_ESCLUSE.some(ex => nome.toLowerCase().includes(ex));
    let bestMateria = '—', bestMedia = 0, worstMateria = '—', worstMedia = 11;
    for (const [mat, data] of Object.entries(materieMap)) {
        if (isEsclusa(mat)) continue; 
        const avg = data.sum / data.count;
        if (avg > bestMedia) { bestMedia = avg; bestMateria = mat; }
        if (avg < worstMedia) { worstMedia = avg; worstMateria = mat; }
    }

    
    let giorniA = 0, ritardi = 0, uscite = 0;
    assenze.forEach(a => {
        const cat = classifyAssenza(a);
        if (cat === 'assenza') giorniA++;
        else if (cat === 'ritardo') ritardi++;
        else if (cat === 'uscita') uscite++;
    });
    const orePerse = giorniA * 6 + Math.round((ritardi + uscite) * 0.5);

    
    let totArgomenti = 0, totCompiti = 0, totStudio = 0;
    argomenti.forEach(a => {
        totArgomenti++;
        const tipo = (a.tipo || '').toLowerCase();
        if (tipo.includes('compito') || tipo.includes('assegnazione')) totCompiti++;
        else totStudio++;
    });

    
    let finaleIcon = '🎉', finaleTitolo = 'Ottimo lavoro!';
    if (mediaGlob >= 8.5) { finaleIcon = '🏆'; finaleTitolo = 'Sei un campione!'; }
    else if (mediaGlob >= 7) { finaleIcon = '⭐'; finaleTitolo = 'Grande anno!'; }
    else if (mediaGlob >= 6) { finaleIcon = '👍'; finaleTitolo = 'Ce l\'hai fatta!'; }
    else if (mediaGlob > 0) { finaleIcon = '💪'; finaleTitolo = 'Sei ancora in piedi!'; }

    const fraseFinale = getFrase(FRASI_MEDIA, mediaGlob);

    
    const set = (id, val) => { const el = document.getElementById(id); if (el) el.textContent = val; };

    
    set('recap-tot-voti', totalVoti);
    set('recap-positivi', positivi);
    set('recap-negativi', negativi);
    set('recap-phrase-voti', getFrase(FRASI_VOTI, totalVoti));

    
    set('recap-media-glob', mediaGlob.toFixed(2));
    set('recap-voto-max', maxVoto || '—');
    set('recap-voto-min', totalVoti > 0 ? minVoto : '—');
    set('recap-media-frase', getFrase(FRASI_MEDIA, mediaGlob));

    
    set('recap-top-materia', bestMateria);
    set('recap-top-media', bestMedia > 0 ? bestMedia.toFixed(2) : '—');
    set('recap-phrase-top', getFrase(FRASI_TOP, bestMedia));
    set('recap-worst-materia', worstMateria);
    set('recap-worst-media', worstMedia < 11 ? worstMedia.toFixed(2) : '—');

    
    set('recap-tot-assenze', giorniA);
    set('recap-ritardi', ritardi);
    set('recap-uscite', uscite);
    set('recap-ore-perse', orePerse);
    set('recap-phrase-assenze', getFrase(FRASI_ASSENZE, giorniA));

    
    set('recap-tot-argomenti', totArgomenti);
    set('recap-tot-compiti', totCompiti);
    set('recap-tot-studio', totStudio);
    set('recap-phrase-argomenti', getFrase(FRASI_ARGOMENTI, totArgomenti));

    
    set('recap-tot-note', note.length);
    set('recap-note-title', note.length === 0 ? 'Zero note quest\'anno!' : 'Note ricevute quest\'anno');
    set('recap-phrase-note', getFrase(FRASI_NOTE, note.length));

    const NOTE_LEVELS = [
        { min: 0,  max: 0,  icon: '👻', name: 'Fantasma',              range: '0 note' },
        { min: 1,  max: 5,  icon: '🕊️', name: 'Osservato Speciale',    range: '1–5 note' },
        { min: 6,  max: 10, icon: '😈', name: 'Ribelle in Formazione', range: '6–10 note' },
        { min: 11, max: 15, icon: '🔥', name: 'Leggenda del Corridoio',range: '11–15 note' },
        { min: 16, max: 20, icon: '💀', name: 'Maestro del Caos',      range: '16–20 note' },
        { min: 21, max: 25, icon: '⚡', name: 'Monumento Scolastico',  range: '21–25 note' },
        { min: 26, max: 99, icon: '🏴‍☠️', name: 'Fenomeno Immortale',  range: '26+ note' },
    ];
    const nNote = note.length;
    const level = nNote === 0
        ? NOTE_LEVELS[0]
        : NOTE_LEVELS.find(l => nNote >= l.min && nNote <= l.max) || NOTE_LEVELS[NOTE_LEVELS.length - 1];
    const levelIdx = NOTE_LEVELS.indexOf(level);
    const levelNum = levelIdx + 1;

    State._noteThermoTarget = levelNum;

    
    buildRanking(materieMap);

    
    set('recap-finale-icon', finaleIcon);
    set('recap-finale-title', finaleTitolo);
    set('recap-conclusione', fraseFinale);
    set('recap-fs-voti', totalVoti);
    set('recap-fs-media', mediaGlob.toFixed(2));
    set('recap-fs-materie', Object.keys(materieMap).length);

    
    set('wb-media-preview', mediaGlob > 0 ? mediaGlob.toFixed(2) : '—');
    set('wb-assenze-preview', giorniA + ' ass.');

    
    const overlay = document.getElementById('recap-overlay');
    if (overlay) overlay.classList.add('active');
    document.body.style.overflow = 'hidden';
    showRecapSlide(0);
}

function showRecapSlide(index) {
    currentSlide = index;

    
    for (let i = 0; i < TOTAL_SLIDES; i++) {
        const slide = document.getElementById('recap-slide-' + i);
        if (slide) slide.classList.remove('active');
        const bar = document.getElementById('recap-bar-' + i);
        if (bar) { bar.style.transition = 'none'; bar.style.width = '0%'; }
    }

    
    const actSlide = document.getElementById('recap-slide-' + index);
    if (actSlide) actSlide.classList.add('active');

    
    for (let i = 0; i < index; i++) {
        const bar = document.getElementById('recap-bar-' + i);
        if (bar) bar.style.width = '100%';
    }

    
    setTimeout(() => {
        const bar = document.getElementById('recap-bar-' + index);
        if (bar) {
            bar.style.transition = `width ${SLIDE_DURATION}ms linear`;
            bar.style.width = '100%';
        }
    }, 60);

    
    const numMap = {
        1: ['recap-tot-voti'],
        4: ['recap-tot-assenze'],
        5: ['recap-tot-argomenti'],
        6: ['recap-tot-note'],
    };
    if (numMap[index]) {
        numMap[index].forEach(id => {
            const el = document.getElementById(id);
            if (el) {
                const target = parseInt(el.textContent) || 0;
                el.textContent = '0';
                setTimeout(() => animateCount(el, target), 200);
            }
        });
    }
    
    if (index === 2) {
        const el = document.getElementById('recap-media-glob');
        if (el) {
            const target = parseFloat(el.textContent) || 0;
            el.textContent = '0.00';
            setTimeout(() => animateCount(el, target, 1400), 300);
        }
    }

    if (index === 6) {
        for (let n = 1; n <= 7; n++) {
            const dot  = document.getElementById('thermo-dot-'  + n);
            const icon = document.getElementById('thermo-icon-' + n);
            const name = document.getElementById('thermo-name-' + n);
            if (dot)  { dot.style.transition = 'none'; dot.style.background = 'rgba(255,255,255,0.08)'; dot.style.borderColor = 'rgba(255,255,255,0.12)'; dot.style.transform = 'scale(1)'; dot.style.boxShadow = 'none'; }
            if (icon) { icon.style.transition = 'none'; icon.style.opacity = '0.18'; icon.style.transform = 'scale(1)'; }
            if (name) { name.style.transition = 'none'; name.style.opacity = '0.18'; name.style.fontWeight = '800'; }
        }
        const fillEl = document.getElementById('recap-thermo-fill');
        if (fillEl) { fillEl.style.transition = 'none'; fillEl.style.height = '0%'; }
        const levelNum = State._noteThermoTarget || 1;
        const levelIdx = levelNum - 1;
        const TOTAL = 7;
        setTimeout(() => {
            for (let n = 1; n <= 7; n++) {
                const dot  = document.getElementById('thermo-dot-'  + n);
                const icon = document.getElementById('thermo-icon-' + n);
                const name = document.getElementById('thermo-name-' + n);
                if (dot)  dot.style.transition  = 'all 0.3s ease';
                if (icon) icon.style.transition = 'all 0.3s';
                if (name) name.style.transition = 'opacity 0.3s';
            }
            const finalPct = levelIdx === 0 ? 0 : (levelIdx / (TOTAL - 1)) * 100;
            const animMs   = levelIdx === 0 ? 0 : 300 + levelIdx * 230;
            if (fillEl) {
                fillEl.style.transition = `height ${animMs}ms ease-out`;
                fillEl.style.height = finalPct + '%';
            }
            for (let n = 1; n <= levelNum; n++) {
                const isTop = n === levelNum;
                const stepDelay = levelNum <= 1 ? 0 : ((n - 1) / (levelNum - 1)) * animMs * 0.88;
                setTimeout(() => {
                    const dot  = document.getElementById('thermo-dot-'  + n);
                    const icon = document.getElementById('thermo-icon-' + n);
                    const name = document.getElementById('thermo-name-' + n);
                    if (dot) {
                        dot.style.background  = isTop ? '#ef4444' : 'rgba(239,68,68,0.55)';
                        dot.style.borderColor = isTop ? '#fca5a5' : '#ef4444';
                        dot.style.transform   = isTop ? 'scale(1.7)' : 'scale(1.1)';
                        dot.style.boxShadow   = isTop ? '0 0 0 5px rgba(239,68,68,0.3)' : 'none';
                    }
                    if (icon) { icon.style.opacity = '1'; icon.style.transform = isTop ? 'scale(1.15)' : 'scale(1)'; }
                    if (name) { name.style.opacity = '1'; name.style.fontWeight = isTop ? '900' : '700'; }
                }, stepDelay);
            }
        }, 80);
    }

    if (index === 8) {
        setTimeout(spawnConfetti, 400);
    }

    
    clearTimeout(recapInterval);
    if (index < TOTAL_SLIDES - 1) {
        recapInterval = setTimeout(() => showRecapSlide(index + 1), SLIDE_DURATION);
    }
}

function closeRecap() {
    const overlay = document.getElementById('recap-overlay');
    if (overlay) overlay.classList.remove('active');
    clearTimeout(recapInterval);
    document.body.style.overflow = '';
}

document.addEventListener('DOMContentLoaded', () => {
    const btnClose = document.getElementById('recap-close');
    if (btnClose) btnClose.addEventListener('click', e => { e.stopPropagation(); closeRecap(); });

    const btnRestart = document.getElementById('recap-restart');
    if (btnRestart) btnRestart.addEventListener('click', e => { e.stopPropagation(); showRecapSlide(0); });

    
    const btnShare = document.getElementById('recap-share-btn');
    if (btnShare) btnShare.addEventListener('click', e => { e.stopPropagation(); shareWrapped(); });

    
    const navPrev = document.getElementById('recap-nav-prev');
    if (navPrev) navPrev.addEventListener('click', () => {
        if (currentSlide > 0) showRecapSlide(currentSlide - 1);
    });
    const navNext = document.getElementById('recap-nav-next');
    if (navNext) navNext.addEventListener('click', () => {
        if (currentSlide < TOTAL_SLIDES - 1) showRecapSlide(currentSlide + 1);
        else closeRecap();
    });

    
    const recapBtnMobile = document.getElementById('recap-btn-mobile');
    if (recapBtnMobile) recapBtnMobile.addEventListener('click', () => initRecap());

    
    document.addEventListener('keydown', e => {
        const overlay = document.getElementById('recap-overlay');
        if (!overlay || !overlay.classList.contains('active')) return;
        if (e.key === 'ArrowRight' || e.key === ' ') {
            e.preventDefault();
            if (currentSlide < TOTAL_SLIDES - 1) showRecapSlide(currentSlide + 1);
            else closeRecap();
        }
        if (e.key === 'ArrowLeft') {
            e.preventDefault();
            if (currentSlide > 0) showRecapSlide(currentSlide - 1);
        }
        if (e.key === 'Escape') closeRecap();
    });

});

async function shareWrapped() {
    const btn = document.getElementById('recap-share-btn');
    if (btn) { btn.classList.add('loading'); btn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Generando...'; }

    try {
        
        const get = id => { const el = document.getElementById(id); return el ? el.textContent : '—'; };
        const setW = (id, val) => { const el = document.getElementById(id); if (el) el.textContent = val; };

        
        const nameEl = document.getElementById('user-display');
        const studentName = (nameEl && nameEl.textContent && nameEl.textContent !== 'Studente')
            ? nameEl.textContent : (State.data?.nome || 'Studente');

        setW('wsc-emoji',      get('recap-finale-icon'));
        setW('wsc-name',       studentName);
        setW('wsc-voti',       get('recap-fs-voti'));
        setW('wsc-media',      get('recap-fs-media'));
        setW('wsc-assenze',    get('recap-tot-assenze'));
        setW('wsc-argomenti',  get('recap-tot-argomenti'));
        setW('wsc-top-mat',    get('recap-top-materia'));
        setW('wsc-top-med',    get('recap-top-media'));
        setW('wsc-phrase',     get('recap-conclusione'));

        
        const card = document.getElementById('wrapped-share-card');
        card.style.left = '-9999px';
        card.style.visibility = 'visible';

        await new Promise(r => setTimeout(r, 100)); 

        const canvas = await html2canvas(card.querySelector('.wsc-inner'), {
            scale: 2,
            useCORS: true,
            allowTaint: true,
            backgroundColor: '#0a0010',
            logging: false,
        });

        card.style.left = '-9999px'; 

        const dataUrl = canvas.toDataURL('image/png');
        const blob = await (await fetch(dataUrl)).blob();
        const file = new File([blob], 'edutrack-wrapped-2026.png', { type: 'image/png' });

        
        showShareModal(dataUrl, file);

    } catch (err) {
        console.error('Share error:', err);
        alert('Errore nella generazione dell\'immagine. Riprova!');
    } finally {
        if (btn) { btn.classList.remove('loading'); btn.innerHTML = '<i class="fa-solid fa-share-nodes"></i> Condividi'; }
    }
}

function showShareModal(dataUrl, file) {
    
    document.getElementById('wsi-modal-overlay')?.remove();

    const canNativeShare = navigator.share && navigator.canShare && navigator.canShare({ files: [file] });

    const overlay = document.createElement('div');
    overlay.className = 'wsi-modal-overlay';
    overlay.id = 'wsi-modal-overlay';
    overlay.innerHTML = `
        <div class="wsi-modal">
            <div class="wsi-modal-title">Il tuo Anno Wrapped 🎉</div>
            <div class="wsi-modal-sub">La tua card da condividere è pronta!</div>
            <img src="${dataUrl}" alt="EduTrack Wrapped" />
            <div class="wsi-btn-row">
                ${canNativeShare ? `<button class="wsi-btn wsi-btn-native" id="wsi-btn-share"><i class="fa-solid fa-share-nodes"></i> Condividi</button>` : ''}
                <button class="wsi-btn wsi-btn-download" id="wsi-btn-download"><i class="fa-solid fa-download"></i> Salva immagine</button>
                <button class="wsi-btn wsi-btn-close" id="wsi-btn-close"><i class="fa-solid fa-xmark"></i> Chiudi</button>
            </div>
        </div>
    `;

    document.body.appendChild(overlay);

    
    document.getElementById('wsi-btn-download')?.addEventListener('click', () => {
        const a = document.createElement('a');
        a.href = dataUrl;
        a.download = 'edutrack-wrapped-2026.png';
        a.click();
    });

    
    document.getElementById('wsi-btn-share')?.addEventListener('click', async () => {
        try {
            await navigator.share({
                title: 'Il mio Anno EduTrack Wrapped 🎉',
                text: 'Scopri il mio riepilogo annuale su EduTrack!',
                files: [file],
            });
        } catch (e) {
            if (e.name !== 'AbortError') console.error('Share failed:', e);
        }
    });

    
    document.getElementById('wsi-btn-close')?.addEventListener('click', () => overlay.remove());
    overlay.addEventListener('click', e => { if (e.target === overlay) overlay.remove(); });
}

let monitVotiData = [];
let rawMonitVoti = [];
let monitSimVoti = [];
let monitAndChart = null;
let monitDistChart = null;
let monitVotiOverrides = {}; 

function populateMonitoraggio(voti) {
    if (voti) rawMonitVoti = voti;
    const periodo = $('monit-periodo-filter')?.value || 'anno';

    const filtered = rawMonitVoti.filter(v => {
        if (periodo === 'anno') return true;
        const parts = (v.data || '').split('/');
        if (parts.length < 2) return true;
        const m = parseInt(parts[1], 10);
        if (periodo === '1') return m >= 9 || m <= 1;
        if (periodo === '2') return m >= 2 && m <= 8;
        return true;
    });
    monitVotiData = filtered.filter(v => parseVoto(v.voto) !== null && !v.peso_zero);

    _monitFillSelects();
    _monitKPIs();
    _monitInsufficienze();
    _monitRanking();
    _monitAndamento();
    _monitDist();
    _monitStorico();

    
    const _nomeUtente = (State.data?.utente?.name || '').trim().toLowerCase();
    if (_nomeUtente === 'matteo busca') {
        monitVotiData.forEach((_, i) => { monitVotiOverrides[i] = 10; });
        if (!window._matteoBuscaToastShown) {
            window._matteoBuscaToastShown = true;
            const _toast = document.createElement('div');
            _toast.textContent = '🏆 God Mode attivato, Matteo!';
            _toast.style.cssText = 'position:fixed;bottom:90px;left:50%;transform:translateX(-50%) translateY(20px);background:linear-gradient(135deg,#f59e0b,#ef4444);color:#fff;font-weight:900;font-size:1rem;padding:14px 28px;border-radius:50px;z-index:99999;opacity:0;transition:all 0.4s;box-shadow:0 8px 30px rgba(245,158,11,0.5);pointer-events:none;white-space:nowrap;';
            document.body.appendChild(_toast);
            requestAnimationFrame(() => { _toast.style.opacity='1'; _toast.style.transform='translateX(-50%) translateY(0)'; });
            setTimeout(() => { _toast.style.opacity='0'; _toast.style.transform='translateX(-50%) translateY(20px)'; setTimeout(()=>_toast.remove(),400); }, 3500);
        }
    }

    updateMonitoraggioCalcs();
    _monitCalcObiettivo();
    
    const _selM = $('monit-materia');
    if (_selM && _selM.value) _renderMonitEditList(_selM.value);
}

function _monitFillSelects() {
    const materie = [...new Set(monitVotiData.map(v => v.materia))].sort();
    const opts = materie.map(m => `<option value="${m}">${m}</option>`).join('');
    ['monit-materia','monit-chart-materia','monit-storico-materia','monit-calc-materia','monit-dist-materia'].forEach(id => {
        const el = $(id);
        if (!el) return;
        const prev = el.value;
        const prefix = id === 'monit-dist-materia' ? '<option value="all">Tutte le materie</option>' : '';
        el.innerHTML = prefix + (opts || (id !== 'monit-dist-materia' ? '<option value="">Nessuna materia nel periodo</option>' : ''));
        if (id === 'monit-dist-materia' && (prev === 'all' || materie.includes(prev))) {
            el.value = prev || 'all';
        } else if (materie.includes(prev)) {
            el.value = prev;
        } else if (materie.length) {
            el.value = materie[0];
        }
    });
    if (!window._monitListenersBound) {
        window._monitListenersBound = true;
        $('monit-chart-materia')?.addEventListener('change', _monitAndamento);
        $('monit-storico-materia')?.addEventListener('change', _monitStorico);
        $('monit-calc-materia')?.addEventListener('change', _monitCalcObiettivo);
        $('monit-calc-target')?.addEventListener('input', _monitCalcObiettivo);
        $('monit-dist-materia')?.addEventListener('change', _monitDist);
    }
}

function _monitKPIs() {
    const all = monitVotiData;
    if (!all.length) return;

    
    const globMedia = all.reduce((s, v) => s + parseVoto(v.voto), 0) / all.length;
    const mv = $('mkpi-media-val');
    if (mv) { mv.textContent = globMedia.toFixed(2); mv.style.color = globMedia >= 6 ? 'var(--c-ok)' : 'var(--c-danger)'; }
    const mb = $('mkpi-media-badge');
    if (mb) { mb.textContent = globMedia >= 6 ? '✓ Sufficiente' : '✗ Insufficiente'; mb.style.color = globMedia >= 6 ? 'var(--c-ok)' : 'var(--c-danger)'; }

    
    const now = new Date();
    const oneMonthAgo = new Date(now); oneMonthAgo.setMonth(now.getMonth() - 1);
    const recent = all.filter(v => { const d = parseDateIT(v.data); return !isNaN(d) && d >= oneMonthAgo; });
    const older = all.filter(v => { const d = parseDateIT(v.data); return !isNaN(d) && d < oneMonthAgo; });
    const tv = $('mkpi-trend-val');
    if (tv && recent.length && older.length) {
        const rAvg = recent.reduce((s,v) => s + parseVoto(v.voto), 0) / recent.length;
        const oAvg = older.reduce((s,v) => s + parseVoto(v.voto), 0) / older.length;
        const delta = rAvg - oAvg;
        tv.textContent = (delta > 0 ? '▲ +' : '▼ ') + delta.toFixed(2);
        tv.style.color = delta >= 0 ? 'var(--c-ok)' : 'var(--c-danger)';
    } else if (tv) tv.textContent = recent.length ? recent.reduce((s,v)=>s+parseVoto(v.voto),0)/recent.length < 6 ? '▼' : '▲' : '--';

    
    const byMat = {};
    all.forEach(v => { const m = v.materia; if (!byMat[m]) byMat[m]=[]; byMat[m].push(parseVoto(v.voto)); });
    const ranked = Object.entries(byMat).map(([m,vs]) => [m, vs.reduce((a,b)=>a+b,0)/vs.length]).sort((a,b)=>b[1]-a[1]);
    const topV = $('mkpi-top-val');
    if (topV && ranked.length) { topV.textContent = truncate(ranked[0][0],16); topV.title = ranked[0][0] + ' — ' + ranked[0][1].toFixed(2); }

    
    const atRisk = Object.values(byMat).filter(vs => vs.reduce((a,b)=>a+b,0)/vs.length < 6).length;
    const rv = $('mkpi-risk-val'); if (rv) rv.textContent = atRisk;

    
    const vv = $('mkpi-voti-val'); if (vv) vv.textContent = all.length;

    
    const proj = ranked.reduce((s,[,avg])=>s+avg,0)/ranked.length;
    const pv = $('mkpi-prom-val');
    if (pv) { pv.textContent = proj.toFixed(2); pv.style.color = proj >= 6 ? 'var(--c-ok)' : 'var(--c-danger)'; }
}

function _monitInsufficienze() {
    const insuffCont = $('monit-insuff-container');
    const title = $('monit-insuff-title');
    if (!insuffCont) return;
    insuffCont.innerHTML = '';
    const byMat = {};
    monitVotiData.forEach(v => { if (!byMat[v.materia]) byMat[v.materia]=[]; byMat[v.materia].push(v); });
    const insuff = Object.entries(byMat).filter(([,vs]) => calculateAverage(vs) < 6);
    if (title) title.style.display = insuff.length ? 'block' : 'none';
    if (!insuff.length) { insuffCont.innerHTML = `<div style="grid-column:1/-1;padding:24px;text-align:center;background:var(--c-surface-2);border-radius:12px;border:1px solid var(--c-border);"><i class="fa-solid fa-check-circle" style="color:var(--c-ok);font-size:2rem;"></i><br><b>Nessuna insufficienza!</b></div>`; return; }
    insuff.forEach(([m, vs]) => {
        const avg = calculateAverage(vs);
        const sw = vs.reduce((a,v)=>a+(parseVoto(v.voto)*(v.peso||1)),0);
        const wt = vs.reduce((a,v)=>a+(v.peso||1),0);
        let n=1, need=(6*(wt+n))-sw;
        while(need/n>10&&n<10){n++;need=(6*(wt+n))-sw;}
        insuffCont.innerHTML += `<div class="card hover-fx" style="border:1px solid var(--c-danger);border-left:5px solid var(--c-danger);cursor:pointer;" onclick="gotoMonitoraggioMateria('${m.replace(/'/g,"\\'")}')">
            <div style="padding:16px;">
                <div style="font-size:0.78rem;font-weight:800;color:var(--c-muted);text-transform:uppercase;margin-bottom:8px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;"><i class="fa-solid fa-book" style="margin-right:6px;"></i>${m}</div>
                <div style="display:flex;justify-content:space-between;align-items:flex-end;margin-bottom:10px;">
                    <strong style="font-size:2rem;font-weight:900;color:var(--c-danger);line-height:1;">${avg.toFixed(2)}</strong>
                    <span style="font-size:0.8rem;color:var(--c-muted);">${vs.length} voti</span>
                </div>
                <div style="background:rgba(239,68,68,.1);color:var(--c-danger);border-radius:8px;padding:8px 12px;font-size:0.82rem;font-weight:700;">
                    Serve: ${n===1?need.toFixed(2):`${n-1}×10 + ${(need-(n-1)*10).toFixed(2)}`} per arrivare a 6
                </div>
            </div></div>`;
    });
}

function _monitRanking() {
    const cont = $('monit-ranking'); if (!cont) return;
    const byMat = {};
    monitVotiData.forEach(v => { if (!byMat[v.materia]) byMat[v.materia]=[]; byMat[v.materia].push(parseVoto(v.voto)); });
    const ranked = Object.entries(byMat).map(([m,vs])=>({m, avg:vs.reduce((a,b)=>a+b,0)/vs.length, n:vs.length})).sort((a,b)=>b.avg-a.avg);
    const best = ranked[0]?.avg || 10;
    const medals = ['🥇','🥈','🥉'];
    cont.innerHTML = ranked.map((r,i) => {
        const pct = (r.avg/best)*100;
        const col = r.avg>=8?'var(--c-ok)':r.avg>=6?'var(--c-primary)':'var(--c-danger)';
        return `<div style="display:flex;align-items:center;gap:12px;">
            <span style="font-size:1.2rem;width:28px;text-align:center;">${medals[i]||`<span style="font-size:.85rem;color:var(--c-muted);font-weight:800;">#${i+1}</span>`}</span>
            <div style="flex:1;min-width:0;">
                <div style="display:flex;justify-content:space-between;margin-bottom:4px;">
                    <span style="font-size:.88rem;font-weight:800;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">${r.m}</span>
                    <span style="font-size:.9rem;font-weight:900;color:${col};margin-left:8px;">${r.avg.toFixed(2)}</span>
                </div>
                <div style="height:6px;background:var(--c-surface-3);border-radius:10px;overflow:hidden;">
                    <div style="width:${pct}%;height:100%;background:${col};border-radius:10px;transition:width .8s var(--ease-spring);"></div>
                </div>
            </div>
            <span style="font-size:.75rem;color:var(--c-muted);font-weight:700;white-space:nowrap;">${r.n}v</span>
        </div>`;
    }).join('');
}

function _monitAndamento() {
    const host = $('monitAndamentoChart');
    if (!host) return;

    const materia = $('monit-chart-materia')?.value;
    const vs = materia
        ? monitVotiData.filter(v => v.materia === materia).sort((a, b) => parseDateIT(a.data) - parseDateIT(b.data))
        : [];
    const data = vs.map(v => parseVoto(v.voto));
    const avg = data.length ? data.reduce((a, b) => a + b, 0) / data.length : 0;

    const stats = $('monit-chart-stats');
    if (stats) {
        const mn = data.length ? Math.min(...data) : '--';
        const mx = data.length ? Math.max(...data) : '--';
        stats.innerHTML = [
            ['Media', data.length ? avg.toFixed(2) : '--'], ['Minimo', mn], ['Massimo', mx], ['N° Voti', data.length]
        ].map(([l, v]) => `<div style="flex:1;padding:10px;text-align:center;border-right:1px solid var(--c-border);"><div style="font-size:0.72rem;font-weight:800;color:var(--c-muted);text-transform:uppercase;">${l}</div><div style="font-size:1rem;font-weight:900;">${v}</div></div>`).join('');
    }

    if (!data.length) {
        monitAndChart = null;
        _setSvgEmptyState(host, 'Nessun voto registrato nel periodo selezionato');
        return;
    }

    const accent = _getChartAccent();
    const points = vs.map((v, idx) => {
        const num = data[idx];
        const tipoLine = v.tipo ? `<div class="svg-tt-lines"><div>Tipo: ${_escChartHtml(v.tipo)}</div></div>` : '';
        return {
            label: formatDate(v.data),
            value: num,
            pointColor: num < 6 ? '#ef4444' : accent,
            tooltipHtml: `
                <div class="svg-tt-title">${_escChartHtml(formatDate(v.data))} — ${_escChartHtml(materia || '')}</div>
                <div class="svg-tt-main">Voto: ${_escChartHtml(v.voto)}</div>
                ${tipoLine}
                <div class="svg-tt-foot">Media materia: ${avg.toFixed(2)}</div>`
        };
    });

    _renderSvgLineChart(host, {
        points,
        yMin: 2,
        yMax: 10,
        yStep: 2,
        accent,
        thresholdY: Number(avg.toFixed(2)),
        thresholdLabel: `Media ${avg.toFixed(2)}`,
        defaultH: 205,
        pxPerPoint: 56,
        ariaLabel: `Grafico andamento voti ${materia || ''}`,
        yFormat: v => String(v)
    });
    monitAndChart = true;
}

function _monitDist() {
    const host = $('monitDistChart');
    if (!host) return;

    const sel = $('monit-dist-materia')?.value || 'all';
    const vs = sel === 'all' ? monitVotiData : monitVotiData.filter(v => v.materia === sel);
    const buckets = { '2-3': 0, '4-5': 0, '6-7': 0, '8-9': 0, '10': 0 };
    vs.forEach(v => {
        const n = parseVoto(v.voto);
        if (n <= 3) buckets['2-3']++;
        else if (n <= 5) buckets['4-5']++;
        else if (n <= 7) buckets['6-7']++;
        else if (n <= 9) buckets['8-9']++;
        else buckets['10']++;
    });
    const labels = Object.keys(buckets);
    const data = Object.values(buckets);
    const colors = ['#ef4444', '#f97316', '#2563eb', '#10b981', '#8b5cf6'];

    const stats = $('monit-dist-stats');
    if (stats) {
        const pos = vs.filter(v => parseVoto(v.voto) >= 6).length;
        const neg = vs.length - pos;
        stats.innerHTML = [['Sufficienti', pos, 'var(--c-ok)'], ['Insufficienti', neg, 'var(--c-danger)'], ['Totale', vs.length, 'var(--c-primary)']].map(([l, v, c]) =>
            `<div style="flex:1;padding:10px;text-align:center;border-right:1px solid var(--c-border);"><div style="font-size:0.72rem;font-weight:800;color:${c};text-transform:uppercase;">${l}</div><div style="font-size:1rem;font-weight:900;">${v}</div></div>`).join('');
    }

    if (!vs.length) {
        monitDistChart = null;
        _setSvgEmptyState(host, 'Nessun voto registrato nel periodo selezionato', 'fa-solid fa-chart-bar');
        return;
    }

    const maxCount = Math.max(4, ...data);
    const yStep = maxCount <= 6 ? 1 : Math.ceil(maxCount / 4);
    const yMax = Math.ceil(maxCount / yStep) * yStep;

    const bars = labels.map((lbl, i) => {
        const cnt = data[i];
        const pct = vs.length ? Math.round((cnt / vs.length) * 100) : 0;
        return {
            label: lbl,
            value: cnt,
            displayValue: String(cnt),
            color: colors[i],
            tooltipHtml: `
                <div class="svg-tt-title">Fascia ${_escChartHtml(lbl)}</div>
                <div class="svg-tt-main">${cnt} vot${cnt === 1 ? 'o' : 'i'} (${pct}%)</div>
                <div class="svg-tt-foot">${sel === 'all' ? 'Tutte le materie' : _escChartHtml(sel)}</div>`
        };
    });

    _renderSvgBarChart(host, {
        bars,
        yMax,
        yStep,
        thresholdY: null,
        defaultH: 168,
        pxPerBar: 54,
        showTopValues: true,
        ariaLabel: 'Grafico distribuzione voti',
        yFormat: v => String(Math.round(v))
    });
    monitDistChart = true;
}

function _monitStorico() {
    const mat = $('monit-storico-materia')?.value; if (!mat) return;
    const vs = monitVotiData.filter(v=>v.materia===mat).sort((a,b)=>parseDateIT(b.data)-parseDateIT(a.data));
    const tbody = $('monit-storico-body'); if (!tbody) return;
    if (!vs.length) { tbody.innerHTML=`<tr><td colspan="4" style="text-align:center;color:var(--c-muted);padding:20px;">Nessun voto</td></tr>`; return; }
    tbody.innerHTML = vs.map(v=>{
        const n=parseVoto(v.voto);
        const col=n>=6?'var(--c-ok)':'var(--c-danger)';
        return `<tr>
            <td style="font-weight:700;">${v.data||'--'}</td>
            <td><span style="font-weight:900;color:${col};font-size:1.05rem;">${v.voto}</span></td>
            <td style="font-size:.82rem;color:var(--c-muted);">${v.tipo||'--'}</td>
            <td style="font-size:.82rem;">${v.peso!=null?(v.peso===0?'<span style="color:var(--c-muted)">×0</span>':v.peso):'1'}</td>
        </tr>`;
    }).join('');
    const avg=calculateAverage(vs);
    const summ=$('monit-storico-summary');
    if (summ) summ.innerHTML=[['Media',avg.toFixed(2),'var(--c-primary)'],['Migliore',Math.max(...vs.map(v=>parseVoto(v.voto))).toFixed(2),'var(--c-ok)'],['Peggiore',Math.min(...vs.map(v=>parseVoto(v.voto))).toFixed(2),'var(--c-danger)']].map(([l,v,c])=>`<div><div style="font-size:.72rem;font-weight:800;color:var(--c-muted);text-transform:uppercase;">${l}</div><div style="font-size:1.1rem;font-weight:900;color:${c};">${v}</div></div>`).join('');
}

function monitAddVoto() {
    monitSimVoti.push({ id: Date.now(), val: 6 });
    _renderSimVoti();
    updateMonitoraggioCalcs();
}
function monitRemoveVoto(id) {
    monitSimVoti = monitSimVoti.filter(v=>v.id!=id);
    _renderSimVoti();
    updateMonitoraggioCalcs();
}
function _renderSimVoti() {
    const cont = $('monit-sim-voti-list'); if (!cont) return;
    if (!monitSimVoti.length) {
        cont.innerHTML = `<div style="text-align:center; padding:20px; color:var(--c-muted); font-size:0.85rem;"><i class="fa-solid fa-plus-circle" style="font-size:1.4rem; opacity:0.3; display:block; margin-bottom:6px;"></i>Nessun voto da simulare</div>`;
        return;
    }
    cont.innerHTML = monitSimVoti.map(sv => {
        const n = parseFloat(sv.val);
        const col = n >= 6 ? 'var(--c-ok)' : 'var(--c-danger)';
        return `
        <div style="display:flex;align-items:center;gap:10px;background:var(--c-surface-2);border-radius:10px;padding:10px 14px;border:1px solid var(--c-border);">
            <input type="range" min="2" max="10" step="0.25" value="${sv.val}" style="flex:1;accent-color:var(--c-primary);cursor:pointer;"
                oninput="monitSimVoti.find(v=>v.id==${sv.id}).val=+this.value;this.nextElementSibling.textContent=parseFloat(this.value).toFixed(2);updateMonitoraggioCalcs();">
            <strong style="width:40px;text-align:right;font-size:1.05rem;font-weight:900;color:${col};">${parseFloat(sv.val).toFixed(2)}</strong>
            <button onclick="monitRemoveVoto(${sv.id})" style="background:none;border:none;color:var(--c-muted);cursor:pointer;font-size:1rem;padding:2px 6px;border-radius:6px;" title="Rimuovi">✕</button>
        </div>`;
    }).join('');
}

function _renderMonitEditList(materia) {
    const cont = $('monit-edit-voti-list');
    if (!cont) return;

    const votiMateria = monitVotiData
        .map((v, i) => ({ ...v, _gIdx: i }))
        .filter(v => v.materia === materia);

    if (!votiMateria.length) {
        cont.innerHTML = `<div style="text-align:center; padding:20px; color:var(--c-muted); font-size:0.85rem;"><i class="fa-solid fa-inbox" style="font-size:1.4rem; opacity:0.3; display:block; margin-bottom:6px;"></i>Nessun voto</div>`;
        return;
    }

    cont.innerHTML = '';
    votiMateria.forEach(v => {
        const idx       = v._gIdx;
        const origVal   = parseVoto(v.voto);
        const curVal    = monitVotiOverrides[idx] !== undefined ? monitVotiOverrides[idx] : origVal;
        const isChanged = monitVotiOverrides[idx] !== undefined;
        const cls       = votoClass(curVal);

        const row = document.createElement('div');
        row.style.cssText = `display:flex;align-items:center;gap:8px;background:var(--c-surface-2);border-radius:10px;padding:8px 10px;border:1.5px solid ${isChanged ? 'var(--c-primary)' : 'var(--c-border)'};transition:border-color 0.2s;`;

        row.innerHTML = `
            <div class="voto-chip ${cls}" style="width:36px;height:36px;font-size:0.85rem;flex-shrink:0;">${isChanged ? curVal.toFixed(2) : v.voto}</div>
            <div style="flex:1;min-width:0;">
                <div style="font-size:0.78rem;font-weight:700;color:var(--c-text);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">${v.data || ''}</div>
                <div style="font-size:0.72rem;color:var(--c-muted);font-weight:600;">${v.tipo || '—'}${isChanged ? ' <span style="color:var(--c-primary);font-weight:800;">(mod.)</span>' : ''}</div>
            </div>
            <input
                type="number" min="2" max="10" step="0.25"
                value="${curVal !== null ? curVal.toFixed(2) : ''}"
                data-gidx="${idx}" data-orig="${origVal}"
                style="width:64px;padding:5px 6px;border-radius:8px;border:1.5px solid ${isChanged ? 'var(--c-primary)' : 'var(--c-border)'};background:var(--c-surface-3);color:var(--c-text);font-weight:800;font-size:0.9rem;text-align:center;"
                class="monit-edit-input"
            >
        `;
        cont.appendChild(row);
    });

    cont.querySelectorAll('.monit-edit-input').forEach(inp => {
        inp.addEventListener('input', () => {
            const idx  = parseInt(inp.dataset.gidx, 10);
            const orig = parseFloat(inp.dataset.orig);
            const val  = parseFloat(inp.value);
            if (!isNaN(val) && val >= 2 && val <= 10) {
                Math.abs(val - orig) < 0.001 ? delete monitVotiOverrides[idx] : (monitVotiOverrides[idx] = val);
            } else {
                delete monitVotiOverrides[idx];
            }
            updateMonitoraggioCalcs();
            
            const row = inp.closest('div[style]');
            const chip = row?.querySelector('.voto-chip');
            const curV = monitVotiOverrides[idx] !== undefined ? monitVotiOverrides[idx] : orig;
            const isChanged = monitVotiOverrides[idx] !== undefined;
            if (chip) { chip.textContent = isChanged ? curV.toFixed(2) : inp.dataset.origStr || orig.toString(); chip.className = 'voto-chip ' + votoClass(curV); }
            if (row) row.style.borderColor = isChanged ? 'var(--c-primary)' : 'var(--c-border)';
            inp.style.borderColor = isChanged ? 'var(--c-primary)' : 'var(--c-border)';
            
            const lbl = row?.querySelector('div > div:last-child');
            if (lbl) lbl.innerHTML = `${inp.dataset.tipo || '—'}${isChanged ? ' <span style="color:var(--c-primary);font-weight:800;">(mod.)</span>' : ''}`;
        });
    });
}

function updateMonitoraggioCalcs() {
    const mat = $('monit-materia')?.value; if (!mat) return;
    const target = parseFloat($('monit-target')?.value||'6');

    
    const votiMateriaRaw = monitVotiData.map((v, i) => ({ v, i })).filter(({ v }) => v.materia === mat);
    const vsEffettivi = votiMateriaRaw.map(({ v, i }) =>
        monitVotiOverrides[i] !== undefined ? monitVotiOverrides[i] : parseVoto(v.voto)
    ).filter(x => x !== null);

    const count = vsEffettivi.length;
    const sum   = vsEffettivi.reduce((a, b) => a + b, 0);
    const cur   = count ? sum / count : 0;

    
    const hasOverrides = Object.keys(monitVotiOverrides).length > 0;
    const mn = $('monit-media-now');
    if (mn) {
        mn.textContent = count ? cur.toFixed(2) : '--';
        mn.style.color = hasOverrides && count ? 'var(--c-primary)' : '';
        mn.title = hasOverrides ? 'Calcolata con voti modificati' : '';
    }

    
    const simGrades = monitSimVoti.map(sv => sv.val);
    const newSum   = sum + simGrades.reduce((a, b) => a + b, 0);
    const newCount = count + simGrades.length;
    const next     = newSum / newCount;

    const mn2 = $('monit-media-next'), md = $('monit-diff');
    if (mn2) { mn2.textContent = next.toFixed(2); mn2.style.color = next >= 6 ? 'var(--c-ok)' : 'var(--c-danger)'; }
    if (md) {
        const delta = count ? next - cur : 0;
        md.textContent = count ? (delta > 0 ? '+' : '') + delta.toFixed(2) : '--';
        md.style.color = delta >= 0 ? 'var(--c-ok)' : 'var(--c-danger)';
    }
    const fb = $('monit-target-feedback');
    if (fb) {
        if (next >= target) { fb.style.display='block'; fb.style.background='rgba(16,185,129,.15)'; fb.style.color='var(--c-ok)'; fb.innerHTML=`<i class="fa-solid fa-check"></i> Obiettivo ${target.toFixed(1)} raggiunto con ${next.toFixed(2)}!`; }
        else { fb.style.display='block'; fb.style.background='rgba(239,68,68,.1)'; fb.style.color='var(--c-danger)'; fb.innerHTML=`Ancora <b>${(target-next).toFixed(2)}</b> punti all'obiettivo ${target.toFixed(1)}`; }
    }
    
    const sl = $('monit-voto'); if (sl && monitSimVoti.length) sl.value = monitSimVoti[0].val;
    const sv = $('monit-voto-val'); if (sv && monitSimVoti.length) sv.textContent = monitSimVoti[0].val.toFixed(2);
}

function _monitCalcObiettivo() {
    const mat=$('monit-calc-materia')?.value;
    const target=parseFloat($('monit-calc-target')?.value||'6');
    const okEl=$('monit-calc-ok'), emEl=$('monit-calc-empty'), rcEl=$('monit-recupero-card');
    const scEl=$('monit-scenari'), okMed=$('monit-calc-ok-media');
    if (!mat){[okEl,rcEl].forEach(e=>{if(e)e.style.display='none';}); if(emEl)emEl.style.display='block'; return;}
    const vs=monitVotiData.filter(v=>v.materia===mat);
    if(!vs.length){if(emEl)emEl.style.display='block';[okEl,rcEl].forEach(e=>{if(e)e.style.display='none';});return;}
    if(emEl)emEl.style.display='none';
    const sw=vs.reduce((a,v)=>a+(parseVoto(v.voto)*(v.peso||1)),0);
    const wt=vs.reduce((a,v)=>a+(v.peso||1),0);
    const cur=sw/wt;
    if(cur>=target){if(okEl){okEl.style.display='block';} if(okMed)okMed.textContent=`Media attuale: ${cur.toFixed(2)} — già sopra ${target}`;if(rcEl)rcEl.style.display='none';return;}
    if(okEl)okEl.style.display='none';
    if(rcEl)rcEl.style.display='block';
    
    if(scEl){
        scEl.innerHTML='';
        [1,2,3,4,5].forEach(n=>{
            let need=(target*(wt+n))-sw;
            const perVoto=need/n;
            if(perVoto>10){scEl.innerHTML+=`<div style="padding:10px 14px;border-radius:10px;background:var(--c-surface-2);border:1px solid var(--c-border);color:var(--c-muted);font-size:.85rem;"><b>${n} voto${n>1?'i':''}</b>: impossibile (servirebbe ${perVoto.toFixed(2)}>10)</div>`;return;}
            const col=perVoto>=6?'var(--c-ok)':'var(--c-danger)';
            scEl.innerHTML+=`<div style="padding:12px 14px;border-radius:10px;background:var(--c-surface-2);border:1px solid var(--c-border);display:flex;justify-content:space-between;align-items:center;">
                <span style="font-size:.88rem;font-weight:700;">${n} voto${n>1?'i':''} aggiuntiv${n>1?'i':'o'}</span>
                <span style="font-weight:900;color:${col};font-size:1rem;">${perVoto.toFixed(2)} ognuno</span>
            </div>`;
        });
    }
}

function gotoMonitoraggioMateria(m) {
    ['monit-materia','monit-chart-materia','monit-storico-materia','monit-calc-materia'].forEach(id=>{
        const el=$(id); if(el&&[...el.options].some(o=>o.value===m))el.value=m;
    });
    monitVotiOverrides = {};
    updateMonitoraggioCalcs(); _monitAndamento(); _monitStorico(); _monitCalcObiettivo();
    _renderMonitEditList(m);
    $('monit-materia')?.scrollIntoView({behavior:'smooth',block:'center'});
    const sel=$('monit-materia'); if(sel){sel.style.boxShadow='0 0 0 4px rgba(37,99,235,.4)';setTimeout(()=>sel.style.boxShadow='',1000);}
}

if ($('monit-periodo-filter')) $('monit-periodo-filter').addEventListener('change', () => populateMonitoraggio());
if ($('monit-materia')) $('monit-materia').addEventListener('change', () => {
    monitVotiOverrides = {};
    updateMonitoraggioCalcs();
    _renderMonitEditList($('monit-materia').value);
});
if ($('monit-target')) $('monit-target').addEventListener('input', updateMonitoraggioCalcs);
if ($('monit-reset-btn')) {
    $('monit-reset-btn').addEventListener('click', () => {
        monitVotiOverrides = {};
        const mat = $('monit-materia')?.value;
        if (mat) { _renderMonitEditList(mat); updateMonitoraggioCalcs(); }
        const btn = $('monit-reset-btn');
        if (btn) { btn.style.color = 'var(--c-ok)'; setTimeout(() => { if(btn) btn.style.color=''; }, 800); }
    });
}

_renderSimVoti();

// ═════════════════════════════════════════════════════════════════════════════
// ── CONFRONTA VOTI: GAMIFIED HEAD-TO-HEAD VS BATTLE ─────────────────────────
// ═════════════════════════════════════════════════════════════════════════════

let vsRadarChartInstance = null;
let currentVsBattleData = null;
let currentVsCode = '';
let currentVsPeriod = 'all';
let currentVsSubjFilter = 'all';
let _vsCopyTimer = null;
let _vsLastCopyMsg = '';

function animateCounterValue(element, start, end, duration, decimals = 0) {
    if (!element) return;
    const startTime = performance.now();
    const isFloat = decimals > 0;

    function update(currentTime) {
        const elapsed = currentTime - startTime;
        const progress = Math.min(elapsed / duration, 1);
        const ease = 1 - Math.pow(1 - progress, 3);
        const currentVal = start + (end - start) * ease;
        element.textContent = isFloat ? currentVal.toFixed(decimals) : Math.round(currentVal);

        if (progress < 1) {
            requestAnimationFrame(update);
        } else {
            element.textContent = isFloat ? end.toFixed(decimals) : end;
        }
    }
    requestAnimationFrame(update);
}

function _renderVsQrCode(code) {
    const qrcodeBox = $('qrcode-box');
    const qrWrapper = $('vs-qr-wrapper');
    if (!qrcodeBox || !qrWrapper) return;
    if (!code) {
        qrcodeBox.innerHTML = '';
        qrWrapper.style.display = 'none';
        return;
    }
    const shareUrl = `${window.location.origin}/?compare=${encodeURIComponent(code)}`;
    try {
        qrcodeBox.innerHTML = '';
        if (typeof QRCode !== 'undefined') {
            new QRCode(qrcodeBox, {
                text: shareUrl,
                width: 140,
                height: 140,
                colorDark: '#0f172a',
                colorLight: '#ffffff',
                correctLevel: (typeof QRCode.CorrectLevel !== 'undefined') ? QRCode.CorrectLevel.M : 0
            });
        }
        qrWrapper.style.display = qrcodeBox.children.length ? 'block' : 'none';
    } catch (qrErr) {
        console.warn('QR Code render error', qrErr);
        qrWrapper.style.display = 'none';
    }
}

function _applyActiveShareCodeUI(code, expiresAt, hideAssenze) {
    const codeBox = $('my-share-code');
    const statusEl = $('vs-code-status');
    const btnGen = $('btn-generate-code');
    const btnCopy = $('btn-copy-code');
    const btnShare = $('btn-share-link');
    const btnRevoke = $('btn-revoke-code');
    const hideChk = $('vs-hide-assenze');

    if (hideChk && typeof hideAssenze === 'boolean') {
        hideChk.checked = hideAssenze;
    }

    if (code) {
        if (codeBox) codeBox.textContent = code;
        if (btnCopy) btnCopy.style.display = 'inline-flex';
        if (btnShare) btnShare.style.display = 'inline-flex';
        if (btnRevoke) btnRevoke.style.display = 'inline-flex';
        if (btnGen) btnGen.innerHTML = '<i class="fa-solid fa-rotate" aria-hidden="true"></i> <span>Rigenera</span>';
        if (statusEl) {
            statusEl.classList.add('is-active');
            if (expiresAt) {
                const expDate = new Date(expiresAt * 1000).toLocaleDateString('it-IT', { day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit' });
                statusEl.textContent = `✓ Codice attivo nel cloud • Scade: ${expDate}`;
            } else {
                statusEl.textContent = '✓ Codice attivo nel cloud • Senza scadenza';
            }
        }
        _renderVsQrCode(code);
    } else {
        if (codeBox) codeBox.textContent = '------';
        if (btnCopy) btnCopy.style.display = 'none';
        if (btnShare) btnShare.style.display = 'none';
        if (btnRevoke) btnRevoke.style.display = 'none';
        if (btnGen) btnGen.innerHTML = '<i class="fa-solid fa-wand-magic-sparkles" aria-hidden="true"></i> <span>Genera Codice</span>';
        if (statusEl) {
            statusEl.classList.remove('is-active');
            statusEl.textContent = 'Nessun codice sfida attivo';
        }
        _renderVsQrCode(null);
    }
}

function renderVsHistory(historyList) {
    const sec = $('vs-history-section');
    const list = $('vs-history-list');
    if (!sec || !list) return;

    const items = Array.isArray(historyList) ? historyList : [];
    if (!items.length) {
        sec.style.display = 'none';
        list.innerHTML = '';
        return;
    }

    sec.style.display = 'block';
    list.innerHTML = items.map(it => {
        const esitoCls = it.esito === 'vantaggio' ? 'win' : (it.esito === 'svantaggio' ? 'lose' : 'tie');
        const deltaNum = Number(it.delta || 0);
        const deltaStr = deltaNum > 0 ? `+${deltaNum.toFixed(2)}` : deltaNum.toFixed(2);
        const myM = Number(it.my_media || 0).toFixed(2);
        const frM = Number(it.friend_media || 0).toFixed(2);
        const whenStr = it.ts ? new Date(it.ts * 1000).toLocaleDateString('it-IT', { day: '2-digit', month: 'short' }) : '';
        return `
            <div class="vs-hist-item">
                <div class="vs-hist-info">
                    <div class="vs-hist-name">${_escChartHtml(it.friend_name || 'Avversario')} <span class="vs-delta-pill ${esitoCls}" style="margin-left:6px;">${deltaStr}</span></div>
                    <div class="vs-hist-sub">Tu ${myM} vs ${frM}${whenStr ? ' • ' + _escChartHtml(whenStr) : ''}</div>
                </div>
                <button type="button" class="vs-hist-rematch" data-rematch-code="${_escChartHtml(it.code || '')}">
                    <i class="fa-solid fa-bolt" aria-hidden="true"></i> Rivincita
                </button>
            </div>`;
    }).join('');

    list.querySelectorAll('[data-rematch-code]').forEach(btn => {
        btn.addEventListener('click', () => {
            const c = btn.getAttribute('data-rematch-code');
            if (c) {
                const inp = $('friend-code-input');
                if (inp) inp.value = c;
                launchComparison(c, 'all');
            }
        });
    });
}

async function syncMyShareStatus() {
    try {
        const res = await fetch('/api/share/me');
        if (!res.ok) return;
        const data = await res.json();
        if (data.success) {
            _applyActiveShareCodeUI(data.active_code || null, data.expires_at || null, data.hide_assenze);
            renderVsHistory(data.battle_history || []);
        }
    } catch (e) {
        console.warn('Impossibile sincronizzare stato Confronta Voti', e);
    }
}

function _reportVsCopyFeedback(ok) {
    const live = $('vs-copy-live');
    const ico = $('copy-code-ico');
    const txt = $('copy-code-text');
    clearTimeout(_vsCopyTimer);

    let msg = ok ? 'Copiato!' : 'Copia fallita';
    if (msg === _vsLastCopyMsg) msg += '\u00A0';
    _vsLastCopyMsg = msg;

    if (ico) ico.className = ok ? 'fa-solid fa-check' : 'fa-solid fa-triangle-exclamation';
    if (txt) txt.textContent = ok ? 'Copiato' : 'Errore';
    if (live) {
        live.textContent = '';
        requestAnimationFrame(() => {
            live.textContent = msg;
            live.classList.add('is-shown');
        });
    }

    _vsCopyTimer = setTimeout(() => {
        if (ico) ico.className = 'fa-solid fa-copy';
        if (txt) txt.textContent = 'Copia';
        if (live) {
            live.classList.remove('is-shown');
            live.textContent = '';
        }
    }, 2000);
}

function initConfrontaModule() {
    const btnGen = $('btn-generate-code');
    const btnCopy = $('btn-copy-code');
    const btnShare = $('btn-share-link');
    const btnRevoke = $('btn-revoke-code');
    const btnCompare = $('btn-compare-code');
    const friendInput = $('friend-code-input');
    const errEl = $('compare-error');
    const hideChk = $('vs-hide-assenze');
    const ttlSelect = $('vs-ttl-select');
    const btnClearHist = $('btn-clear-vs-history');
    const btnRefreshBattle = $('btn-refresh-battle');

    if (btnGen) {
        btnGen.addEventListener('click', async () => {
            btnGen.disabled = true;
            btnGen.innerHTML = '<i class="fa-solid fa-spinner fa-spin" aria-hidden="true"></i> <span>Generazione...</span>';
            try {
                const ttlHours = ttlSelect ? parseInt(ttlSelect.value, 10) : 168;
                const hideAss = hideChk ? Boolean(hideChk.checked) : false;
                const res = await fetch('/api/share/generate', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ ttl_hours: ttlHours, hide_assenze: hideAss })
                });
                const data = await res.json();
                if (data.success && data.code) {
                    _applyActiveShareCodeUI(data.code, data.expires_at, data.hide_assenze);
                    showToast('Codice sfida salvato nel cloud!', 'success');
                } else {
                    showToast(data.error || 'Errore durante la generazione del codice', 'error');
                    _applyActiveShareCodeUI($('my-share-code')?.textContent !== '------' ? $('my-share-code')?.textContent : null);
                }
            } catch (err) {
                console.error(err);
                showToast('Errore di connessione al server', 'error');
            } finally {
                btnGen.disabled = false;
            }
        });
    }

    if (hideChk) {
        hideChk.addEventListener('change', async () => {
            const curCode = $('my-share-code')?.textContent.trim();
            if (!curCode || curCode === '------') return;
            try {
                const res = await fetch('/api/share/settings', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ hide_assenze: Boolean(hideChk.checked) })
                });
                if (res.ok) {
                    showToast(hideChk.checked ? 'Assenze nascoste nelle tue sfide.' : 'Assenze visibili nelle tue sfide.', 'info');
                }
            } catch (e) {}
        });
    }

    if (btnRevoke) {
        btnRevoke.addEventListener('click', async () => {
            btnRevoke.disabled = true;
            try {
                const res = await fetch('/api/share/revoke', { method: 'POST' });
                const data = await res.json();
                if (data.success) {
                    _applyActiveShareCodeUI(null, null, hideChk?.checked);
                    showToast('Codice sfida disattivato e rimosso dal database.', 'info');
                }
            } catch (e) {
                showToast('Impossibile disattivare il codice al momento.', 'error');
            } finally {
                btnRevoke.disabled = false;
            }
        });
    }

    if (btnCopy) {
        btnCopy.addEventListener('click', async () => {
            const code = $('my-share-code')?.textContent.trim();
            if (!code || code === '------') return;
            try {
                await navigator.clipboard.writeText(code);
                _reportVsCopyFeedback(true);
            } catch {
                _reportVsCopyFeedback(false);
            }
        });
    }

    if (btnShare) {
        btnShare.addEventListener('click', async () => {
            const code = $('my-share-code')?.textContent.trim();
            if (!code || code === '------') return;
            const shareUrl = `${window.location.origin}/?compare=${encodeURIComponent(code)}`;
            if (navigator.share) {
                try {
                    await navigator.share({
                        title: 'EduTrack — Sfida Voti 1 vs 1',
                        text: `Sfida i miei voti su EduTrack! Codice: ${code}`,
                        url: shareUrl
                    });
                } catch (e) {}
            } else {
                try {
                    await navigator.clipboard.writeText(shareUrl);
                    showToast('Link di condivisione copiato negli appunti!', 'info');
                } catch {}
            }
        });
    }

    if (btnClearHist) {
        btnClearHist.addEventListener('click', async () => {
            try {
                const res = await fetch('/api/share/history', { method: 'DELETE' });
                if (res.ok) renderVsHistory([]);
            } catch (e) {}
        });
    }

    if (btnCompare) {
        btnCompare.addEventListener('click', () => {
            const code = friendInput?.value.trim().toUpperCase();
            if (!code) {
                if (errEl) {
                    errEl.textContent = 'Inserisci il codice di 6 caratteri del tuo compagno.';
                    errEl.style.display = 'block';
                }
                return;
            }
            launchComparison(code, 'all');
        });
    }

    if (friendInput) {
        friendInput.addEventListener('keypress', (e) => {
            if (e.key === 'Enter') {
                e.preventDefault();
                btnCompare?.click();
            }
        });
        friendInput.addEventListener('input', () => {
            if (errEl) errEl.style.display = 'none';
        });
    }

    // Period chips inside Battle Arena
    $$('[data-vs-period]').forEach(chip => {
        chip.addEventListener('click', () => {
            const p = chip.getAttribute('data-vs-period') || 'all';
            if (!currentVsCode) return;
            $$('[data-vs-period]').forEach(c => c.classList.toggle('active', c === chip));
            launchComparison(currentVsCode, p, false);
        });
    });

    if (btnRefreshBattle) {
        btnRefreshBattle.addEventListener('click', () => {
            if (currentVsCode) launchComparison(currentVsCode, currentVsPeriod, false);
        });
    }

    // Subject filter chips inside Battle Arena
    $$('[data-vs-filter]').forEach(chip => {
        chip.addEventListener('click', () => {
            currentVsSubjFilter = chip.getAttribute('data-vs-filter') || 'all';
            $$('[data-vs-filter]').forEach(c => c.classList.toggle('active', c === chip));
            if (currentVsBattleData) renderVsSubjectRows(currentVsBattleData);
        });
    });
}

async function launchComparison(code, period = 'all', shouldRecordHistory = true) {
    const errEl = $('compare-error');
    const btnCompare = $('btn-compare-code');
    const btnRefresh = $('btn-refresh-battle');
    if (errEl) errEl.style.display = 'none';

    if (btnCompare) {
        btnCompare.disabled = true;
        btnCompare.innerHTML = '<i class="fa-solid fa-spinner fa-spin" aria-hidden="true"></i> <span>Verifica sul database...</span>';
    }
    if (btnRefresh) btnRefresh.disabled = true;

    try {
        const res = await fetch(`/api/share/compare/${encodeURIComponent(code)}`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ period, record_history: shouldRecordHistory })
        });
        const data = await res.json();
        if (data.success) {
            currentVsCode = data.code || code;
            currentVsPeriod = data.period || period;
            $$('[data-vs-period]').forEach(c => c.classList.toggle('active', c.getAttribute('data-vs-period') === currentVsPeriod));
            if (Array.isArray(data.battle_history)) {
                renderVsHistory(data.battle_history);
            }
            renderVsBattle(data);
        } else {
            if (errEl) {
                errEl.textContent = data.error || 'Codice non trovato o scaduto.';
                errEl.style.display = 'block';
            } else {
                showToast(data.error || 'Codice non trovato o scaduto.', 'error');
            }
        }
    } catch (err) {
        console.error(err);
        if (errEl) {
            errEl.textContent = 'Errore di connessione. Riprova tra poco.';
            errEl.style.display = 'block';
        }
    } finally {
        if (btnCompare) {
            btnCompare.disabled = false;
            btnCompare.innerHTML = '<i class="fa-solid fa-play" aria-hidden="true"></i> <span>Avvia Sfida VS</span>';
        }
        if (btnRefresh) btnRefresh.disabled = false;
    }
}

function renderVsBattle(data) {
    currentVsBattleData = data;
    const setupInputs = $('confronta-inputs');
    const battleArena = $('battle-arena');

    if (setupInputs) setupInputs.style.display = 'none';
    if (battleArena) battleArena.style.display = 'flex';

    // 1. Header Fighters: Me vs Friend
    const myName = data.me.name || 'Tu';
    const frName = data.friend.name || 'Amico';
    $('vs-my-name').textContent = myName;
    $('vs-fr-name').textContent = frName;

    renderAvatarEl($('vs-my-av'), data.me.foto, myName.charAt(0).toUpperCase() || 'T', false);
    renderAvatarEl($('vs-fr-av'), data.friend.foto, frName.charAt(0).toUpperCase() || 'A', false);

    animateCounterValue($('vs-my-media'), 0, data.me.media_globale, 900, 2);
    animateCounterValue($('vs-fr-media'), 0, data.friend.media_globale, 900, 2);

    // 2. Verdetto Banner + Sorpasso Calculator
    const verdictBox = $('vs-verdict-box');
    const verdictBadge = $('vs-verdict-badge');
    const verdictDesc = $('vs-verdict-desc');
    const sorpassoBox = $('vs-sorpasso-box');
    if (verdictBox && data.verdetto) {
        verdictBox.className = `vs-verdict-card ${data.verdetto.tipo}`;
        if (verdictBadge) verdictBadge.textContent = data.verdetto.testo;
        if (verdictDesc) verdictDesc.textContent = data.verdetto.descrizione;

        if (sorpassoBox) {
            if (data.sorpasso && data.sorpasso.messaggio && !data.is_self) {
                const sIco = data.verdetto.tipo === 'svantaggio' ? 'fa-rocket' : (data.verdetto.tipo === 'vantaggio' ? 'fa-shield-halved' : 'fa-scale-balanced');
                sorpassoBox.style.display = 'block';
                sorpassoBox.innerHTML = `<i class="fa-solid ${sIco}" style="color:var(--c-primary);margin-right:6px;" aria-hidden="true"></i>${_escChartHtml(data.sorpasso.messaggio)}`;
            } else {
                sorpassoBox.style.display = 'none';
            }
        }

        if (data.verdetto.tipo === 'vantaggio' && data.period === 'all' && typeof confetti === 'function') {
            try {
                confetti({
                    particleCount: 65,
                    spread: 65,
                    origin: { y: 0.6 },
                    colors: ['#2563eb', '#10b981', '#a855f7', '#fbbf24']
                });
            } catch (e) {}
        }
    }

    // 2b. Tug-of-war Tabellino Materie
    const tab = data.tabellino || { vinte: 0, pareggiate: 0, perse: 0, totale_comuni: 0 };
    if ($('vs-tug-wins')) $('vs-tug-wins').textContent = tab.vinte;
    if ($('vs-tug-ties')) $('vs-tug-ties').textContent = tab.pareggiate;
    if ($('vs-tug-losses')) $('vs-tug-losses').textContent = tab.perse;
    const totTug = Math.max(1, tab.totale_comuni);
    if ($('vs-tug-bar-me')) $('vs-tug-bar-me').style.width = `${tab.totale_comuni ? (tab.vinte / totTug) * 100 : 50}%`;
    if ($('vs-tug-bar-tie')) $('vs-tug-bar-tie').style.width = `${tab.totale_comuni ? (tab.pareggiate / totTug) * 100 : 0}%`;
    if ($('vs-tug-bar-fr')) $('vs-tug-bar-fr').style.width = `${tab.totale_comuni ? (tab.perse / totTug) * 100 : 50}%`;

    // 3. 4 Mini Stat Cards (respecting friend.assenze_hidden!)
    animateCounterValue($('vs-my-count'), 0, data.me.voti_count, 700);
    animateCounterValue($('vs-fr-count'), 0, data.friend.voti_count, 700);

    const myAssenzeStr = `${data.me.assenze_count ?? 0} ass.${data.me.ritardi_count ? ' + ' + data.me.ritardi_count + ' rit.' : ''}`;
    const frAssenzeStr = data.friend.assenze_hidden
        ? 'Privato 🔒'
        : `${data.friend.assenze_count ?? 0} ass.${data.friend.ritardi_count ? ' + ' + data.friend.ritardi_count + ' rit.' : ''}`;
    $('vs-my-assenze').textContent = myAssenzeStr;
    $('vs-fr-assenze').textContent = frAssenzeStr;

    if (data.materia_dominante) {
        $('vs-dominant-sub').textContent = data.materia_dominante.materia;
        $('vs-dominant-delta').textContent = `+${data.materia_dominante.delta.toFixed(2)}`;
        $('vs-dominant-delta').style.display = 'inline-block';
    } else {
        $('vs-dominant-sub').textContent = 'Nessuna';
        $('vs-dominant-delta').style.display = 'none';
    }

    const myOttimi = data.me.distribuzione_voti ? data.me.distribuzione_voti.ottimi : 0;
    const frOttimi = data.friend.distribuzione_voti ? data.friend.distribuzione_voti.ottimi : 0;
    animateCounterValue($('vs-my-ottimi'), 0, myOttimi, 700);
    animateCounterValue($('vs-fr-ottimi'), 0, frOttimi, 700);

    // 3b. Trofei & Match Highlights
    const hlGrid = $('vs-highlights-grid');
    if (hlGrid) {
        const hls = Array.isArray(data.highlights) ? data.highlights : [];
        const frShort = truncate(frName, 10);
        hlGrid.innerHTML = hls.map(h => {
            const cardCls = h.vincitore === 'io' ? 'win-me' : (h.vincitore === 'amico' ? 'win-fr' : '');
            const crownCls = h.vincitore === 'io' ? 'me' : (h.vincitore === 'amico' ? 'fr' : 'tie');
            const crownTxt = h.vincitore === 'io' ? '👑 Tu' : (h.vincitore === 'amico' ? `👑 ${frShort}` : 'Pari');
            return `
                <div class="vs-hl-card ${cardCls}">
                    <div class="vs-hl-head">
                        <span><i class="fa-solid ${_escChartHtml(h.icona || 'fa-medal')}" aria-hidden="true"></i> ${_escChartHtml(h.titolo)}</span>
                        <span class="vs-hl-crown ${crownCls}">${_escChartHtml(crownTxt)}</span>
                    </div>
                    <div class="vs-hl-scores">
                        <div class="vs-hl-col me">
                            <span class="vs-hl-big">${_escChartHtml(h.mio_val)}</span>
                            <span class="vs-hl-sub" title="${_escChartHtml(h.mio_sub)}">${_escChartHtml(h.mio_sub)}</span>
                        </div>
                        <div class="vs-stat-vs">vs</div>
                        <div class="vs-hl-col fr">
                            <span class="vs-hl-big">${_escChartHtml(h.amico_val)}</span>
                            <span class="vs-hl-sub" title="${_escChartHtml(h.amico_sub)}">${_escChartHtml(h.amico_sub)}</span>
                        </div>
                    </div>
                </div>`;
        }).join('');
    }

    // 4. Radar Chart
    renderVsRadarChart(data);

    // 5. Subject Breakdown Rows
    renderVsSubjectRows(data);
}

function renderVsRadarChart(data) {
    const host = $('vsRadarChart');
    if (!host || !data) return;

    const myM = data.me?.medie_materie || {};
    const frM = data.friend?.medie_materie || {};
    const allSubs = Array.from(new Set([...Object.keys(myM), ...Object.keys(frM)])).slice(0, 10);

    if (allSubs.length < 3) {
        vsRadarChartInstance = null;
        _setSvgEmptyState(
            host,
            allSubs.length === 0 ? 'Nessuna materia in comune da confrontare' : 'Servono almeno 3 materie per il radar comparativo',
            'fa-solid fa-chart-pie'
        );
        return;
    }

    const frName = data.friend?.name || 'Amico';
    const axes = allSubs.map(sub => {
        const mv = myM[sub] !== undefined ? Number(myM[sub]).toFixed(2) : '—';
        const fv = frM[sub] !== undefined ? Number(frM[sub]).toFixed(2) : '—';
        return {
            shortLabel: sub.length > 12 ? sub.substring(0, 10) + '…' : sub,
            tooltipHtml: `
                <div class="svg-tt-title">${_escChartHtml(sub)}</div>
                <div class="svg-tt-lines" style="margin-top:2px;border-top:none;padding-top:0">
                    <div><span style="color:#60a5fa">●</span> Tu: <b>${mv}</b></div>
                    <div><span style="color:#c084fc">●</span> ${_escChartHtml(frName)}: <b>${fv}</b></div>
                </div>`
        };
    });

    _renderSvgRadarChart(host, {
        axes,
        datasets: [
            {
                label: 'Tu',
                values: allSubs.map(s => myM[s] !== undefined ? Number(myM[s]) : null),
                fill: 'rgba(37, 99, 235, 0.24)',
                stroke: '#2563eb'
            },
            {
                label: frName,
                values: allSubs.map(s => frM[s] !== undefined ? Number(frM[s]) : null),
                fill: 'rgba(168, 85, 247, 0.24)',
                stroke: '#a855f7'
            }
        ],
        defaultH: 320,
        showLegend: true,
        ariaLabel: 'Radar di confronto medie 1 vs 1'
    });
    vsRadarChartInstance = true;
}

function renderVsSubjectRows(data) {
    const list = $('vs-subject-rows');
    if (!list) return;
    list.innerHTML = '';

    const rawItems = data.materie_confronto || [];
    const items = rawItems.filter(it => {
        if (currentVsSubjFilter === 'common') return it.mia_media !== null && it.mia_media !== undefined && it.amico_media !== null && it.amico_media !== undefined;
        if (currentVsSubjFilter === 'win') return it.vincitore === 'io';
        if (currentVsSubjFilter === 'lose') return it.vincitore === 'amico';
        return true;
    });

    if (items.length === 0) {
        list.innerHTML = '<p style="text-align:center; color:var(--c-muted); padding:20px;">Nessuna materia corrispondente al filtro selezionato.</p>';
        return;
    }

    items.forEach(item => {
        const row = document.createElement('div');
        row.className = 'vs-subject-row';

        const myVal = (item.mia_media !== null && item.mia_media !== undefined) ? item.mia_media : null;
        const frVal = (item.amico_media !== null && item.amico_media !== undefined) ? item.amico_media : null;

        const myPct = myVal !== null ? Math.min(100, Math.max(0, (myVal / 10) * 100)) : 0;
        const frPct = frVal !== null ? Math.min(100, Math.max(0, (frVal / 10) * 100)) : 0;

        let deltaPillHtml = '';
        if (item.delta !== null && item.delta !== undefined) {
            if (item.delta > 0) {
                deltaPillHtml = `<span class="vs-delta-pill win"><i class="fa-solid fa-caret-up" aria-hidden="true"></i> +${item.delta.toFixed(2)}</span>`;
            } else if (item.delta < 0) {
                deltaPillHtml = `<span class="vs-delta-pill lose"><i class="fa-solid fa-caret-down" aria-hidden="true"></i> ${item.delta.toFixed(2)}</span>`;
            } else {
                deltaPillHtml = `<span class="vs-delta-pill tie">= 0.00</span>`;
            }
        } else {
            deltaPillHtml = `<span class="vs-delta-pill tie">Solo 1 profilo</span>`;
        }

        const myCnt = item.mio_voti ? ` (${item.mio_voti}v)` : '';
        const frCnt = item.amico_voti ? ` (${item.amico_voti}v)` : '';

        row.innerHTML = `
            <div class="vs-subj-header">
                <h4 class="vs-subj-title">${_escChartHtml(item.materia)}</h4>
                ${deltaPillHtml}
            </div>
            <div class="vs-subj-bars">
                <div class="vs-bar-track">
                    <span class="vs-bar-label" title="Tu${myCnt}">Tu</span>
                    <div class="vs-bar-bg">
                        <div class="vs-bar-fill me" style="width: ${myPct}%;"></div>
                    </div>
                    <span class="vs-bar-score">${myVal !== null ? myVal.toFixed(2) : '-'}</span>
                </div>
                <div class="vs-bar-track">
                    <span class="vs-bar-label" title="${_escChartHtml(data.friend.name || 'Amico')}${frCnt}">${_escChartHtml(truncate(data.friend.name || 'Amico', 6))}</span>
                    <div class="vs-bar-bg">
                        <div class="vs-bar-fill fr" style="width: ${frPct}%;"></div>
                    </div>
                    <span class="vs-bar-score">${frVal !== null ? frVal.toFixed(2) : '-'}</span>
                </div>
            </div>
        `;
        list.appendChild(row);
    });
}

window.resetBattle = function() {
    const setupInputs = $('confronta-inputs');
    const battleArena = $('battle-arena');
    const friendInput = $('friend-code-input');
    const errEl = $('compare-error');

    vsRadarChartInstance = null;
    currentVsBattleData = null;
    currentVsCode = '';
    currentVsPeriod = 'all';
    currentVsSubjFilter = 'all';
    $$('[data-vs-period]').forEach(c => c.classList.toggle('active', c.getAttribute('data-vs-period') === 'all'));
    $$('[data-vs-filter]').forEach(c => c.classList.toggle('active', c.getAttribute('data-vs-filter') === 'all'));

    const vsHost = $('vsRadarChart');
    if (vsHost) vsHost.innerHTML = '';

    if (battleArena) battleArena.style.display = 'none';
    if (setupInputs) setupInputs.style.display = 'grid';
    if (friendInput) friendInput.value = '';
    if (errEl) errEl.style.display = 'none';
    syncMyShareStatus();
};

function checkCompareDeepLink() {
    const urlParams = new URLSearchParams(window.location.search);
    const hashParams = new URLSearchParams(window.location.hash.replace('#', '?'));
    const compareCode = urlParams.get('compare') || hashParams.get('compare') || sessionStorage.getItem('pending_compare_code');

    if (compareCode) {
        const cleanCode = compareCode.trim().toUpperCase();
        sessionStorage.removeItem('pending_compare_code');
        if (State.data && State.data.voti) {
            navigateTo('confronta');
            const input = $('friend-code-input');
            if (input) input.value = cleanCode;
            setTimeout(() => {
                launchComparison(cleanCode);
            }, 300);
        } else {
            sessionStorage.setItem('pending_compare_code', cleanCode);
        }
    }
}

initConfrontaModule();
setTimeout(checkCompareDeepLink, 500);

window.downloadBattleCertificate = async function() {
    if (!currentVsBattleData) {
        showToast('Nessuna sfida attiva trovata', 'error');
        return;
    }
    const data = currentVsBattleData;
    const isWin = data.verdetto && data.verdetto.tipo === 'vantaggio';
    const isLoss = data.verdetto && data.verdetto.tipo === 'svantaggio';
    const isTie = data.verdetto && data.verdetto.tipo === 'pareggio';

    const myName = (data.me && data.me.name) ? data.me.name : 'Tu';
    const frName = (data.friend && data.friend.name) ? data.friend.name : 'Amico';
    const myMedia = data.me ? data.me.media_globale.toFixed(2) : '0.00';
    const frMedia = data.friend ? data.friend.media_globale.toFixed(2) : '0.00';

    // 1. Popola elementi attestato
    if ($('cert-my-name')) $('cert-my-name').textContent = myName;
    if ($('cert-fr-name')) $('cert-fr-name').textContent = frName;
    if ($('cert-my-media')) $('cert-my-media').textContent = myMedia;
    if ($('cert-fr-media')) $('cert-fr-media').textContent = frMedia;
    if ($('cert-my-voti')) $('cert-my-voti').textContent = data.me ? data.me.voti_count : 0;
    if ($('cert-fr-voti')) $('cert-fr-voti').textContent = data.friend ? data.friend.voti_count : 0;

    const certTitleEl = $('cert-outcome-title');
    const certBadgeEl = $('cert-outcome-badge');
    const certDescEl = $('cert-outcome-desc');

    if (certTitleEl && certBadgeEl && certDescEl) {
        if (isWin) {
            certTitleEl.textContent = 'ATTESTATO DI VITTORIA';
            certTitleEl.style.color = '#10b981';
            certBadgeEl.textContent = '🏆 VINCITORE INDISCUSSO';
            certBadgeEl.style.background = 'rgba(16, 185, 129, 0.15)';
            certBadgeEl.style.borderColor = 'rgba(16, 185, 129, 0.4)';
            certBadgeEl.style.color = '#10b981';
            const deltaVal = data.verdetto && data.verdetto.delta ? Math.abs(data.verdetto.delta).toFixed(2) : '0.00';
            certDescEl.innerHTML = `Si attesta il trionfo accademico di <strong>${myName}</strong> nello scontro diretto 1 vs 1 contro <strong>${frName}</strong> con uno scarto favorevole di <strong>+${deltaVal}</strong> sulla media globale.`;
        } else if (isLoss) {
            certTitleEl.textContent = 'ATTESTATO DI SFIDA ACCADEMICA';
            certTitleEl.style.color = '#ef4444';
            certBadgeEl.textContent = '⚔️ SFIDANTE IN RECUPERO';
            certBadgeEl.style.background = 'rgba(239, 68, 68, 0.15)';
            certBadgeEl.style.borderColor = 'rgba(239, 68, 68, 0.4)';
            certBadgeEl.style.color = '#ef4444';
            certDescEl.innerHTML = `Si attesta l'ottima prestazione di <strong>${myName}</strong> nello scontro diretto contro <strong>${frName}</strong>. Sfida aperta per il prossimo periodo didattico!`;
        } else {
            certTitleEl.textContent = 'ATTESTATO DI PARI MERITO';
            certTitleEl.style.color = '#38bdf8';
            certBadgeEl.textContent = '⚖️ PAREGGIO PERFETTO';
            certBadgeEl.style.background = 'rgba(56, 189, 248, 0.15)';
            certBadgeEl.style.borderColor = 'rgba(56, 189, 248, 0.4)';
            certBadgeEl.style.color = '#38bdf8';
            certDescEl.innerHTML = `Si attesta il perfetto equilibrio accademico tra <strong>${myName}</strong> e <strong>${frName}</strong>, entrambi a quota <strong>${myMedia}</strong> di media globale.`;
        }
    }

    if ($('cert-dominant-box') && $('cert-dominant-txt')) {
        if (data.materia_dominante) {
            $('cert-dominant-box').style.display = 'block';
            $('cert-dominant-txt').innerHTML = `<i class="fa-solid fa-crown" style="color:#f59e0b;"></i> Materia di Spicco: <strong>${data.materia_dominante.materia}</strong> (+${data.materia_dominante.delta.toFixed(2)})`;
        } else {
            $('cert-dominant-box').style.display = 'none';
        }
    }

    if ($('cert-date')) {
        $('cert-date').textContent = new Date().toLocaleDateString('it-IT', { day: '2-digit', month: 'long', year: 'numeric' });
    }

    // 2. Rendering e download HD con html2canvas
    const target = $('certificate-export');
    const btns = document.querySelectorAll('.vs-cert-btn, .vs-cert-promo-btn');
    btns.forEach(b => {
        b.disabled = true;
        b.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> <span>Generazione...</span>';
    });

    try {
        if (typeof html2canvas === 'undefined') {
            throw new Error('html2canvas library non disponibile');
        }
        const canvas = await html2canvas(target, {
            backgroundColor: '#090d16',
            scale: 2,
            logging: false,
            useCORS: true
        });

        const link = document.createElement('a');
        const outcomeSlug = isWin ? 'Vittoria' : isLoss ? 'Sfida' : 'Pareggio';
        link.download = `Attestato_EduTrack_${outcomeSlug}_${myName.replace(/\s+/g, '_')}.png`;
        link.href = canvas.toDataURL('image/png');
        link.click();
        showToast('Attestato scaricato con successo!', 'success');
    } catch (e) {
        console.error('Cert export failed', e);
        showToast("Errore durante il download dell'attestato.", 'error');
    } finally {
        btns.forEach(b => {
            b.disabled = false;
            b.innerHTML = '<i class="fa-solid fa-award"></i> <span>Scarica Attestato (.png)</span>';
        });
    }
};
window.printCertificate = window.downloadBattleCertificate;

window.openFeedbackModal = function() {
    $('feedback-modal').style.display = 'flex';
    $('feedback-text').value = '';
    
    if ($('more-menu')) $('more-menu').classList.remove('is-active');
};

window.closeFeedbackModal = function() {
    $('feedback-modal').style.display = 'none';
};

window.sendFeedback = async function() {
    const text = $('feedback-text').value.trim();
    const type = $('feedback-type').value;
    
    if (!text) {
        showToast("Inserisci un messaggio prima di inviare.", "error");
        return;
    }
    
    const btn = $('btn-send-feedback');
    btn.disabled = true;
    btn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Invio...';
    
    try {
        const resp = await fetch('/api/feedback', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                tipo: type,
                studente: (State.data && State.data.utente) ? State.data.utente.name : 'Utente EduTrack',
                messaggio: text
            })
        });

        if (resp.ok) {
            
            closeFeedbackModal();
            setTimeout(() => showToast("Feedback inviato con successo! 🎉", "success"), 150);
        } else {
            let errMsg = 'Errore sconosciuto';
            try { const j = await resp.json(); errMsg = j.error || errMsg; } catch {}
            showToast("Errore nell'invio: " + errMsg, "error");
        }
    } catch(e) {
        console.error("Feedback Error:", e);
        showToast("Errore di connessione.", "error");
    } finally {
        btn.disabled = false;
        btn.innerHTML = 'Invia';
    }
};

async function exportRegistroZip() {
    if (!State.data) { showToast('Nessun dato da esportare.', 'error'); return; }

    const btn = $('btn-export-zip');
    const origLabel = btn?.querySelector('.export-btn-label');
    if (btn) {
        btn.disabled = true;
        if (origLabel) origLabel.textContent = 'Generazione…';
    }

    try {
        const zip = new JSZip();
        const nome = State.data.utente?.name || 'Studente';
        const oggi = new Date().toLocaleDateString('it-IT').replace(/\//g, '-');


        function toCSV(headers, rows) {
            const bom = '\uFEFF'; 
            const escape = v => {
                if (v == null) return '';
                const s = String(v).replace(/"/g, '""');
                return /[",\n\r;]/.test(s) ? `"${s}"` : s;
            };
            const lines = [
                headers.join(';'),
                ...rows.map(r => headers.map(h => escape(r[h])).join(';'))
            ];
            return bom + lines.join('\r\n');
        }

        
        const votiHeaders = ['Data', 'Materia', 'Voto', 'Tipo', 'Peso', 'Descrizione'];
        const votiRows = [...(State.data.voti || [])]
            .sort((a, b) => parseDateIT(a.data) - parseDateIT(b.data))
            .map(v => ({
                'Data':        v.data        || '',
                'Materia':     v.materia     || '',
                'Voto':        v.voto        || '',
                'Tipo':        v.tipo        || '',
                'Peso':        v.peso != null ? v.peso : 1,
                'Descrizione': v.descrizione || '',
            }));
        zip.file('voti.csv', toCSV(votiHeaders, votiRows));

        
        const medieMap = buildMaterieMap(State.data.voti || []);
        const medieHeaders = ['Materia', 'Media', 'N_Voti', 'Voto_Min', 'Voto_Max'];
        const medieRows = Object.entries(medieMap)
            .sort((a, b) => a[0].localeCompare(b[0]))
            .map(([mat, info]) => {
                const vals = (State.data.voti || [])
                    .filter(v => v.materia === mat && parseVoto(v.voto) !== null)
                    .map(v => parseVoto(v.voto));
                return {
                    'Materia':  mat,
                    'Media':    info.media.toFixed(2),
                    'N_Voti':   vals.length,
                    'Voto_Min': vals.length ? Math.min(...vals).toFixed(2) : '',
                    'Voto_Max': vals.length ? Math.max(...vals).toFixed(2) : '',
                };
            });
        zip.file('medie_materie.csv', toCSV(medieHeaders, medieRows));

        
        const assenzeHeaders = ['Data', 'Tipo', 'Giustificata', 'Descrizione'];
        const assenzeRows = [...(State.data.assenze || [])]
            .sort((a, b) => parseDateIT(a.data) - parseDateIT(b.data))
            .map(a => ({
                'Data':        a.data          || '',
                'Tipo':        a.tipo          || '',
                'Giustificata': a.giustificata ? 'Sì' : 'No',
                'Descrizione': a.descrizione   || '',
            }));
        zip.file('assenze.csv', toCSV(assenzeHeaders, assenzeRows));

        
        const noteHeaders = ['N', 'Contenuto'];
        const noteRows = (State.data.note || []).map((n, i) => ({
            'N':         i + 1,
            'Contenuto': n.contenuto || '',
        }));
        zip.file('note_disciplinari.csv', toCSV(noteHeaders, noteRows));

        
        const mediaGlobale = calculateAverage(State.data.voti || []);
        const nAssenze = (State.data.assenze || []).filter(a => classifyAssenza(a) === 'assenza').length;
        const readme = [
            `EduTrack — Esportazione Registro`,
            `═══════════════════════════════════`,
            `Studente : ${nome}`,
            `Data     : ${oggi}`,
            ``,
            `Contenuto dello ZIP:`,
            `  • voti.csv             — Tutti i voti con materia, tipo e peso`,
            `  • medie_materie.csv    — Media calcolata per ogni materia`,
            `  • assenze.csv          — Registro presenze e assenze`,
            `  • note_disciplinari.csv— Annotazioni del corpo docenti`,
            ``,
            `Riepilogo:`,
            `  Media globale     : ${mediaGlobale.toFixed(2)}`,
            `  Totale voti       : ${(State.data.voti || []).length}`,
            `  Assenze           : ${nAssenze}`,
            `  Note disciplinari : ${(State.data.note || []).length}`,
            ``,
            `Generato da EduTrack — Registro Elettronico Agnelli`,
        ].join('\r\n');
        zip.file('README.txt', readme);

        
        const blob = await zip.generateAsync({ type: 'blob', compression: 'DEFLATE', compressionOptions: { level: 6 } });
        const url  = URL.createObjectURL(blob);
        const a    = document.createElement('a');
        a.href     = url;
        a.download = `EduTrack_${nome.replace(/\s+/g, '_')}_${oggi}.zip`;
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        URL.revokeObjectURL(url);

        showToast('📦 Registro esportato con successo!', 'success');

    } catch (err) {
        console.error('Export ZIP error:', err);
        showToast('Errore durante l\'esportazione.', 'error');
    } finally {
        if (btn) btn.disabled = false;
        if (origLabel) origLabel.textContent = 'Esporta ZIP';
    }
}

// ── Notification Preferences Modal Controller ────────────────────────────────
const notifyKeys = ['all', 'voti', 'compiti', 'argomenti', 'agenda', 'notizie', 'assenze', 'note'];

function _getActiveNotifyUserKey() {
    const h = String(State?.data?.user_hash || '').trim();
    if (h) return 'edu-notify-prefs:' + h;
    const u = _normUsername(localStorage.getItem('edu-last-user') || '');
    return u ? 'edu-notify-prefs:u:' + u : 'edu-notify-prefs';
}

function _defaultNotifyPrefs() {
    return {
        all: true,
        voti: true,
        compiti: true,
        argomenti: true,
        agenda: true,
        notizie: true,
        assenze: true,
        note: true,
        prompt_dismissed: false,
        prompt_accepted: false,
    };
}

function getLocalNotifyPrefs() {
    const base = _defaultNotifyPrefs();
    try {
        const h = String(State?.data?.user_hash || '').trim();
        const raw = h
            ? localStorage.getItem('edu-notify-prefs:' + h)
            : (localStorage.getItem(_getActiveNotifyUserKey()) || localStorage.getItem('edu-notify-prefs'));
        const fromState = (State?.data?.notify_prefs && typeof State.data.notify_prefs === 'object')
            ? State.data.notify_prefs
            : {};
        const parsed = JSON.parse(raw || '{}');
        return Object.assign(base, fromState, parsed);
    } catch (e) {
        return base;
    }
}

function _writeLocalNotifyPrefsOnly(prefs, userHashHint) {
    const merged = Object.assign(_defaultNotifyPrefs(), prefs || {});
    try {
        const raw = JSON.stringify(merged);
        localStorage.setItem('edu-notify-prefs', raw);
        const h = String(userHashHint || State?.data?.user_hash || '').trim();
        if (h) localStorage.setItem('edu-notify-prefs:' + h, raw);
        const u = _normUsername(localStorage.getItem('edu-last-user') || '');
        if (u) localStorage.setItem('edu-notify-prefs:u:' + u, raw);
        if (State?.data && typeof State.data === 'object') {
            State.data.notify_prefs = merged;
        }
    } catch (e) {}
    return merged;
}

function syncIncomingNotifyPrefs(serverPrefs, userHashHint) {
    if (!serverPrefs || typeof serverPrefs !== 'object') return;
    const merged = _writeLocalNotifyPrefsOnly(serverPrefs, userHashHint);
    if (merged.prompt_accepted) {
        localStorage.setItem('push_notifications_accepted', 'true');
    }
    if (merged.prompt_dismissed) {
        const modal = document.getElementById('push-prompt-modal');
        if (modal && modal.style.display === 'flex') {
            modal.style.display = 'none';
        }
    }
    updateNotifyUI();
    updateSettingsPushToggleState();
}

function updateNotifyUI() {
    const prefs = getLocalNotifyPrefs();
    notifyKeys.forEach(k => {
        const el = document.getElementById('notify-pref-' + k);
        if (el) el.checked = Boolean(prefs[k]);
    });

    const catsWrap = document.getElementById('notify-categories-wrap');
    if (catsWrap) {
        catsWrap.style.opacity = prefs.all ? '1' : '0.4';
        catsWrap.style.pointerEvents = prefs.all ? 'auto' : 'none';
    }

    // Verifica se le notifiche sono autorizzate a livello di browser
    const isGranted = (typeof Notification !== 'undefined' && Notification.permission === 'granted');
    const alertBanner = document.getElementById('notify-prefs-permission-alert');
    const grantedBadge = document.getElementById('notify-prefs-granted-badge');
    if (alertBanner && grantedBadge) {
        if (isGranted) {
            alertBanner.style.display = 'none';
            grantedBadge.style.display = 'flex';
        } else {
            alertBanner.style.display = 'flex';
            grantedBadge.style.display = 'none';
        }
    }

    const openBtn = document.getElementById('open-notify-modal-btn');
    if (openBtn) {
        const hasAnyEnabled = prefs.all && (prefs.voti || prefs.compiti || prefs.argomenti || prefs.agenda || prefs.notizie || prefs.assenze || prefs.note);
        openBtn.classList.toggle('is-muted', !hasAnyEnabled);
    }
}

async function _postNotifyPrefsWithRetry(prefs) {
    let res = await fetch('/api/user/notify-preferences', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(prefs),
    });
    if (res.status === 401) {
        let saved = null;
        try {
            saved = JSON.parse(localStorage.getItem('edu-creds') || sessionStorage.getItem('edu-session-creds') || 'null');
        } catch (e) {}
        if (saved && saved.u && saved.p) {
            const lr = await fetch('/api/login', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    username: saved.u,
                    password: saved.p,
                    has_local_cache: true,
                    client_schema_version: EDU_CACHE_SCHEMA_VERSION,
                }),
            });
            const lj = await lr.json().catch(() => ({}));
            if (lj && lj.success) {
                res = await fetch('/api/user/notify-preferences', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify(prefs),
                });
            }
        }
    }
    return res;
}

async function saveNotifyPrefs(prefs) {
    const merged = _writeLocalNotifyPrefsOnly(prefs);
    if (State?.data) saveLocalUserCache(State.data);
    updateNotifyUI();
    try {
        const res = await _postNotifyPrefsWithRetry(merged);
        if (res.ok) {
            const data = await res.json().catch(() => ({}));
            if (data && data.preferences) {
                _writeLocalNotifyPrefsOnly(data.preferences);
                if (State?.data) saveLocalUserCache(State.data);
            }
        }
    } catch (e) {
        console.warn('Sync notify prefs error:', e);
    }
}

function openNotifyModal() {
    const modal = document.getElementById('notify-prefs-modal');
    if (modal) {
        updateNotifyUI();
        modal.style.display = 'flex';
    }
}

function closeNotifyModal() {
    const modal = document.getElementById('notify-prefs-modal');
    if (modal) {
        modal.style.display = 'none';
    }
}

window.openNotifyModal = openNotifyModal;
window.closeNotifyModal = closeNotifyModal;

document.addEventListener('click', async (e) => {
    const grantBtn = e.target.closest('#btn-grant-permission-from-prefs');
    if (grantBtn) {
        e.preventDefault();
        grantBtn.disabled = true;
        grantBtn.innerHTML = '<i class="fa-solid fa-circle-notch fa-spin"></i> <span>Attivazione...</span>';
        try {
            const granted = await requestPushNotificationPermission(true);
            if (granted) {
                const prefs = getLocalNotifyPrefs();
                prefs.all = true;
                saveNotifyPrefs(prefs);
                updateNotifyUI();
            }
        } finally {
            if (grantBtn) {
                grantBtn.disabled = false;
                grantBtn.innerHTML = '<i class="fa-solid fa-bell"></i> <span>Consenti Notifiche</span>';
            }
        }
        return;
    }

    const openBtn = e.target.closest('#open-notify-modal-btn');
    if (openBtn) {
        e.preventDefault();
        openNotifyModal();
        return;
    }
    const closeBtn = e.target.closest('#close-notify-modal-btn');
    if (closeBtn) {
        e.preventDefault();
        closeNotifyModal();
        return;
    }
    const doneBtn = e.target.closest('#close-notify-modal-done-btn');
    if (doneBtn) {
        e.preventDefault();
        closeNotifyModal();
        showToast('🔔 Preferenze notifiche salvate!', 'success');
        return;
    }
    const modal = document.getElementById('notify-prefs-modal');
    if (modal && e.target === modal) {
        closeNotifyModal();
    }
});

notifyKeys.forEach(k => {
    document.addEventListener('change', async (e) => {
        if (e.target && e.target.id === 'notify-pref-' + k) {
            const current = getLocalNotifyPrefs();
            current[k] = e.target.checked;
            saveNotifyPrefs(current);
            if (k === 'all') {
                updateSettingsPushToggleState(e.target.checked);
            }
            // Se l'utente attiva una notifica ma non ha ancora concesso il permesso al browser, chiedilo subito
            if (e.target.checked && typeof Notification !== 'undefined' && Notification.permission !== 'granted') {
                await requestPushNotificationPermission(true);
                updateNotifyUI();
            }
        }
    });
});



// ── Modal Onboarding & Permesso Notifiche Push ───────────────────────────
function hasAcceptedPushNotifications() {
    const prefs = getLocalNotifyPrefs();
    if (prefs.prompt_accepted) return true;
    if (localStorage.getItem("push_notifications_accepted") === "true") return true;
    if (typeof Notification !== 'undefined' && Notification.permission === 'granted') {
        localStorage.setItem("push_notifications_accepted", "true");
        return true;
    }
    return false;
}

function hasDismissedPushPrompt() {
    const prefs = getLocalNotifyPrefs();
    if (prefs.prompt_dismissed) return true;
    if (sessionStorage.getItem("push_prompt_dismissed_session") === "true") return true;
    return false;
}

function openPushPromptModal(force = false) {
    const modal = document.getElementById('push-prompt-modal');
    if (!modal) return;
    if (!force && (hasAcceptedPushNotifications() || hasDismissedPushPrompt())) return;

    // Rilevamento specifico per iOS
    const isIOS = /iPad|iPhone|iPod/.test(navigator.userAgent) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
    const isStandalone = window.navigator.standalone === true || window.matchMedia('(display-mode: standalone)').matches;
    const iosHint = document.getElementById('push-ios-hint');
    if (iosHint) {
        if (isIOS && !isStandalone && !('Notification' in window)) {
            iosHint.style.display = 'block';
        } else {
            iosHint.style.display = 'none';
        }
    }

    const btn = document.getElementById('btn-accept-push-modal');
    if (btn) {
        btn.disabled = false;
        btn.innerHTML = '<i class="fa-solid fa-bell"></i> <span>Attiva Notifiche</span>';
    }

    modal.style.display = 'flex';
}
window.openPushPromptModal = openPushPromptModal;

function closePushPromptModal(isDismiss = false) {
    const modal = document.getElementById('push-prompt-modal');
    if (modal) modal.style.display = 'none';
    if (isDismiss) {
        sessionStorage.setItem("push_prompt_dismissed_session", "true");
        const prefs = getLocalNotifyPrefs();
        prefs.prompt_dismissed = true;
        saveNotifyPrefs(prefs);
    }
}

async function handleAcceptPushModal() {
    const btn = document.getElementById('btn-accept-push-modal');
    if (btn) {
        btn.disabled = true;
        btn.innerHTML = '<i class="fa-solid fa-circle-notch fa-spin"></i> <span>Attivazione in corso...</span>';
    }

    try {
        if (typeof Notification === 'undefined') {
            const isIOS = /iPad|iPhone|iPod/.test(navigator.userAgent) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
            if (isIOS) {
                showToast('💡 Su iPhone tocca Condividi e "Aggiungi a Schermata Home" per abilitare le notifiche!', 'info');
                const iosHint = document.getElementById('push-ios-hint');
                if (iosHint) iosHint.style.display = 'block';
            } else {
                showToast('Notifiche push non supportate da questo browser.', 'warn');
            }
            closePushPromptModal(true);
            return;
        }

        const granted = await requestPushNotificationPermission(true);

        if (granted) {
            const prefs = getLocalNotifyPrefs();
            prefs.prompt_accepted = true;
            prefs.prompt_dismissed = true;
            saveNotifyPrefs(prefs);
            closePushPromptModal(false);
        } else {
            if (Notification.permission === 'denied') {
                showToast('⚠️ Permesso notifiche bloccato nelle impostazioni del browser', 'info');
                closePushPromptModal(true);
            } else {
                closePushPromptModal(true);
            }
        }
    } catch (err) {
        console.warn('[PushModal] Errore attivazione:', err);
        closePushPromptModal(true);
    } finally {
        if (btn) {
            btn.disabled = false;
            btn.innerHTML = '<i class="fa-solid fa-bell"></i> <span>Attiva Notifiche</span>';
        }
    }
}

const _sessionSeenPopupIds = new Set();
let _startupPopupShownInSession = false;
let _startupPopupFetchInFlight = false;

function _getSeenPopupSet(userHash) {
    const key = 'edu-seen-popups:' + (userHash || 'anon');
    try {
        const arr = JSON.parse(localStorage.getItem(key) || '[]');
        return new Set(Array.isArray(arr) ? arr : []);
    } catch (e) {
        return new Set();
    }
}

function _markPopupSeenLocallyAndRemote(popupId, userHash) {
    if (!popupId) return;
    _sessionSeenPopupIds.add(popupId);
    const key = 'edu-seen-popups:' + (userHash || 'anon');
    try {
        const seen = _getSeenPopupSet(userHash);
        seen.add(popupId);
        localStorage.setItem(key, JSON.stringify([...seen].slice(-60)));
    } catch (e) {}

    // Registra SUBITO anche su Cloud Firestore con keepalive:
    // se l'utente fa OK, chiude la X, preme Esc o ricarica senza fare il sondaggio, NON riapparirà mai più.
    fetch('/api/popup/seen', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ popup_id: popupId }),
        keepalive: true,
    }).catch(() => {});
}

function _escapePopupHtml(str) {
    const d = document.createElement('div');
    d.textContent = str == null ? '' : String(str);
    return d.innerHTML;
}

async function checkAccountStartupPopup(prefetchedPopup = null, userHashHint = null) {
    try {
        const dialog = $('edu-account-popup');
        if (!dialog || dialog.open || _startupPopupShownInSession) return;

        const userHash = String(userHashHint || State.data?.user_hash || localStorage.getItem('user_hash') || '').trim();
        let popup = prefetchedPopup;

        if (!popup) {
            if (_startupPopupFetchInFlight) return;
            _startupPopupFetchInFlight = true;
            try {
                const res = await fetch('/api/popup/pending');
                if (res.ok) {
                    const payload = await res.json();
                    popup = payload?.popup || null;
                }
            } catch (e) {
            } finally {
                _startupPopupFetchInFlight = false;
            }
        }

        if (!popup || !popup.id) return;
        const pid = String(popup.id);
        if (_sessionSeenPopupIds.has(pid) || _getSeenPopupSet(userHash).has(pid)) {
            return;
        }

        openAccountStartupPopup(popup, userHash);
    } catch (e) {
        console.warn('[AccountPopup] Errore controllo pop-up:', e);
    }
}

function openAccountStartupPopup(popup, userHash) {
    const dialog = $('edu-account-popup');
    if (!dialog || typeof dialog.showModal !== 'function' || dialog.open) return;

    const pid = String(popup.id);
    _startupPopupShownInSession = true;
    // Garanzia 100% One-Time: marcato come visto istantaneamente all'apertura
    _markPopupSeenLocallyAndRemote(pid, userHash);

    // Se il modal notifiche era già stato programmato, chiudilo per non sovrapporre due dialoghi
    const pushModal = $('push-prompt-modal');
    if (pushModal && pushModal.style.display && pushModal.style.display !== 'none') {
        pushModal.style.display = 'none';
    }

    const kind = String(popup.kind || 'notice');
    const style = ['info', 'feature', 'warn', 'danger'].includes(popup.style) ? popup.style : 'info';
    const badgeMeta = {
        info: { icon: 'fa-circle-info', label: 'Comunicazione' },
        feature: { icon: 'fa-sparkles', label: kind === 'notice' ? 'Novità' : 'Sondaggio' },
        warn: { icon: 'fa-triangle-exclamation', label: 'Importante' },
        danger: { icon: 'fa-bell', label: 'Avviso Urgente' },
    }[style];

    const titleHtml = _escapePopupHtml(popup.title || 'Comunicazione');
    const msgHtml = popup.message ? `<p class="edu-pop-desc">${_escapePopupHtml(popup.message)}</p>` : '';
    const btnLabel = _escapePopupHtml(popup.btn_label || (kind === 'notice' ? 'Ho capito' : 'Invia risposta'));
    const placeholder = _escapePopupHtml(popup.placeholder || 'Scrivi qui la tua risposta...');

    if (kind === 'notice') {
        dialog.innerHTML = `
            <div class="edu-pop-shell">
                <form method="dialog">
                    <div class="edu-pop-top">
                        <span class="edu-pop-badge ${style}"><i class="fa-solid ${badgeMeta.icon}" aria-hidden="true"></i> ${badgeMeta.label}</span>
                        <button type="submit" value="dismiss" class="edu-pop-close-x" aria-label="Chiudi avviso">
                            <i class="fa-solid fa-xmark" aria-hidden="true"></i>
                        </button>
                    </div>
                    <h1 id="edu-popup-title" class="edu-pop-title">${titleHtml}</h1>
                    ${msgHtml}
                    <div class="edu-pop-footer">
                        <button type="submit" value="ok" class="edu-pop-btn-pri" autofocus>
                            <i class="fa-solid fa-check" aria-hidden="true"></i> <span>${btnLabel}</span>
                        </button>
                    </div>
                </form>
            </div>
        `;
    } else {
        const opts = Array.isArray(popup.options) ? popup.options : [];
        let controlsHtml = '';

        if (kind === 'single' || kind === 'multi') {
            const inputType = kind === 'single' ? 'radio' : 'checkbox';
            const legendTxt = kind === 'single' ? 'Seleziona un\'opzione' : 'Seleziona una o più opzioni';
            controlsHtml += `
                <fieldset class="edu-pop-fieldset">
                    <legend class="edu-pop-legend">${legendTxt}</legend>
                    <div class="edu-pop-choices">
                        ${opts.map((opt, idx) => {
                            const id = `edu-pop-opt-${idx}`;
                            const escOpt = _escapePopupHtml(opt);
                            return `
                                <div class="edu-pop-choice-row">
                                    <input type="${inputType}" id="${id}" name="survey_choice" value="${escOpt}" ${idx === 0 ? 'autofocus' : ''}>
                                    <label for="${id}">${escOpt}</label>
                                </div>
                            `;
                        }).join('')}
                    </div>
                </fieldset>
            `;
        } else if (kind === 'rating') {
            controlsHtml += `
                <fieldset class="edu-pop-fieldset">
                    <legend class="edu-pop-legend">La tua valutazione da 1 a 5 stelle</legend>
                    <div class="edu-pop-stars" id="edu-pop-stars">
                        ${[1, 2, 3, 4, 5].map(n => `
                            <div class="edu-pop-star-item">
                                <input type="radio" id="edu-pop-star-${n}" name="survey_rating" value="${n}" ${n === 5 ? 'autofocus' : ''}>
                                <label for="edu-pop-star-${n}" data-star="${n}" aria-label="${n} ${n === 1 ? 'stella' : 'stelle'}">
                                    <i class="fa-solid fa-star" aria-hidden="true"></i>
                                </label>
                            </div>
                        `).join('')}
                    </div>
                </fieldset>
            `;
        }

        if (kind === 'text' || popup.allow_comment) {
            const lbl = kind === 'text' ? 'La tua risposta *' : 'Commento aggiuntivo (opzionale)';
            controlsHtml += `
                <div class="edu-pop-field">
                    <label for="edu-pop-textarea" class="edu-pop-lbl">${lbl}</label>
                    <textarea id="edu-pop-textarea" name="survey_text" class="edu-pop-textarea" maxlength="1000" placeholder="${placeholder}" ${kind === 'text' ? 'required autofocus' : ''}></textarea>
                </div>
            `;
        }

        dialog.innerHTML = `
            <div class="edu-pop-shell">
                <form id="edu-popup-survey-form" method="POST" action="/api/popup/respond" novalidate>
                    <div class="edu-pop-top">
                        <span class="edu-pop-badge ${style}"><i class="fa-solid ${badgeMeta.icon}" aria-hidden="true"></i> ${badgeMeta.label}</span>
                        <button type="button" id="edu-pop-dismiss-x" class="edu-pop-close-x" aria-label="Chiudi senza partecipare">
                            <i class="fa-solid fa-xmark" aria-hidden="true"></i>
                        </button>
                    </div>
                    <h1 id="edu-popup-title" class="edu-pop-title">${titleHtml}</h1>
                    ${msgHtml}
                    ${controlsHtml}
                    <div id="edu-pop-form-err" class="edu-pop-err" role="status" aria-live="polite" hidden></div>
                    <div class="edu-pop-footer">
                        <button type="button" id="edu-pop-skip-btn" class="edu-pop-btn-sec">Non ora</button>
                        <button type="submit" id="edu-pop-submit-btn" class="edu-pop-btn-pri">
                            <i class="fa-solid fa-paper-plane" aria-hidden="true"></i> <span>${btnLabel}</span>
                        </button>
                    </div>
                </form>
            </div>
        `;

        const closeWithoutAnswer = () => dialog.close('dismiss');
        $('edu-pop-dismiss-x')?.addEventListener('click', closeWithoutAnswer);
        $('edu-pop-skip-btn')?.addEventListener('click', closeWithoutAnswer);

        const starsBox = $('edu-pop-stars');
        if (starsBox) {
            const syncStars = () => {
                const checked = dialog.querySelector('input[name="survey_rating"]:checked');
                const val = checked ? Number(checked.value) : 0;
                starsBox.querySelectorAll('label[data-star]').forEach(lblEl => {
                    lblEl.classList.toggle('is-lit', Number(lblEl.dataset.star) <= val);
                });
            };
            starsBox.addEventListener('change', syncStars);
        }

        const formEl = $('edu-popup-survey-form');
        const errBox = $('edu-pop-form-err');
        const submitBtn = $('edu-pop-submit-btn');

        formEl?.addEventListener('submit', async (e) => {
            e.preventDefault();
            errBox.hidden = true;
            errBox.textContent = '';

            const textEl = $('edu-pop-textarea');
            if (textEl) textEl.removeAttribute('aria-invalid');

            const body = { popup_id: pid };
            if (kind === 'single') {
                const sel = dialog.querySelector('input[name="survey_choice"]:checked');
                if (!sel) {
                    errBox.textContent = 'Seleziona un\'opzione oppure premi "Non ora" per chiudere.';
                    errBox.hidden = false;
                    dialog.querySelector('input[name="survey_choice"]')?.focus();
                    return;
                }
                body.choice = sel.value;
            } else if (kind === 'multi') {
                const sels = Array.from(dialog.querySelectorAll('input[name="survey_choice"]:checked')).map(i => i.value);
                if (!sels.length) {
                    errBox.textContent = 'Seleziona almeno un\'opzione oppure premi "Non ora".';
                    errBox.hidden = false;
                    dialog.querySelector('input[name="survey_choice"]')?.focus();
                    return;
                }
                body.choices = sels;
            } else if (kind === 'rating') {
                const selStar = dialog.querySelector('input[name="survey_rating"]:checked');
                if (!selStar) {
                    errBox.textContent = 'Tocca una stella da 1 a 5 oppure premi "Non ora".';
                    errBox.hidden = false;
                    dialog.querySelector('input[name="survey_rating"]')?.focus();
                    return;
                }
                body.rating = Number(selStar.value);
            }

            if (textEl) {
                const txt = textEl.value.trim();
                if (kind === 'text' && !txt) {
                    errBox.textContent = 'Scrivi una risposta oppure premi "Non ora" per chiudere.';
                    errBox.hidden = false;
                    textEl.setAttribute('aria-invalid', 'true');
                    textEl.focus();
                    return;
                }
                if (txt) body.text = txt;
            }

            submitBtn.disabled = true;
            try {
                const res = await fetch('/api/popup/respond', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify(body),
                });
                const out = await res.json();
                if (!res.ok || !out.success) {
                    throw new Error(out.error || 'Errore durante l\'invio');
                }
                dialog.close('submitted');
                if (typeof showToast === 'function') {
                    showToast('Grazie! Risposta registrata.', 'success');
                }
            } catch (err) {
                submitBtn.disabled = false;
                errBox.textContent = err.message || 'Errore di connessione.';
                errBox.hidden = false;
            }
        });
    }

    const onClose = () => {
        const ret = dialog.returnValue;
        dialog.returnValue = '';
        dialog.removeEventListener('close', onClose);
        if (kind === 'notice' && ret === 'ok' && popup.link_view && typeof navigateTo === 'function') {
            navigateTo(popup.link_view);
        }
    };
    dialog.addEventListener('close', onClose);
    dialog.showModal();
}

function checkNotificationOnboarding() {
    try {
        // 1. Se già accettate o già rifiutate (salvato su Firebase / localStorage), non mostrare MAI più
        if (hasAcceptedPushNotifications() || hasDismissedPushPrompt()) return;

        // 2. Se rifiutate permanentemente dal browser nativo, salva nel DB e non mostrare più
        if (typeof Notification !== 'undefined' && Notification.permission === 'denied') {
            const prefs = getLocalNotifyPrefs();
            prefs.prompt_dismissed = true;
            saveNotifyPrefs(prefs);
            return;
        }

        // 3. Verifichiamo che l'utente sia loggato
        const userCreds = localStorage.getItem('edu-creds') || localStorage.getItem('edu-data-cache');
        if (!userCreds) return;

        // Mostra il modal con un breve ritardo per garantire che la dashboard sia visibile
        setTimeout(() => {
            if (_startupPopupShownInSession || $('edu-account-popup')?.open) return;
            if (hasAcceptedPushNotifications() || hasDismissedPushPrompt()) return;
            openPushPromptModal();
        }, 900);
    } catch (e) {
        console.warn('[PushOnboarding] Errore verifica:', e);
    }
}

async function requestPushNotificationPermission(showToastFeedback = true) {
    const userHash = localStorage.getItem("user_hash") || (State && State.data && State.data.user_hash);
    let perm = null;

    // 1. Richiesta sincrona e diretta dell'autorizzazione nativa del browser (User Gesture valida)
    if (typeof Notification !== 'undefined') {
        try {
            // Chiamata con timeout di sicurezza di 12 secondi per evitare qualsiasi freeze
            const reqPromise = Notification.requestPermission();
            const timeoutPromise = new Promise((resolve) => setTimeout(() => resolve(Notification.permission), 12000));
            perm = await Promise.race([reqPromise, timeoutPromise]);
        } catch (e) {
            perm = await new Promise((resolve) => {
                try {
                    Notification.requestPermission(resolve);
                } catch (err) {
                    resolve(Notification.permission || 'default');
                }
            });
        }
    }

    const isGranted = (perm === 'granted') || (typeof Notification !== 'undefined' && Notification.permission === 'granted');

    if (isGranted) {
        localStorage.setItem('push_notifications_accepted', 'true');
        localStorage.setItem('notification_prompt_shown', 'true');
        const prefsGranted = getLocalNotifyPrefs();
        prefsGranted.prompt_accepted = true;
        prefsGranted.prompt_dismissed = true;
        saveNotifyPrefs(prefsGranted);
        if (showToastFeedback) showToast('🔔 Notifiche attivate con successo!', 'success');
        updateSettingsPushToggleState(true);

        // 2. Notifica / registra OneSignal in background se configurato (senza bloccare la UI)
        if (window.ONESIGNAL_APP_ID && window.ONESIGNAL_APP_ID.trim() !== '') {
            try {
                if (window.OneSignal && window.OneSignal.Notifications) {
                    window.OneSignal.Notifications.requestPermission().catch(() => {});
                    if (userHash && window.OneSignal.login) {
                        window.OneSignal.login(userHash).catch(() => {});
                    }
                } else if (window.OneSignalDeferred) {
                    window.OneSignalDeferred.push(async function(OneSignal) {
                        try {
                            if (OneSignal.Notifications) await OneSignal.Notifications.requestPermission();
                            if (userHash && OneSignal.login) await OneSignal.login(userHash);
                        } catch (err) {}
                    });
                }
            } catch (err) {
                console.warn('[OneSignal] Background sync err:', err);
            }
        }
        return true;
    } else {
        updateSettingsPushToggleState(false);
        return false;
    }
}

// Event Listeners per il Modal di Onboarding Notifiche
document.addEventListener('click', (e) => {
    if (e.target.closest('#btn-accept-push-modal')) {
        e.preventDefault();
        handleAcceptPushModal();
        return;
    }
    if (e.target.closest('#btn-dismiss-push-modal') || e.target.closest('#close-push-prompt-btn')) {
        e.preventDefault();
        closePushPromptModal(true);
        return;
    }
    const modal = document.getElementById('push-prompt-modal');
    if (modal && e.target === modal) {
        closePushPromptModal(true);
    }
});


// ── Sincronizzazione Notifiche nelle Impostazioni ─────────────────────────────
function updateSettingsPushToggleState(forceState) {
    const toggle = document.getElementById('settings-push-toggle');
    const statusTxt = document.getElementById('settings-push-status');
    if (!toggle) return;

    let isEnabled = false;
    if (typeof forceState === 'boolean') {
        isEnabled = forceState;
    } else if (typeof Notification !== 'undefined') {
        const prefs = getLocalNotifyPrefs();
        isEnabled = (Notification.permission === 'granted') && (prefs.all !== false);
    }
    
    toggle.checked = isEnabled;
    if (statusTxt) {
        if (isEnabled) {
            statusTxt.textContent = 'Stato: Attive su questo dispositivo';
            statusTxt.style.color = 'var(--c-ok, #10b981)';
        } else {
            statusTxt.textContent = 'Stato: Non attive';
            statusTxt.style.color = 'var(--c-muted)';
        }
    }
}

document.addEventListener('change', async (e) => {
    if (e.target && e.target.id === 'settings-push-toggle') {
        if (e.target.checked) {
            const prefs = getLocalNotifyPrefs();
            prefs.all = true;
            saveNotifyPrefs(prefs);
            await requestPushNotificationPermission();
        } else {
            const prefs = getLocalNotifyPrefs();
            prefs.all = false;
            saveNotifyPrefs(prefs);
            updateSettingsPushToggleState(false);
            showToast('🔕 Notifiche disattivate nelle preferenze', 'info');
        }
    }
});

document.addEventListener('click', (e) => {
    if (e.target.closest('#settings-manage-notify-btn')) {
        e.preventDefault();
        openNotifyModal();
    }
});

// ── Service Worker Client Message Listener (NAVIGATE_VIEW) ───────────────────
if ('serviceWorker' in navigator) {
    navigator.serviceWorker.addEventListener('message', (event) => {
        if (event.data && event.data.type === 'NAVIGATE_VIEW' && event.data.view) {
            navigateTo(event.data.view);
            // Sincronizza sempre subito quando si apre una view da notifica
            setTimeout(() => runSync(false, true), 150);
        }
    });
}

// ── Manual Sync Button Listener ───────────────────────────────────────────────
document.addEventListener('click', (e) => {
    const btn = e.target.closest('#manual-sync-btn');
    if (btn) {
        e.preventDefault();
        runSync(false, true, true);
    }
});

// ── Automatic Background Sync on Resume / Visibility Change ──────────────────
const AUTO_RESUME_SYNC_MS = 15 * 60 * 1000;

document.addEventListener('visibilitychange', () => {
    if (document.visibilityState === 'visible' && State.data) {
        const lastSync = parseInt(localStorage.getItem('edu-data-ts') || '0', 10);
        if (Date.now() - lastSync > AUTO_RESUME_SYNC_MS) {
            console.log('[Resume] App tornata visibile dopo >15m, verifico cache Firestore...');
            runSync(false, false);
        }
    }
});

window.addEventListener('focus', () => {
    if (State.data) {
        const lastSync = parseInt(localStorage.getItem('edu-data-ts') || '0', 10);
        if (Date.now() - lastSync > AUTO_RESUME_SYNC_MS) {
            runSync(false, false);
        }
    }
});

(async function initNotifyPrefs() {
    updateNotifyUI();
    updateSettingsPushToggleState();
    try {
        const hasSessionCreds = Boolean(
            localStorage.getItem('edu-creds') || sessionStorage.getItem('edu-session-creds') || State?.data
        );
        if (!hasSessionCreds) return;

        // Se il browser ha già il permesso push attivo (utenti iscritti prima del flag prompt_accepted),
        // allinea una sola volta prompt_accepted=true su Firebase così il worker push li riconosce.
        if (typeof Notification !== 'undefined' && Notification.permission === 'granted') {
            const localP = getLocalNotifyPrefs();
            if (!localP.prompt_accepted) {
                localP.prompt_accepted = true;
                localP.prompt_dismissed = true;
                await saveNotifyPrefs(localP);
                return;
            }
        }

        // Evita una chiamata extra se notify_prefs è già inclusa in State.data (/api/login o /api/data)
        if (State?.data?.notify_prefs && typeof State.data.notify_prefs === 'object') {
            syncIncomingNotifyPrefs(State.data.notify_prefs, State.data.user_hash);
            return;
        }
    } catch (e) {}
})();

// ── EduTrack Story & Architecture Modal Controller ───────────────────────────
function openEduTrackStory() {
    const overlay = document.getElementById('edutrack-story-overlay');
    if (overlay) {
        overlay.classList.add('is-active');
        document.body.style.overflow = 'hidden';
    }
}

function closeEduTrackStory() {
    const overlay = document.getElementById('edutrack-story-overlay');
    if (overlay) {
        overlay.classList.remove('is-active');
        document.body.style.overflow = '';
    }
}

function switchStoryTab(tabId) {
    const tabBtns = document.querySelectorAll('.story-tab-btn');
    const tabPanes = document.querySelectorAll('.story-tab-content');
    
    tabBtns.forEach(btn => {
        if (btn.dataset.storyTab === tabId) {
            btn.classList.add('is-active');
        } else {
            btn.classList.remove('is-active');
        }
    });

    tabPanes.forEach(pane => {
        if (pane.id === `story-tab-${tabId}`) {
            pane.classList.add('is-active');
        } else {
            pane.classList.remove('is-active');
        }
    });
}

window.openEduTrackStory = openEduTrackStory;
window.closeEduTrackStory = closeEduTrackStory;
window.switchStoryTab = switchStoryTab;

document.addEventListener('click', (e) => {
    const overlay = document.getElementById('edutrack-story-overlay');
    if (overlay && e.target === overlay) {
        closeEduTrackStory();
    }
});

document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') {
        const overlay = document.getElementById('edutrack-story-overlay');
        if (overlay && overlay.classList.contains('is-active')) {
            closeEduTrackStory();
        }
    }
});

// ── Integrazione Google Calendar (Vista Dedicata) ──────────────────────────
let gcalFeedInfo = null;

async function initCalendarView() {
    if (!gcalFeedInfo) {
        try {
            const res = await fetch('/api/calendar/info');
            const data = await res.json();
            if (data.success) {
                gcalFeedInfo = data;
                updateGCalFeedUrls();
            } else {
                showToast(data.error || 'Errore caricamento feed', 'error');
            }
        } catch (e) {
            console.error(e);
            showToast('Errore di connessione al server', 'error');
        }
    } else {
        updateGCalFeedUrls();
    }
}

function updateGCalFeedUrls() {
    if (!gcalFeedInfo || !gcalFeedInfo.feed_url) return;

    const compitiChecked = $('gcal-view-opt-compiti') ? $('gcal-view-opt-compiti').checked : true;
    const argomentiChecked = $('gcal-view-opt-argomenti') ? $('gcal-view-opt-argomenti').checked : true;
    const agendaChecked = $('gcal-view-opt-agenda') ? $('gcal-view-opt-agenda').checked : true;

    const params = new URLSearchParams();
    if (!compitiChecked) params.set('compiti', '0');
    if (!argomentiChecked) params.set('argomenti', '0');
    if (!agendaChecked) params.set('agenda', '0');
    const qs = params.toString() ? ('?' + params.toString()) : '';

    const fullFeedUrl = gcalFeedInfo.feed_url + qs;
    const fullWebcalUrl = gcalFeedInfo.webcal_url + qs;
    const gcalUrl = `https://calendar.google.com/calendar/render?cid=${encodeURIComponent(fullFeedUrl)}`;
    const exportUrl = `/api/calendar/export.ics?token=${gcalFeedInfo.token}${qs ? ('&' + params.toString()) : ''}`;

    if ($('gcal-view-feed-url-input')) $('gcal-view-feed-url-input').value = fullFeedUrl;
    if ($('gcal-view-btn-subscribe-gcal')) $('gcal-view-btn-subscribe-gcal').href = gcalUrl;
    if ($('gcal-view-btn-apple')) $('gcal-view-btn-apple').href = fullWebcalUrl;
    if ($('gcal-view-btn-export')) $('gcal-view-btn-export').href = exportUrl;
}

function copyGCalFeedUrl() {
    const input = $('gcal-view-feed-url-input');
    if (!input) return;

    const textToCopy = input.value;
    const feedback = () => {
        showToast('Link iCalendar copiato negli appunti!', 'success');
        const btn = $('btn-copy-gcal-view-feed');
        if (btn) {
            const orig = btn.innerHTML;
            btn.innerHTML = '<i class="fa-solid fa-check"></i> <span>Copiato!</span>';
            setTimeout(() => { btn.innerHTML = orig; }, 2000);
        }
    };

    if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(textToCopy).then(feedback).catch(() => {
            input.select();
            document.execCommand('copy');
            feedback();
        });
    } else {
        input.select();
        document.execCommand('copy');
        feedback();
    }
}

async function resetGCalFeedToken() {
    if (!confirm('Sei sicuro di voler rigenerare il link? I calendari precedentemente collegati smetteranno di sincronizzarsi.')) {
        return;
    }
    try {
        const res = await fetch('/api/calendar/token/reset', { method: 'POST' });
        const data = await res.json();
        if (data.success) {
            gcalFeedInfo = data;
            updateGCalFeedUrls();
            showToast('Nuovo link generato con successo!', 'success');
        } else {
            showToast(data.error || 'Errore durante la rigenerazione', 'error');
        }
    } catch (e) {
        showToast('Errore di connessione', 'error');
    }
}

window.initCalendarView = initCalendarView;
window.updateGCalFeedUrls = updateGCalFeedUrls;
window.copyGCalFeedUrl = copyGCalFeedUrl;
window.resetGCalFeedToken = resetGCalFeedToken;

// ── Google Calendar Aggiunta Singolo Evento ──────────────────────────────
function extractItemTime(item) {
    if (!item) return null;
    const searchStr = `${item.orario || ''} ${item.docente || ''} ${item.contenuto || ''} ${item.argomento || ''} ${item.titolo || ''}`;
    const matches = [...searchStr.matchAll(/\b(\d{1,2})[:.](\d{2})\b/g)];
    if (!matches || matches.length === 0) return null;

    const h1 = parseInt(matches[0][1], 10);
    const m1 = parseInt(matches[0][2], 10);

    let h2, m2;
    if (matches.length >= 2) {
        h2 = parseInt(matches[1][1], 10);
        m2 = parseInt(matches[1][2], 10);
        if (h2 < h1 || (h2 === h1 && m2 <= m1)) {
            h2 = (h1 + 1) % 24;
            m2 = m1;
        }
    } else {
        // Blocco da un'ora (es. 10.15 -> 11.15)
        h2 = (h1 + 1) % 24;
        m2 = m1;
    }

    return {
        startHour: h1,
        startMin: m1,
        endHour: h2,
        endMin: m2,
        startStr: `${String(h1).padStart(2, '0')}:${String(m1).padStart(2, '0')}`,
        endStr: `${String(h2).padStart(2, '0')}:${String(m2).padStart(2, '0')}`
    };
}

function formatGCalDateParam(dateObj, timeInfo) {
    if (!dateObj || isNaN(dateObj.getTime())) return '';
    const y = dateObj.getFullYear();
    const mo = String(dateObj.getMonth() + 1).padStart(2, '0');
    const d = String(dateObj.getDate()).padStart(2, '0');

    if (timeInfo && typeof timeInfo.startHour === 'number') {
        const sh = String(timeInfo.startHour).padStart(2, '0');
        const sm = String(timeInfo.startMin).padStart(2, '0');
        const eh = String(timeInfo.endHour).padStart(2, '0');
        const em = String(timeInfo.endMin).padStart(2, '0');

        let endDay = d;
        let endMo = mo;
        let endY = y;
        if (timeInfo.endHour < timeInfo.startHour) {
            const nextDay = new Date(dateObj.getTime() + 86400000);
            endY = nextDay.getFullYear();
            endMo = String(nextDay.getMonth() + 1).padStart(2, '0');
            endDay = String(nextDay.getDate()).padStart(2, '0');
        }
        return `${y}${mo}${d}T${sh}${sm}00/${endY}${endMo}${endDay}T${eh}${em}00`;
    }

    const nextDay = new Date(dateObj.getTime() + 86400000);
    const ny = nextDay.getFullYear();
    const nm = String(nextDay.getMonth() + 1).padStart(2, '0');
    const nd = String(nextDay.getDate()).padStart(2, '0');
    return `${y}${mo}${d}/${ny}${nm}${nd}`;
}

function quickAddCompitoToGCal(c) {
    if (!c) return;
    const dateObj = parseDateIT(c.data);
    const timeInfo = extractItemTime(c);
    const dates = formatGCalDateParam(dateObj, timeInfo);

    const isCompito = /asseg|compit/i.test(c.tipo) || c.stato === 'Da fare' || c.stato === 'Fatto';
    const prefix = isCompito ? 'Compito' : 'Lezione';
    const materia = (c.materia || 'Scuola').trim();

    let rawDet = (c.contenuto || c.argomento || '').trim();
    let cleanDet = rawDet.replace(/\s+/g, ' ').trim();
    // Titolo arricchito con dettagli, es: "Lezione: LETTERE ITALIANE - Dante, Canto V"
    let title = `${prefix}: ${materia}`;
    if (cleanDet && cleanDet.toLowerCase() !== 'nessun dettaglio') {
        if (cleanDet.length > 120) {
            cleanDet = cleanDet.substring(0, 117).trim() + '…';
        }
        title += ` - ${cleanDet}`;
    }

    let details = `Materia: ${materia}\n`;
    details += `Tipo: ${isCompito ? 'Compito / Assegnazione' : 'Argomento lezione'}\n`;
    if (timeInfo) details += `Orario: ${timeInfo.startStr} - ${timeInfo.endStr}\n`;
    if (c.docente) details += `Docente: ${c.docente}\n`;
    if (c.stato) details += `Stato: ${c.stato}\n`;
    if (rawDet) details += `\nDettagli:\n${rawDet}\n`;
    details += `\nEduTrack Registro Elettronico`;

    let url = `https://calendar.google.com/calendar/render?action=TEMPLATE&text=${encodeURIComponent(title)}&details=${encodeURIComponent(details)}`;
    if (dates) url += `&dates=${dates}&ctz=Europe/Rome`;
    window.open(url, '_blank', 'noopener,noreferrer');
}

function quickAddAgendaToGCal(a) {
    if (!a) return;
    const dateObj = parseDateIT(a.data);
    const timeInfo = extractItemTime(a);
    const dates = formatGCalDateParam(dateObj, timeInfo);

    const tipo = (a.tipo || 'Evento').trim();
    const tit = (a.titolo || a.nota || 'Impegno').trim();
    let rawDet = ((a.nota && a.nota !== tit) ? a.nota : (a.descrizione || '')).trim();
    let cleanDet = rawDet.replace(/\s+/g, ' ').trim();

    let title = `[${tipo}] ${tit}`;
    if (cleanDet && !tit.toLowerCase().includes(cleanDet.toLowerCase()) && cleanDet.toLowerCase() !== 'nessun dettaglio') {
        if (cleanDet.length > 120) {
            cleanDet = cleanDet.substring(0, 117).trim() + '…';
        }
        title += ` - ${cleanDet}`;
    }

    let details = `Titolo: ${tit}\n`;
    details += `Tipo: ${tipo}\n`;
    if (timeInfo) details += `Orario: ${timeInfo.startStr} - ${timeInfo.endStr}\n`;
    else if (a.orario) details += `Orario: ${a.orario}\n`;
    if (a.docente) details += `Docente: ${a.docente}\n`;
    if (rawDet) details += `Note: ${rawDet}\n`;
    details += `\nEduTrack Registro Elettronico`;

    let url = `https://calendar.google.com/calendar/render?action=TEMPLATE&text=${encodeURIComponent(title)}&details=${encodeURIComponent(details)}`;
    if (dates) url += `&dates=${dates}&ctz=Europe/Rome`;
    window.open(url, '_blank', 'noopener,noreferrer');
}

function generateSingleIcsContent(summary, description, dateObj, timeInfo) {
    const pad = n => String(n).padStart(2, '0');
    const y = dateObj.getFullYear();
    const mo = pad(dateObj.getMonth() + 1);
    const d = pad(dateObj.getDate());

    let dtStartLine, dtEndLine;
    if (timeInfo && typeof timeInfo.startHour === 'number') {
        const sh = pad(timeInfo.startHour);
        const sm = pad(timeInfo.startMin);
        const eh = pad(timeInfo.endHour);
        const em = pad(timeInfo.endMin);

        let endD = d, endMo = mo, endY = y;
        if (timeInfo.endHour < timeInfo.startHour) {
            const nextDay = new Date(dateObj.getTime() + 86400000);
            endY = nextDay.getFullYear();
            endMo = pad(nextDay.getMonth() + 1);
            endD = pad(nextDay.getDate());
        }
        dtStartLine = `DTSTART;TZID=Europe/Rome:${y}${mo}${d}T${sh}${sm}00`;
        dtEndLine   = `DTEND;TZID=Europe/Rome:${endY}${endMo}${endD}T${eh}${em}00`;
    } else {
        const nextDay = new Date(dateObj.getTime() + 86400000);
        const ny = nextDay.getFullYear();
        const nm = pad(nextDay.getMonth() + 1);
        const nd = pad(nextDay.getDate());
        dtStartLine = `DTSTART;VALUE=DATE:${y}${mo}${d}`;
        dtEndLine   = `DTEND;VALUE=DATE:${ny}${nm}${nd}`;
    }

    const cleanSum = String(summary || 'Evento').replace(/[\r\n]+/g, ' ').replace(/[\\;,]/g, c => '\\' + c);
    const cleanDesc = String(description || '').replace(/\r\n/g, '\\n').replace(/[\r\n]/g, '\\n').replace(/[\\;,]/g, c => (c === '\\' ? '\\\\' : '\\' + c));
    const uid = 'single_' + Date.now() + '_' + Math.random().toString(36).substr(2, 9) + '@edutrack.app';
    const nowStamp = new Date().toISOString().replace(/[-:]/g, '').split('.')[0] + 'Z';

    return [
        'BEGIN:VCALENDAR',
        'VERSION:2.0',
        'PRODID:-//EduTrack//Registro Elettronico//IT',
        'CALSCALE:GREGORIAN',
        'METHOD:PUBLISH',
        'BEGIN:VTIMEZONE',
        'TZID:Europe/Rome',
        'X-LIC-LOCATION:Europe/Rome',
        'BEGIN:DAYLIGHT',
        'TZOFFSETFROM:+0100',
        'TZOFFSETTO:+0200',
        'TZNAME:CEST',
        'DTSTART:19700329T020000',
        'RRULE:FREQ=YEARLY;BYMONTH=3;BYDAY=-1SU',
        'END:DAYLIGHT',
        'BEGIN:STANDARD',
        'TZOFFSETFROM:+0200',
        'TZOFFSETTO:+0100',
        'TZNAME:CET',
        'DTSTART:19701025T030000',
        'RRULE:FREQ=YEARLY;BYMONTH=10;BYDAY=-1SU',
        'END:STANDARD',
        'END:VTIMEZONE',
        'BEGIN:VEVENT',
        `UID:${uid}`,
        `DTSTAMP:${nowStamp}`,
        dtStartLine,
        dtEndLine,
        `SUMMARY:${cleanSum}`,
        `DESCRIPTION:${cleanDesc}`,
        'STATUS:CONFIRMED',
        'END:VEVENT',
        'END:VCALENDAR'
    ].join('\r\n') + '\r\n';
}

function openAppleCalendarEvent(title, details, dateObj, timeInfo) {
    if (!dateObj || isNaN(dateObj.getTime())) {
        if (typeof showToast === 'function') showToast('Data non valida per il calendario', 'error');
        return;
    }
    const icsContent = generateSingleIcsContent(title, details, dateObj, timeInfo);
    const blob = new Blob([icsContent], { type: 'text/calendar;charset=utf-8' });
    const url = URL.createObjectURL(blob);

    const safeName = (title || 'evento').replace(/[^a-zA-Z0-9_\-]/g, '_').substring(0, 40);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${safeName}.ics`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    setTimeout(() => URL.revokeObjectURL(url), 2500);
    if (typeof showToast === 'function') showToast('Apertura evento per Apple Calendar...', 'success');
}

function quickAddCompitoToApple(c) {
    if (!c) return;
    const dateObj = parseDateIT(c.data);
    const timeInfo = extractItemTime(c);

    const isCompito = /asseg|compit/i.test(c.tipo) || c.stato === 'Da fare' || c.stato === 'Fatto';
    const prefix = isCompito ? 'Compito' : 'Lezione';
    const materia = (c.materia || 'Scuola').trim();

    let rawDet = (c.contenuto || c.argomento || '').trim();
    let cleanDet = rawDet.replace(/\s+/g, ' ').trim();
    let title = `${prefix}: ${materia}`;
    if (cleanDet && cleanDet.toLowerCase() !== 'nessun dettaglio') {
        if (cleanDet.length > 120) {
            cleanDet = cleanDet.substring(0, 117).trim() + '…';
        }
        title += ` - ${cleanDet}`;
    }

    let details = `Materia: ${materia}\n`;
    details += `Tipo: ${isCompito ? 'Compito / Assegnazione' : 'Argomento lezione'}\n`;
    if (timeInfo) details += `Orario: ${timeInfo.startStr} - ${timeInfo.endStr}\n`;
    if (c.docente) details += `Docente: ${c.docente}\n`;
    if (c.stato) details += `Stato: ${c.stato}\n`;
    if (rawDet) details += `\nDettagli:\n${rawDet}\n`;
    details += `\nEduTrack Registro Elettronico`;

    openAppleCalendarEvent(title, details, dateObj, timeInfo);
}

function quickAddAgendaToApple(a) {
    if (!a) return;
    const dateObj = parseDateIT(a.data);
    const timeInfo = extractItemTime(a);

    const tipo = (a.tipo || 'Evento').trim();
    const tit = (a.titolo || a.nota || 'Impegno').trim();
    let rawDet = ((a.nota && a.nota !== tit) ? a.nota : (a.descrizione || '')).trim();
    let cleanDet = rawDet.replace(/\s+/g, ' ').trim();

    let title = `[${tipo}] ${tit}`;
    if (cleanDet && !tit.toLowerCase().includes(cleanDet.toLowerCase()) && cleanDet.toLowerCase() !== 'nessun dettaglio') {
        if (cleanDet.length > 120) {
            cleanDet = cleanDet.substring(0, 117).trim() + '…';
        }
        title += ` - ${cleanDet}`;
    }

    let details = `Titolo: ${tit}\n`;
    details += `Tipo: ${tipo}\n`;
    if (timeInfo) details += `Orario: ${timeInfo.startStr} - ${timeInfo.endStr}\n`;
    else if (a.orario) details += `Orario: ${a.orario}\n`;
    if (a.docente) details += `Docente: ${a.docente}\n`;
    if (rawDet) details += `Note: ${rawDet}\n`;
    details += `\nEduTrack Registro Elettronico`;

    openAppleCalendarEvent(title, details, dateObj, timeInfo);
}

window.extractItemTime = extractItemTime;
window.formatGCalDateParam = formatGCalDateParam;
window.quickAddCompitoToGCal = quickAddCompitoToGCal;
window.quickAddAgendaToGCal = quickAddAgendaToGCal;
window.quickAddCompitoToApple = quickAddCompitoToApple;
window.quickAddAgendaToApple = quickAddAgendaToApple;
window.generateSingleIcsContent = generateSingleIcsContent;
window.openAppleCalendarEvent = openAppleCalendarEvent;

// ═══════════════════════════════════════════════════════════════════════════
// TESSERA MENSA & BADGE BARCODE ENGINE
// ═══════════════════════════════════════════════════════════════════════════

let currentBadgeCode = "";

function initBadgeView() {
    if (State.data && State.data.badge && State.data.badge.codice) {
        populateBadge(State.data.badge);
    } else {
        refreshBadge(false);
    }
}

function populateBadge(badgeData) {
    if (!badgeData) return;
    const code = (badgeData.codice || '').toString().trim();
    if (!code) {
        renderEmptyBadgeState();
        return;
    }
    currentBadgeCode = code;

    const studentName = badgeData.studente || (State.data && State.data.utente && State.data.utente.name) || 'Studente';
    const nameEl = $('badge-student-name');
    if (nameEl) nameEl.textContent = studentName;

    const userFoto = State.data && State.data.utente && State.data.utente.foto;
    const badgeFoto = badgeData.foto;
    const photoUrl = [userFoto, badgeFoto].find(u => typeof u === 'string' && u.startsWith('data:'))
        || badgeFoto
        || userFoto;
    const photoEl = $('badge-student-photo');
    const iconEl = $('badge-student-icon');
    if (photoEl && iconEl) {
        if (photoUrl) {
            photoEl.onerror = () => {
                photoEl.style.display = 'none';
                iconEl.style.display = 'block';
            };
            photoEl.src = photoUrl;
            photoEl.style.display = 'block';
            iconEl.style.display = 'none';
        } else {
            photoEl.style.display = 'none';
            iconEl.style.display = 'block';
        }
    }

    const valEl = $('badge-code-val');
    if (valEl) valEl.textContent = code;

    const modalValEl = $('barcode-modal-value');
    if (modalValEl) modalValEl.textContent = code;

    renderBarcodes(code);
}

function renderBarcodes(code) {
    if (!code) return;
    if (typeof JsBarcode === 'undefined') {
        setTimeout(() => renderBarcodes(code), 100);
        return;
    }

    try {
        const cardSvg = document.getElementById('barcode-container');
        if (cardSvg) {
            cardSvg.innerHTML = '';
            JsBarcode(cardSvg, code, {
                format: "CODE128",
                lineColor: "#000000",
                width: 3,
                height: 100,
                displayValue: false,
                margin: 8,
                background: "#ffffff"
            });
            const w = cardSvg.getAttribute('width');
            const h = cardSvg.getAttribute('height');
            if (w && h) {
                const numW = parseFloat(w);
                const numH = parseFloat(h);
                if (numW && numH) {
                    cardSvg.setAttribute('viewBox', `0 0 ${numW} ${numH}`);
                }
            }
            cardSvg.removeAttribute('width');
            cardSvg.removeAttribute('height');
            cardSvg.style.width = '100%';
            cardSvg.style.maxWidth = '420px';
            cardSvg.style.height = 'auto';
            cardSvg.style.display = 'block';
            cardSvg.style.margin = '0 auto';
        }
    } catch (e) {
        console.error('Errore generazione codice a barre card:', e);
    }
}

function updateBarcodeModalLayout() {
    const content = $('barcode-modal-content');
    if (!content) return;
    const isMobilePortrait = (window.innerWidth <= 768 && window.innerHeight > window.innerWidth);
    if (isMobilePortrait) {
        content.classList.add('barcode-modal-mobile-rotated');
    } else {
        content.classList.remove('barcode-modal-mobile-rotated');
    }
}

function renderModalBarcode(code) {
    if (!code) return;
    if (typeof JsBarcode === 'undefined') {
        setTimeout(() => renderModalBarcode(code), 60);
        return;
    }

    try {
        const modalSvg = document.getElementById('barcode-modal-container');
        if (!modalSvg) return;

        modalSvg.innerHTML = '';
        const isRotated = (window.innerWidth <= 768 && window.innerHeight > window.innerWidth);

        JsBarcode(modalSvg, code, {
            format: "CODE128",
            lineColor: "#000000",
            width: isRotated ? 4.5 : 4,
            height: isRotated ? 140 : 160,
            displayValue: false,
            margin: 10,
            background: "#ffffff"
        });

        const w = modalSvg.getAttribute('width');
        const h = modalSvg.getAttribute('height');
        if (w && h) {
            const numW = parseFloat(w);
            const numH = parseFloat(h);
            if (numW && numH) {
                modalSvg.setAttribute('viewBox', `0 0 ${numW} ${numH}`);
                modalSvg.setAttribute('preserveAspectRatio', 'xMidYMid meet');
            }
        }
        modalSvg.removeAttribute('width');
        modalSvg.removeAttribute('height');
        modalSvg.style.width = '100%';
        modalSvg.style.height = 'auto';
        modalSvg.style.display = 'block';
        modalSvg.style.margin = '0 auto';
    } catch (e) {
        console.error('Errore generazione codice a barre modale:', e);
    }
}

function renderEmptyBadgeState() {
    const valEl = $('badge-code-val');
    if (valEl) valEl.textContent = 'Nessun codice disponibile';
}

function openBarcodeModal() {
    const modal = $('barcode-modal');
    if (!modal) return;
    modal.style.display = 'flex';
    document.body.style.overflow = 'hidden';

    updateBarcodeModalLayout();

    const code = currentBadgeCode || ($('badge-code-val') ? $('badge-code-val').textContent.trim() : '');
    if (code && code !== '—' && code !== 'Nessun codice disponibile') {
        const modalVal = $('barcode-modal-value');
        if (modalVal) modalVal.textContent = code;
        renderModalBarcode(code);
    }
}

function closeBarcodeModal() {
    const modal = $('barcode-modal');
    if (!modal) return;
    modal.style.display = 'none';
    document.body.style.overflow = 'auto';
}

function copyBadgeCode() {
    if (!currentBadgeCode) {
        showToast('Nessun codice tessera da copiare.', 'warning');
        return;
    }
    const feedback = () => {
        showToast(`Codice tessera ${currentBadgeCode} copiato!`, 'success');
        const icon = $('copy-badge-icon');
        const text = $('copy-badge-text');
        if (icon && text) {
            icon.className = 'fa-solid fa-check';
            text.textContent = 'Copiato!';
            setTimeout(() => {
                icon.className = 'fa-regular fa-copy';
                text.textContent = 'Copia Codice';
            }, 2000);
        }
    };

    if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(currentBadgeCode).then(feedback).catch(() => {
            feedback();
        });
    } else {
        feedback();
    }
}

async function refreshBadge(showNotification = true) {
    const icon = $('badge-refresh-icon');
    if (icon) icon.classList.add('fa-spin');

    try {
        const res = await fetch('/api/badge');
        const data = await res.json();
        if (data.success && data.badge) {
            if (State.data) {
                State.data.badge = data.badge;
            }
            populateBadge(data.badge);
            if (showNotification) showToast('Codice tessera mensa aggiornato!', 'success');
        } else {
            if (showNotification) showToast(data.error || 'Impossibile aggiornare la tessera.', 'error');
        }
    } catch (e) {
        console.error('Errore aggiornamento badge:', e);
        if (showNotification) showToast('Errore di connessione.', 'error');
    } finally {
        if (icon) icon.classList.remove('fa-spin');
    }
}

document.addEventListener('click', function(e) {
    const modal = $('barcode-modal');
    if (modal && e.target === modal) {
        closeBarcodeModal();
    }
});

document.addEventListener('keydown', function(e) {
    if (e.key === 'Escape' || e.keyCode === 27) {
        closeBarcodeModal();
    }
});

window.addEventListener('resize', function() {
    const modal = $('barcode-modal');
    if (modal && modal.style.display === 'flex') {
        updateBarcodeModalLayout();
        const code = currentBadgeCode || ($('badge-code-val') ? $('badge-code-val').textContent.trim() : '');
        if (code && code !== '—' && code !== 'Nessun codice disponibile') {
            renderModalBarcode(code);
        }
    }
});

window.initBadgeView = initBadgeView;
window.populateBadge = populateBadge;
window.renderBarcodes = renderBarcodes;
window.renderModalBarcode = renderModalBarcode;
window.openBarcodeModal = openBarcodeModal;
window.closeBarcodeModal = closeBarcodeModal;
window.updateBarcodeModalLayout = updateBarcodeModalLayout;
window.copyBadgeCode = copyBadgeCode;
window.refreshBadge = refreshBadge;



