/* ===================================================
   EduTrack — Core Application Script V4
   =================================================== */

'use strict';

// ────────────────────────────────────────────────────
// STATE
// ────────────────────────────────────────────────────
const State = {
    data: null,
    charts: {},
    dashRange: 'all',
    sortDir: 'date-desc',
    theme: localStorage.getItem('edu-theme') || 'dark', // Defaulting to dark for premium feel
    accentColor: localStorage.getItem('edu-accent') || '#2563eb',
    isDynamicTheme: localStorage.getItem('edu-dynamic') === 'true',
};

// ────────────────────────────────────────────────────
// UTILITY
// ────────────────────────────────────────────────────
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
    
    // Suono o effetto aggiuntivo opzionale (visivo)
    document.body.style.transition = 'filter 2s';
    document.body.style.filter = 'sepia(0.5) hue-rotate(320deg)'; // Effetto "Infinito"

    icons.forEach(icon => {
        originalIcons.push({ el: icon, class: icon.className });
        icon.className = 'fa-solid fa-hand-back-fist'; // Il guanto
        icon.style.color = '#fbbf24'; // Oro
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

// ────────────────────────────────────────────────────
// THEME
// ────────────────────────────────────────────────────
function applyTheme(theme) {
    State.theme = theme;
    document.documentElement.setAttribute('data-theme', theme);
    localStorage.setItem('edu-theme', theme);

    // Update settings buttons
    if ($('btn-theme-dark')) {
        $('btn-theme-dark').classList.toggle('active', theme === 'dark');
        $('btn-theme-light').classList.toggle('active', theme === 'light');
    }

    // Aggiorna colori Chart.js
    Chart.defaults.color = theme === 'dark' ? '#8b8b9e' : '#6b6b80';
    
    // Riapplica colore accent
    applyAccentColor(State.accentColor);
}

function updateDynamicTheme() {
    if (!State.isDynamicTheme || !State.data?.voti) return;
    
    const validi = State.data.voti.filter(v => parseVoto(v.voto) !== null && !v.peso_zero);
    if (!validi.length) return;
    
    const media = validi.reduce((acc, v) => acc + parseVoto(v.voto), 0) / validi.length;
    let color = '#2563eb'; // Default Blue
    let msg = "Media neutra";
    
    if (media >= 8) { 
        color = '#10b981'; // Emerald
        msg = "Prestazioni eccellenti! 🌟";
    } else if (media >= 7) { 
        color = '#2563eb'; // Blue
        msg = "Andamento molto buono 👍";
    } else if (media >= 6) { 
        color = '#f59e0b'; // Amber
        msg = "Media sufficiente. Impegnati! 📈";
    } else { 
        color = '#ef4444'; // Red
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

    // Update pickers active state
    $$('.color-picker').forEach(p => p.classList.toggle('active', p.dataset.color === color));
}
applyTheme(State.theme);

const toggleTheme = () => {
    applyTheme(State.theme === 'dark' ? 'light' : 'dark');
    if (State.charts.dash)   { State.charts.dash.destroy();   State.charts.dash   = null; }
    if (State.charts.medie)  { State.charts.medie.destroy();  State.charts.medie  = null; }
    if (State.charts.radar)  { State.charts.radar.destroy();  State.charts.radar  = null; }
    if (State.charts.spark)  { State.charts.spark.destroy();  State.charts.spark  = null; }
    if (monitAndChart)       { monitAndChart.destroy();       monitAndChart       = null; }
    if (monitDistChart)      { monitDistChart.destroy();      monitDistChart      = null; }
    if (State.data) {
        const current = document.querySelector('.sb-link.is-active, .bn-item.is-active')?.dataset.view;
        renderChartIfNeeded(current);
    }
};

function initThemeMenu() {
    if (!$('view-personalizza')) return;

    $('btn-theme-dark').onclick = () => applyTheme('dark');
    $('btn-theme-light').onclick = () => applyTheme('light');

    $$('.color-picker').forEach(p => {
        p.onclick = () => {
            if (State.isDynamicTheme) return; // Priorità al dinamico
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

// ────────────────────────────────────────────────────
// DATE DISPLAY
// ────────────────────────────────────────────────────
function updateDateDisplay() {
    const now = new Date();
    $('current-date').textContent = now.toLocaleDateString('it-IT', {weekday:'long', day:'numeric', month:'long'})
        .replace(/^./, c => c.toUpperCase());
}
updateDateDisplay();
setInterval(updateDateDisplay, 60000);

// ────────────────────────────────────────────────────
// NAVIGATION (Sidebar + Mobile Bottom Nav)
// ────────────────────────────────────────────────────
const pageTitles = {
    dashboard: 'Dashboard',
    voti:      'Voti e Valutazioni',
    agenda:    'Calendaro Agenda',
    compiti:   'Compiti & Studio',
    assenze:   'Registro Assenze',
    note:      'Note Disciplinari',
    changelog: 'Diario Aggiornamenti',
    personalizza: 'Personalizza Interfaccia',
    confronta: 'Confronta Voti',
};

function navigateTo(view) {
    // Update sidebar links
    $$('.sb-link').forEach(l => l.classList.toggle('is-active', l.dataset.view === view));
    // Update bottom nav
    $$('.bn-item').forEach(b => b.classList.toggle('is-active', b.dataset.view === view));

    // Hide all views
    $$('.view').forEach(v => v.classList.remove('is-active'));
    const target = $(`view-${view}`);
    if (!target) return;

    // Animate view in
    target.classList.add('is-active');
    $('tb-page-title').textContent = pageTitles[view] || view;

    // Close mobile sidebar
    closeMobileSidebar();

    // Render charts if needed
    if (State.data) renderChartIfNeeded(view);

    // Trigger stagger animation reset for child elements
    target.querySelectorAll('[class*="anim-fade-up"]').forEach(el => {
        el.style.animation = 'none';
        // eslint-disable-next-line no-unused-expressions
        el.offsetHeight; // reflow
        el.style.animation = '';
    });

    // Auto-scroll to Today OR Start in Compiti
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
}

// Sidebar & Bottom Nav listeners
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

$('close-more-menu').addEventListener('click', () => $('more-menu').classList.remove('is-active'));

// Mobile sidebar toggle (legacy or for tablet)
const sidebar = $('sidebar');
const overlay = $('sidebar-overlay');
const menuBtn = $('mobile-menu-btn');

function openMobileSidebar()  { sidebar.classList.add('is-open'); overlay.classList.add('is-open'); }
function closeMobileSidebar() { sidebar.classList.remove('is-open'); overlay.classList.remove('is-open'); }

if (menuBtn) menuBtn.addEventListener('click', openMobileSidebar);
if (overlay) overlay.addEventListener('click', closeMobileSidebar);

// ────────────────────────────────────────────────────
// LOGOUT
// ────────────────────────────────────────────────────
const doLogout = () => {
    localStorage.removeItem('edu-creds');
    localStorage.removeItem('edu-data-cache');
    $('app-screen').style.opacity = '0';
    $('app-screen').style.transition = 'opacity .4s';
    setTimeout(() => fetch('/api/logout', { method:'POST' }).then(() => location.reload()), 350);
};

$('app-logout-btn').addEventListener('click', doLogout);
if ($('logout-btn-mobile')) $('logout-btn-mobile').addEventListener('click', doLogout);

// ────────────────────────────────────────────────────
// SHOW PASSWORD TOGGLE
// ────────────────────────────────────────────────────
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

// ────────────────────────────────────────────────────
// REMEMBER-ME: Precompila i campi al caricamento e auto-login
// ────────────────────────────────────────────────────
// ────────────────────────────────────────────────────
// REMEMBER-ME: Precompila i campi al caricamento
// ────────────────────────────────────────────────────
(function loadSavedCredentials() {
    const saved = JSON.parse(localStorage.getItem('edu-creds') || 'null');
    if (saved && saved.u && saved.p) {
        $('username').value = saved.u;
        $('password').value = saved.p;
        $('remember-me').checked = true;
    }
})();

// ────────────────────────────────────────────────────
// LOGIN
// ────────────────────────────────────────────────────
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

    try {
        const res  = await fetch('/api/login', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ username, password }),
        });
        const data = await res.json();

        if (data.success) {
            // Salva credenziali se remember-me attivo
            if (remember) {
                localStorage.setItem('edu-creds', JSON.stringify({ u: username, p: password }));
            } else {
                localStorage.removeItem('edu-creds');
            }
            $('user-display').textContent      = username;
            $('sb-avatar-initial').textContent = username[0]?.toUpperCase() || 'S';
            switchScreen('sync-screen');
            runSync();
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


// ────────────────────────────────────────────────────
// SYNC / DATA FETCH
// ────────────────────────────────────────────────────
const syncSteps = [
    [15,  'Connessione al server…'],
    [40,  'Recupero dati…'],
    [70,  'Scaricamento registri…'],
    [90,  'Preparazione…'],
    [100, 'Completato!'],
];

async function runSync(showUI = true) {
    const fill   = $('sync-fill');
    const status = $('sync-status');
    let stepIdx  = 0;
    let ticker;

    if (showUI) {
        ticker = setInterval(() => {
            if (stepIdx >= syncSteps.length) { clearInterval(ticker); return; }
            const [pct, txt] = syncSteps[stepIdx++];
            fill.style.width   = pct + '%';
            status.textContent = txt;
        }, 200);
    }

    try {
        const res = await fetch('/api/data');
        if (!res.ok) {
            if (res.status === 401) {
                // Session expired, try auto-login from stored creds
                const saved = JSON.parse(localStorage.getItem('edu-creds') || 'null');
                if (saved && saved.u && saved.p) {
                    const loginRes = await fetch('/api/login', {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({ username: saved.u, password: saved.p }),
                    });
                    const loginData = await loginRes.json();
                    if (loginData.success) return runSync(showUI);
                }
                throw new Error('Unauthorized');
            }
            throw new Error('Errore di rete');
        }
        
        const data = await res.json();
        State.data = data;
        
        // Cache data for next time
        localStorage.setItem('edu-data-cache', JSON.stringify(data));
        localStorage.setItem('edu-data-ts', Date.now());

        if (showUI && ticker) clearInterval(ticker);
        if (showUI) {
            fill.style.width   = '100%';
            status.textContent = 'Completato!';
        }

        populateAll(data);
        initWrappedVisibility();

        if (showUI) {
            setTimeout(() => {
                switchScreen('app-screen');
                navigateTo('dashboard');
            }, 200);
        } else {
            // Background sync completed: re-render charts for the currently visible view
            const activeLink = document.querySelector('.sb-link.is-active, .bn-item.is-active');
            const currentView = activeLink ? activeLink.dataset.view : 'dashboard';
            renderChartIfNeeded(currentView);
        }

    } catch (err) {
        if (showUI && ticker) clearInterval(ticker);
        console.error('Sync error:', err);
        if (err.message === 'Unauthorized') {
            switchScreen('login-screen');
        } else if (showUI) {
            switchScreen('sync-error-screen');
        }
    }
}

// ────────────────────────────────────────────────────
// STARTUP LOGIC
// ────────────────────────────────────────────────────
(function initApp() {
    const cachedData = localStorage.getItem('edu-data-cache');
    const savedCreds = localStorage.getItem('edu-creds');

    if (cachedData) {
        try {
            State.data = JSON.parse(cachedData);
            populateAll(State.data);
            initWrappedVisibility();
            switchScreen('app-screen');
            navigateTo('dashboard');
            
            // Background sync
            console.log('Using cache, starting background sync...');
            runSync(false); 
            return;
        } catch (e) {
            localStorage.removeItem('edu-data-cache');
        }
    }

    // No cache, check if we have creds for auto-login
    if (savedCreds) {
        switchScreen('sync-screen');
        runSync(true);
    } else {
        switchScreen('login-screen');
    }
})();

// ────────────────────────────────────────────────────
// POPULATE ALL DATA
// ────────────────────────────────────────────────────
function populateAll(data) {
    State.data = data;
    updateDynamicTheme();
    if (data.utente) {
        if (data.utente.name) {
            $('user-display').textContent = data.utente.name;
            const init = data.utente.name.charAt(0).toUpperCase();
            $('sb-avatar-initial').textContent = init;
            if ($('tb-avatar-mobile')) $('tb-avatar-mobile').textContent = init;
        }
        if (data.utente.foto) {
            const imgHtml = `<img src="${data.utente.foto}" alt="Profilo">`;
            $('sb-avatar-initial').style.background = 'transparent';
            $('sb-avatar-initial').innerHTML = imgHtml;
            if ($('tb-avatar-mobile')) {
                $('tb-avatar-mobile').style.background = 'transparent';
                $('tb-avatar-mobile').innerHTML = imgHtml;
            }
        }
    }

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
    
    if ($('ai-btn-mobile')) $('ai-btn-mobile').style.display = 'flex';
}

// ── DASHBOARD ──────────────────────────────────────
function populateDashboard(data) {
    const votiValidi = data.voti.filter(v => parseVoto(v.voto) !== null && !v.peso_zero);
    const media = calculateAverage(data.voti);
    const votiNums   = votiValidi.map(v => parseVoto(v.voto));
    const positivi = votiNums.filter(n => n >= 6).length;
    const negativi = votiNums.filter(n => n < 6).length;

    // EVENTO THANOS: Perfettamente bilanciato...
    if (positivi > 0 && positivi === negativi) {
        triggerThanosSnap();
    }
    const assenzeFull = data.assenze.filter(a => classifyAssenza(a) === 'assenza').length;
    const dagiust  = data.assenze.filter(a => !a.giustificata).length;

    // KPI counters with animation
    const mediaEl = $('dash-media');
    animateValue(mediaEl, 0, media, 900);
    animateValue($('dash-negativi'), 0, negativi, 700);
    animateValue($('dash-assenze'), 0, assenzeFull, 700);
    animateValue($('dash-positivi'), 0, positivi, 700);

    $('dash-giustifiche').innerHTML = dagiust > 0
        ? `<span style="color:var(--c-danger)"><i class='fa-solid fa-circle-exclamation'></i> ${dagiust} da giustificare</span>`
        : '';

    // Recent Grades
    const recentVotiEl = $('dash-recent-voti');
    if (recentVotiEl) {
        recentVotiEl.innerHTML = '';
        const recentVoti = [...data.voti].slice(0, 4);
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

    // Agenda panel
    const agendaEl = $('dash-agenda');
    agendaEl.innerHTML = '';
    const items = data.agenda.slice(0, 5);
    if (!items.length) {
        agendaEl.innerHTML = `<li class="ev-item"><div class="ev-body"><div class="ev-title" style="color:var(--c-muted)">Nessun impegno in agenda</div></div></li>`;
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


    renderSubjectBars(data.voti);

    // Filter Chips for Subject Bars
    $$('.chip[data-bars-range]').forEach(chip => {
        chip.addEventListener('click', () => {
            $$('.chip[data-bars-range]').forEach(c => c.classList.remove('active'));
            chip.classList.add('active');
            
            const r = chip.dataset.barsRange; 
            let filtered = data.voti;
            if (r === 'q1') {
                filtered = data.voti.filter(v => {
                    const m = parseDateIT(v.data).getMonth() + 1;
                    return m >= 9 || m === 1;
                });
            } else if (r === 'q2') {
                filtered = data.voti.filter(v => {
                    const m = parseDateIT(v.data).getMonth() + 1;
                    return m >= 2 && m <= 8;
                });
            }
            renderSubjectBars(filtered);
        });
    });
}

function renderSubjectBars(voti) {
    const sbEl = $('subject-bars');
    const mediaTotEl = $('badge-materie-media-tot');
    if (!sbEl) return;
    sbEl.innerHTML = '';
    
    const materieMap = buildMaterieMap(voti);
    const entries = Object.entries(materieMap).sort((a,b) => b[1].media - a[1].media);
    
    // Calcolo Media Totale weighted
    const mediaTot = calculateAverage(voti);

    if (mediaTotEl) {
        mediaTotEl.textContent = `Media: ${mediaTot.toFixed(2)}`;
        mediaTotEl.className = `badge-accent ${votoClass(mediaTot)}`;
        mediaTotEl.style.color = 'white';
        mediaTotEl.style.background = 'var(--c-' + votoClass(mediaTot) + ')';
    }

    if (entries.length === 0) {
        sbEl.innerHTML = `<div style="text-align:center;padding:24px;color:var(--c-muted);font-weight:600">Nessun voto in questo periodo.</div>`;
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
    // Animate bars after paint
    requestAnimationFrame(() => {
        sbEl.querySelectorAll('.sb-fill').forEach(b => { b.style.width = b.dataset.w; });
    });
}

// ── VOTI ───────────────────────────────────────────
function populateVoti(voti) {
    renderVotiTable(voti);

    // Populate materia filter
    const sel = $('filter-materia');
    sel.innerHTML = '<option value="all">Tutte le materie</option>';
    [...new Set(voti.map(v => v.materia))].sort().forEach(m => {
        sel.innerHTML += `<option value="${m}">${m}</option>`;
    });
}

function renderVotiTable(voti) {
    const tbody = $('voti-body');
    tbody.innerHTML = '';
    if (!voti.length) {
        tbody.innerHTML = `<tr><td colspan="5" style="text-align:center;padding:24px;color:var(--c-muted)">Nessun voto registrato.</td></tr>`;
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

// ── AGENDA (grouped by day) ────────────────────────
function populateAgenda(agenda) {
    renderAgenda(agenda, 'all');
    $('filter-tipo-agenda').addEventListener('change', e => renderAgenda(agenda, e.target.value));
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
        cont.innerHTML = `<p style="color:var(--c-muted);padding:20px">Nessun evento trovato.</p>`;
        return;
    }

    // Raggruppa per data
    const byDay = {};
    filtered.forEach(a => {
        const dayKey = a.data || 'Senza data';
        if (!byDay[dayKey]) byDay[dayKey] = [];
        byDay[dayKey].push(a);
    });

    // Ordina le date
    const sortedDays = Object.keys(byDay).sort((a, b) => {
        const pa = parseDateIT(a), pb = parseDateIT(b);
        return pa - pb;
    });

    sortedDays.forEach(day => {
        const items  = byDay[day];
        const dateObj = parseDateIT(day);
        const isValid = !isNaN(dateObj.getTime());
        const dayName = isValid ? dateObj.toLocaleDateString('it-IT', { weekday:'long' }).replace(/^./, c => c.toUpperCase()) : day;
        const dayFull = isValid ? dateObj.toLocaleDateString('it-IT', { day:'numeric', month:'long', year:'numeric' }) : day;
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
                <i class="fa-regular fa-calendar" style="margin-right:6px"></i>${dayName.toUpperCase()}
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
            grid.innerHTML += `
            <div class="ag-card ${cls}" style="${isPast ? 'opacity:.6' : ''}">
                <div class="ag-top">
                    <span class="ag-date"><i class='fa-regular fa-clock' style='margin-right:5px'></i>${a.orario || '—'}</span>
                </div>
                <div class="ag-title">${a.titolo}</div>
                <div class="ag-docente"><i class='fa-solid fa-chalkboard-user'></i>${a.docente || 'ND'}</div>
            </div>`;
        });
    });
}

function parseDateIT(str) {
    if (!str) return new Date(NaN);
    const m = str.match(/(\d{1,2})[\/\-](\d{1,2})(?:[\/\-](\d{2,4}))?/);
    if (m) {
        let d = parseInt(m[1], 10);
        let mo = parseInt(m[2], 10);
        let y = m[3] ? parseInt(m[3], 10) : new Date().getFullYear();
        if (y < 100) y += 2000;
        return new Date(y, mo - 1, d);
    }
    if (str.includes('-')) {
        const parts = str.split('-');
        if (parts.length === 3 && parts[0].length === 4) {
            return new Date(parts[0], parts[1] - 1, parts[2]);
        }
    }
    return new Date(str);
}

// ── COMPITI — FEED MODE ────────────────────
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

    selMateria.addEventListener('change', e => {
        currMat = e.target.value;
        renderTimeline(_allArgomenti, currType, currMat);
    });

    function setActive(active) {
        [btnAll, btnCompiti, btnStudio].forEach(b => b.classList.remove('active'));
        active.classList.add('active');
    }
    btnAll.addEventListener('click',     () => { currType = 'all';     setActive(btnAll);     renderTimeline(_allArgomenti, currType, currMat); });
    btnCompiti.addEventListener('click', () => { currType = 'compiti'; setActive(btnCompiti); renderTimeline(_allArgomenti, currType, currMat); });
    btnStudio.addEventListener('click',  () => { currType = 'studio';  setActive(btnStudio);  renderTimeline(_allArgomenti, currType, currMat); });
}

function renderTimeline(argomenti, filterType, filterMateria = 'all') {
    const tl = $('compiti-timeline');
    tl.innerHTML = '';

    let items = argomenti;
    if (filterType === 'compiti') items = items.filter(a =>  /asseg|compit/i.test(a.tipo));
    if (filterType === 'studio')  items = items.filter(a => !/asseg|compit/i.test(a.tipo));
    if (filterMateria !== 'all')  items = items.filter(a => a.materia === filterMateria);

    if (!items.length) {
        tl.innerHTML = `<div class="card" style="padding:40px; text-align:center; color:var(--c-muted);">
            <i class="fa-solid fa-calendar-xmark" style="font-size:2rem; margin-bottom:12px; display:block; opacity:0.5;"></i>
            Nessun argomento o compito trovato.
        </div>`;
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
        if (isTomorrow && !document.getElementById('tl-today')) block.id = 'tl-tomorrow'; // Fallback per scroll se non c'è oggi

        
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
                <div class="feed-materia">${c.materia}</div>
                <div class="feed-row">
                    <div class="feed-badge">${tipoLabel}</div>
                    <div class="feed-text">${c.contenuto}</div>
                </div>
                ${c.docente ? `<div class="feed-docente"><i class="fa-solid fa-user-tie"></i> ${c.docente}</div>` : ''}
            `;
            cardsContainer.appendChild(item);
        });
    });

    // Se siamo nella view compiti, scrolla ad OGGI dopo il rendering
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

// ── ASSENZE ─────────────────────────────────────────

/* ===================================================
   CALCOLO ORE SCUOLA — Istituto Tecnico 2025/2026
   Lun/Mar/Mer/Ven/Sab = 6h  |  Gio = 8h
   (Questa scuola: Lun–Ven, calcola Sabato se in programma)
   Anno scolastico: 15 Sep 2025 → 10 Jun 2026
   Esclusi: festivi nazionali italiani standard
   =================================================== */

const SCHOOL_START = new Date(2025, 8, 15); // 15 Settembre 2025
const SCHOOL_END   = new Date(2026, 5, 10); // 10 Giugno 2026

// Festivi nazionali fissi (MM-DD) + festivi anno specifico
const FESTIVI_FISSI = new Set([
    '01-01', '01-06', '04-25', '05-01', '06-02',
    '08-15', '11-01', '12-08', '12-25', '12-26',
]);
// Festivi mobili 2025-2026 (Pasqua 5 Apr 2026 → Lunedì Angelo 6 Apr 2026)
const FESTIVI_DATE = new Set([
    '2025-11-02', // Commemorazione defunti (pontes comuni)
    '2025-12-24', '2025-12-27', '2025-12-28', '2025-12-29',
    '2025-12-30', '2025-12-31', '2026-01-02',  // Vacanze Natale
    '2026-03-02', '2026-03-03', '2026-03-04',  // Carnevale (appross.)
    '2026-04-05', '2026-04-06',                // Pasqua + Lunedì
]);

function isFestivo(d) {
    const mmdd = `${String(d.getMonth()+1).padStart(2,'0')}-${String(d.getDate()).padStart(2,'0')}`;
    const yyyymmdd = `${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}-${String(d.getDate()).padStart(2,'0')}`;
    return FESTIVI_FISSI.has(mmdd) || FESTIVI_DATE.has(yyyymmdd);
}

function getOrePer(date) {
    const dow = date.getDay(); // 0=Dom 1=Lun 2=Mar 3=Mer 4=Gio 5=Ven 6=Sab
    if (dow === 0) return 0; // Domenica no scuola
    if (isFestivo(date)) return 0;
    return dow === 4 ? 8 : 6; // Giovedì=8, altri giorni scolastici=6
}

function calcTotaleOreAnno() {
    let tot = 0;
    const cur = new Date(SCHOOL_START);
    while (cur <= SCHOOL_END) {
        tot += getOrePer(cur);
        cur.setDate(cur.getDate() + 1);
    }
    return tot;
}

function classifyAssenza(a) {
    if (!a) return 'assenza';
    const t = String(a.tipo || '').toLowerCase().trim();
    const d = String(a.descrizione || '').toLowerCase().trim();
    const txt = t + " " + d;
    
    // Controlliamo entrate e uscite su tutta la riga (tipo + descrizione)
    if (t === 'r' || txt.includes('ritardo') || txt.includes('entrat')) return 'ritardo';
    if (t === 'u' || txt.includes('uscit') || txt.includes('permess') || txt.includes('anticipata')) return 'uscita';
    if (t === 'a' || txt.includes('assenz') || txt.includes('absent') || txt.includes('giornata') || t === '') return 'assenza';
    
    // Fallback sicuro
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
    
    // Controlla l'orario sia nel tipo ("Entrata in ritardo alle 09:10") che nella descrizione
    const timeDec = parseTimeFromDesc(a.tipo) ?? parseTimeFromDesc(a.descrizione);
    
    if (cat === 'ritardo') {
        if (timeDec !== null) {
            // La giornata inizia alle 8:10
            const startOfDay = 8 + (10 / 60);
            const missed = timeDec - startOfDay;
            if (missed > 0) return Math.round(missed);
        }
        return 0;
    }
    
    if (cat === 'uscita') {
        if (timeDec !== null) {
            // Fine giornata 13:50 (o 15:50 se è Giovedì/8h)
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
    const totAnno   = calcTotaleOreAnno();

    // Classificazione
    let nAssenze = 0, nRitardi = 0, nUscite = 0, nOk = 0, nNg = 0;
    let oreAssenze = 0, oreRitardi = 0, oreUscite = 0, oreTotMancate = 0;

    assenze.forEach(a => {
        const cat = classifyAssenza(a);
        const ore = calcOreAssenza(a);
        oreTotMancate += ore;

        if (cat === 'assenza') { nAssenze++; oreAssenze += ore; }
        else if (cat === 'ritardo') { nRitardi++; oreRitardi += ore; }
        else if (cat === 'uscita')  { nUscite++;  oreUscite += ore; }

        if (a.giustificata) nOk++;
        else nNg++;
    });

    const pct       = totAnno > 0 ? (oreTotMancate / totAnno) * 100 : 0;
    const pctStr    = pct.toFixed(1);
    const oreRimaste = Math.max(0, totAnno * (SOGLIA_PCT / 100) - oreTotMancate);

    // ── Barra rischio ────────────────────────────────────
    const badge   = $('arc-pct-badge');
    const barFill = $('arc-bar-fill');

    // La barra rappresenta l'intera frazione dell'anno (0-100%).
    // Con la soglia CSS posta al 25%, dobbiamo solo passare la percentuale assoluta.
    const barPct = Math.min(pct, 100);

    setTimeout(() => {
        barFill.style.width = barPct + '%';
    }, 300);

    badge.textContent = pctStr + '%';
    badge.className   = 'arc-pct-badge';
    barFill.className = 'arc-bar-fill';

    if (pct >= SOGLIA_PCT) {
        badge.classList.add('pct-danger');
        barFill.classList.add('bar-danger');
    } else if (pct >= SOGLIA_PCT * 0.7) {
        badge.classList.add('pct-warn');
        barFill.classList.add('bar-warn');
    }

    $('arc-legend-hours').textContent  = `${oreTotMancate}h mancate`;
    $('arc-legend-total').textContent  = `su ${totAnno}h totali anno scolastico`;
    const leftEl = $('arc-legend-left');
    if (pct >= SOGLIA_PCT) {
        leftEl.innerHTML = `<span style="color:var(--c-danger);font-weight:700"><i class="fa-solid fa-skull-crossbones"></i> Soglia SUPERATA di ${(oreTotMancate - totAnno*SOGLIA_PCT/100).toFixed(0)}h</span>`;
    } else {
        leftEl.innerHTML = `<span style="color:var(--c-ok);font-weight:700"><i class="fa-solid fa-shield-halved"></i> Margine: ancora ${oreRimaste.toFixed(0)}h prima del 25%</span>`;
    }

    // ── KPI Cards ────────────────────────────────────────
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

    // ── Tabella ──────────────────────────────────────────
    const giorniIT = ['Domenica','Lunedì','Martedì','Mercoledì','Giovedì','Venerdì','Sabato'];

    function renderAssenzeTable(list) {
        const tbody = $('assenze-body');
        tbody.style.opacity = '0';
        tbody.style.transition = 'opacity .25s';
        setTimeout(() => {
            tbody.innerHTML = '';
            if (!list.length) {
                tbody.innerHTML = `<tr><td colspan="6" style="text-align:center;padding:24px;color:var(--c-muted)">Nessun risultato.</td></tr>`;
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

    // Filtro tipo
    $('filter-tipo-assenze').addEventListener('change', e => {
        const v = e.target.value;
        if (v === 'all') return renderAssenzeTable(assenze);
        renderAssenzeTable(assenze.filter(a => classifyAssenza(a) === v));
    });
}


// ── NOTE ────────────────────────────────────────────
function populateNote(note) {
    const cont = $('note-body');
    cont.innerHTML = '';
    if (!note || !note.length) {
        cont.innerHTML = `
        <div class="note-card" style="border-left-color:var(--c-ok);border-color:var(--c-ok-l)">
            <i class='fa-solid fa-face-smile' style="color:var(--c-ok)"></i>
            <div><div class="note-head" style="color:var(--c-ok)">Nessuna nota disciplinare</div>
            <div class="note-text" style="font-style:normal">Condotta esemplare, nessuna annotazione nel registro.</div></div>
        </div>`;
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

// ── NOTIZIE ─────────────────────────────────────────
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
        cont.innerHTML = `
        <div class="note-card" style="border-left-color:var(--c-muted);border-color:var(--c-surface-3)">
            <i class='fa-solid fa-inbox' style="color:var(--c-muted)"></i>
            <div>
                <div class="note-head" style="color:var(--c-muted)">Nessuna notizia</div>
                <div class="note-text" style="font-style:normal">Non hai messaggi o comunicazioni in arrivo.</div>
            </div>
        </div>`;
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
    
    fetch('/api/notizia/' + id)
        .then(r => r.json())
        .then(data => {
            if(btn) { btn.style.pointerEvents = 'auto'; btn.style.opacity = '1'; }
            if (data.error) return alert("Errore lettura notizia: " + data.error);
            promptModalNotizia(data);
        })
        .catch(e => {
            if(btn) { btn.style.pointerEvents = 'auto'; btn.style.opacity = '1'; }
            alert("Errore di rete");
        });
}

function promptModalNotizia(data) {
    let overlay = document.getElementById('notizia-overlay');
    if (!overlay) {
        overlay = document.createElement('div');
        overlay.id = 'notizia-overlay';
        overlay.style.cssText = "position:fixed;inset:0;background:rgba(0,0,0,0.6);backdrop-filter:blur(10px);z-index:9000;display:flex;align-items:center;justify-content:center;padding:20px;";
        document.body.appendChild(overlay);
    }
    
    let btnHtml = '';
    if (data.allegati && data.allegati.length > 0) {
        data.allegati.forEach(a => {
            btnHtml += `<a href="${a.url}" target="_blank" class="btn-pill" style="margin-top:15px; margin-right:10px; background:var(--c-primary); color:#fff; display:inline-flex; align-items:center; gap:8px"><i class="fa-solid fa-download"></i> Scarica ${a.nome}</a>`;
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
            
            <div style="font-size:1.05rem; line-height:1.6; color:var(--c-text); border-top: 1px dashed var(--c-border); padding-top:20px; word-break:break-word;">
                ${data.html || 'Nessun contenuto rintracciabile.'}
            </div>
            
            ${btnHtml ? `<div style="margin-top:30px; border-top:1px solid var(--c-border); padding-top:20px; display:flex; flex-wrap:wrap;">${btnHtml}</div>` : ''}
        </div>
    `;
    overlay.style.display = 'flex';
}

// ── UTILITY: Medie per Materia ──────────────────────
function buildMaterieMap(voti) {
    const map = {};
    // Raggruppa i voti per materia
    voti.forEach(v => {
        const n = parseVoto(v.voto);
        if (n === null || v.peso_zero) return;
        if (!map[v.materia]) map[v.materia] = { voti: [] };
        map[v.materia].voti.push(v);
    });
    
    // Calcola la media pesata per ogni materia
    Object.keys(map).forEach(materia => {
        const data = map[materia];
        data.media = calculateAverage(data.voti);
        data.count = data.voti.length;
    });
    
    return map;
}

// ─────────────────────────────────────────────────────
// CHARTS (Chart.js 4)
// ─────────────────────────────────────────────────────
Chart.defaults.font.family = "'Inter', system-ui, sans-serif";
Chart.defaults.animation   = { duration: 1000, easing: 'easeOutQuart' };

function isDark() { return document.documentElement.getAttribute('data-theme') !== 'light'; }
function gridColor() { return isDark() ? 'rgba(255,255,255,0.06)' : 'rgba(0,0,0,0.05)'; }

function renderChartIfNeeded(view, retryCount = 0) {
    if (!State.data) return;

    if (view === 'dashboard') {
        const viewEl = $('view-dashboard');
        const canvas = $('dashChart');
        const isVisible = viewEl && viewEl.classList.contains('is-active') && 
                          canvas && canvas.parentElement && canvas.parentElement.offsetParent && 
                          canvas.parentElement.clientWidth > 0;
        
        if (!isVisible) {
            if (retryCount < 15 && viewEl && viewEl.classList.contains('is-active')) {
                setTimeout(() => renderChartIfNeeded(view, retryCount + 1), 50);
            }
            return;
        }
        renderDashChart();
        renderSparkChart();
    }
    else if (view === 'voti') {
        const viewEl = $('view-voti');
        const canvas = $('materieChart');
        const isVisible = viewEl && viewEl.classList.contains('is-active') && 
                          canvas && canvas.parentElement && canvas.parentElement.offsetParent && 
                          canvas.parentElement.clientWidth > 0;
        
        if (!isVisible) {
            if (retryCount < 15 && viewEl && viewEl.classList.contains('is-active')) {
                setTimeout(() => renderChartIfNeeded(view, retryCount + 1), 50);
            }
            return;
        }
        renderMedieChart();
        renderRadarChart();
    }
    else if (view === 'monitoraggio') {
        const viewEl = $('view-monitoraggio');
        const canvas = $('monitAndamentoChart');
        const isVisible = viewEl && viewEl.classList.contains('is-active') && 
                          canvas && canvas.parentElement && canvas.parentElement.offsetParent && 
                          canvas.parentElement.clientWidth > 0;
        
        if (!isVisible) {
            if (retryCount < 15 && viewEl && viewEl.classList.contains('is-active')) {
                setTimeout(() => renderChartIfNeeded(view, retryCount + 1), 50);
            }
            return;
        }
        _monitAndamento();
        _monitDist();
    }
}

function renderDashChart() {
    if (!State.data?.voti) return;

    let canvas = $('dashChart');
    if (!canvas) return;
    const innerWrap = canvas.parentElement;
    if (!innerWrap || !innerWrap.offsetParent || innerWrap.clientWidth === 0) return; // Non renderizzare se il tab è nascosto o non pronto

    if (State.charts.dash) { State.charts.dash.destroy(); State.charts.dash = null; }

    const newCanvas = document.createElement('canvas');
    newCanvas.id = 'dashChart';
    innerWrap.replaceChild(newCanvas, canvas);
    canvas = newCanvas;

    const votiValidi = [...State.data.voti]
        .filter(v => parseVoto(v.voto) !== null && !v.peso_zero)
        .sort((a,b) => parseDateIT(a.data) - parseDateIT(b.data));

    const r = State.dashRange || 'all';
    let slice = votiValidi;
    if (r === 'q1') {
        slice = votiValidi.filter(v => {
            const m = parseDateIT(v.data).getMonth() + 1;
            return m >= 9 || m === 1;
        });
    } else if (r === 'q2') {
        slice = votiValidi.filter(v => {
            const m = parseDateIT(v.data).getMonth() + 1;
            return m >= 2 && m <= 8;
        });
    }

    if (innerWrap && innerWrap.classList.contains('chart-scroll-inner')) {
        let parentW = innerWrap.parentElement.clientWidth;
        if (parentW === 0) parentW = window.innerWidth - 64; // SPA safe fallback
        const itemsToWidth = Math.max(slice.length, 3); // Assure at least some width
        const minWidth = Math.max(parentW, itemsToWidth * 56);
        innerWrap.style.minWidth = minWidth + 'px';
        canvas.style.minWidth = ''; 
    }

    const ctx = canvas.getContext('2d');
    const grad = ctx.createLinearGradient(0, 0, 0, 260);
    grad.addColorStop(0, 'rgba(37,99,235,.35)');
    grad.addColorStop(1, 'rgba(37,99,235,.0)');

    let labels = slice.map(v => formatDate(v.data));
    let dataNums = slice.map(v => parseVoto(v.voto));
    if (slice.length === 0) {
        labels = ['Nessun voto nel periodo'];
        dataNums = [null];
    }
    
    State.charts.dash = new Chart(ctx, {
        type: 'line',
        data: {
            labels,
            datasets: [{
                data: dataNums, fill: true,
                backgroundColor: grad, borderColor: '#2563eb',
                borderWidth: 2.5, tension: .4, pointRadius: 4,
                pointBackgroundColor: '#fff', pointBorderColor: '#2563eb',
                pointHoverRadius: 7
            }]
        },
        options: {
            responsive: true, maintainAspectRatio: false,
            plugins: { 
                legend:{ display:false }, 
                tooltip:{ 
                    padding:12, cornerRadius:10,
                    callbacks: {
                        title: (ctx) => {
                            const i = ctx[0].dataIndex;
                            return slice[i].materia + ' - ' + formatDate(slice[i].data);
                        }
                    }
                } 
            },
            scales: {
                y: { 
                    min:2, max:10, 
                    grid:{ color: gridColor() }, 
                    border:{ dash:[4,4] }, 
                    ticks: { color: '#8b8b9e', font: { size: 10 } } 
                },
                x: { 
                    grid:{ display:false }, 
                    ticks:{ 
                        color: '#8b8b9e',
                        font: { size: 10, weight: '700' },
                        autoSkip: false,
                        maxRotation: 0,
                        padding: 12
                    } 
                }
            }
        }
    });
}

function renderSparkChart() {
    if (!State.data?.voti) return;

    let canvas = $('sparkMedia');
    if (!canvas) return;
    if (!canvas.parentElement || !canvas.parentElement.offsetParent || canvas.parentElement.clientWidth === 0) return;

    if (State.charts.spark) { State.charts.spark.destroy(); State.charts.spark = null; }

    const parent = canvas.parentElement;
    const newCanvas = document.createElement('canvas');
    newCanvas.id = 'sparkMedia';
    parent.replaceChild(newCanvas, canvas);
    canvas = newCanvas;

    const validi = [...State.data.voti]
        .filter(v => parseVoto(v.voto) !== null && !v.peso_zero)
        .sort((a,b) => parseDateIT(a.data) - parseDateIT(b.data));
    const nums = validi.map(v => parseVoto(v.voto)).slice(-8);
    
    if (!nums.length) return;
    const ctx = canvas.getContext('2d');
    State.charts.spark = new Chart(ctx, {
        type: 'line',
        data: {
            labels: nums.map((_,i) => i),
            datasets: [{ data: nums, borderColor:'rgba(37,99,235,.6)', borderWidth:2, pointRadius:0, tension:.4 }]
        },
        options: { responsive:true, maintainAspectRatio:false, animation:false,
            plugins:{legend:{display:false}}, scales:{x:{display:false},y:{display:false}} }
    });
}

function renderMedieChart() {
    let canvas = $('materieChart');
    if (!canvas) return;
    const innerWrap = canvas.parentElement;
    if (!innerWrap || !innerWrap.offsetParent || innerWrap.clientWidth === 0) return;

    const map = buildMaterieMap(State.data.voti);
    const entries = Object.entries(map).sort((a,b) => a[0].localeCompare(b[0]));
    const labels  = entries.map(([k]) => truncate(k, 12));
    const medie   = entries.map(([,v]) => v.media.toFixed(2));
    const colors  = entries.map(([,v]) => v.media >= 6 ? '#2563eb' : '#ef4444');

    if (State.charts.medie) { 
        State.charts.medie.destroy(); 
        State.charts.medie = null;
    }
    const newCanvas = document.createElement('canvas');
    newCanvas.id = 'materieChart';
    innerWrap.replaceChild(newCanvas, canvas);
    canvas = newCanvas;

    if (innerWrap && innerWrap.classList.contains('chart-scroll-inner')) {
        let pWidth = innerWrap.parentElement.clientWidth;
        if (pWidth === 0) pWidth = window.innerWidth - 64;
        const itemsToWidth = Math.max(labels.length, 3);
        const minWidth = Math.max(pWidth, itemsToWidth * 60);
        innerWrap.style.minWidth = minWidth + 'px';
        canvas.style.minWidth = '';
    }
    const ctx = canvas.getContext('2d');
    State.charts.medie = new Chart(ctx, {
        type: 'bar',
        data: { labels, datasets:[{ data: medie, backgroundColor: colors, borderRadius:8, barPercentage:.65 }] },
        options: {
            responsive:true, maintainAspectRatio:false,
            plugins: { legend:{display:false}, tooltip:{ padding:10, cornerRadius:10 } },
            scales: {
                y: { min:0, max:10, grid:{ color: gridColor() }, border:{ dash:[4,4] }, ticks: { color: '#8b8b9e', font: { size: 11 } } },
                x: { 
                    grid:{ display:false },
                    ticks: { 
                        color: '#8b8b9e', 
                        font: { size: 9 }, 
                        maxRotation: 0, 
                        autoSkip: true,
                        maxTicksLimit: window.innerWidth < 480 ? 6 : 12 
                    }
                }
            }
        }
    });
}

function renderRadarChart() {
    let canvas = $('radarChart');
    if (!canvas) return;
    const parent = canvas.parentElement;
    if (!parent || !parent.offsetParent || parent.clientWidth === 0) return;

    const map = buildMaterieMap(State.data.voti);
    const entries = Object.entries(map).slice(0, 8); // max 8 assi
    if (entries.length < 2) return;
    const labels = entries.map(([k]) => truncate(k, 12));
    const medie  = entries.map(([,v]) => v.media);

    if (State.charts.radar) {
        State.charts.radar.destroy();
        State.charts.radar = null;
    }
    const newCanvas = document.createElement('canvas');
    newCanvas.id = 'radarChart';
    parent.replaceChild(newCanvas, canvas);
    canvas = newCanvas;

    const ctx = canvas.getContext('2d');
    State.charts.radar = new Chart(ctx, {
        type: 'radar',
        data: {
            labels,
            datasets: [{
                data: medie, fill: true,
                backgroundColor: 'rgba(37,99,235,.2)',
                borderColor: '#2563eb', pointBackgroundColor: '#2563eb',
                borderWidth: 2, pointRadius: 4
            }]
        },
        options: {
            responsive:true, maintainAspectRatio:false,
            plugins: { legend:{display:false} },
            scales: { 
                r: { 
                    min: 0, max: 10, 
                    grid: { color: gridColor() }, 
                    angleLines: { color: gridColor() },
                    pointLabels: { color: '#8b8b9e', font: { size: 10 } },
                    ticks: { backdropColor: 'transparent', color: '#8b8b9e', font: { size: 10 } }
                } 
            }
        }
    });
}

// ─────────────────────────────────────────────────────
// FILTERS & SEARCH
// ─────────────────────────────────────────────────────
$('filter-materia').addEventListener('change', e => {
    const val = e.target.value;
    $$('#voti-body tr').forEach(r => {
        r.style.display = (val === 'all' || r.dataset.materia === val) ? '' : 'none';
    });
    // Re-render charts after layout reflow from filtering rows
    setTimeout(() => {
        renderMedieChart();
        renderRadarChart();
    }, 100);
});

$('sort-voti').addEventListener('click', function() {
    if (!State.sortDir || State.sortDir === 'date-desc') {
        State.sortDir = 'voto-asc';
        this.innerHTML = '<i class="fa-solid fa-arrow-up-1-9"></i> Crescente';
    } else if (State.sortDir === 'voto-asc') {
        State.sortDir = 'voto-desc';
        this.innerHTML = '<i class="fa-solid fa-arrow-down-9-1"></i> Decrescente';
    } else {
        State.sortDir = 'date-desc';
        this.innerHTML = '<i class="fa-solid fa-calendar-days"></i> Per Data';
    }

    const sorted = [...State.data.voti].sort((a,b) => {
        if (State.sortDir === 'voto-desc') {
            return (parseVoto(b.voto) || 0) - (parseVoto(a.voto) || 0);
        } else if (State.sortDir === 'voto-asc') {
            return (parseVoto(a.voto) || 0) - (parseVoto(b.voto) || 0);
        }
        return 0; // Mantieni ordine originale per 'date-desc' (già in ordine dal backend)
    });
    
    const tbody = $('voti-body');
    tbody.style.opacity = '0';
    tbody.style.transition = 'opacity .25s';
    setTimeout(() => { 
        renderVotiTable(sorted); 
        tbody.style.opacity = '1'; 
        $('filter-materia').value = 'all';
        // Re-render charts after table reflow
        renderMedieChart();
        renderRadarChart();
    }, 250);
});

// ────────────────────────────────────────────────────
// ORARIO
// ────────────────────────────────────────────────────
let allOrario = [];
function populateOrario(orarioData) {
    if (!orarioData || !Array.isArray(orarioData)) return;
    
    const dayOrder = { 'Lunedì': 1, 'Martedì': 2, 'Mercoledì': 3, 'Giovedì': 4, 'Venerdì': 5, 'Sabato': 6, 'Domenica': 7 };
    const unique = [];
    const seenSlots = new Set();
    
    // Analizziamo partendo dalla fine per assicurarci di prendere l'orario definitivo (più recente) e non quello provvisorio.
    const reversed = [...orarioData].sort((a, b) => b.data_inizio - a.data_inizio);
    
    for (const item of reversed) {
        if (!item.giorno_tradotto || item.giorno_tradotto === 'Sabato') continue;
        
        // Rimuoviamo il blocco orario errato 08:15-09:10 (usiamo : come nello screenshot)
        const tStart = item.ora_inizio_tradotta || '';
        const tEnd = item.ora_fine_tradotta || '';
        if (tStart.includes('8:15') && tEnd.includes('9:10')) continue;

        const key = item.giorno_tradotto + '_' + item.ora_inizio_tradotta;
        if (!seenSlots.has(key)) {
            seenSlots.add(key);
            unique.push(item);
        }
    }
    
    // Ordiniamo per giorno e poi per ora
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
        container.innerHTML = '<div style="color:var(--c-muted); padding:20px;">Nessun orario trovato.</div>';
        return;
    }
    
    let lastDay = '';
    
    allOrario.forEach(item => {
        if (!item.giorno_tradotto) return;
        const giorno = item.giorno_tradotto;
        
        if (filterGiorno !== 'all' && giorno !== filterGiorno) return;
        
        // Header del giorno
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
        container.innerHTML = '<div style="color:var(--c-muted); padding:20px;">Nessuna materia per il filtro selezionato.</div>';
    }
}

$(`filter-giorno-orario`).addEventListener('change', renderOrario);

// ────────────────────────────────────────────────────
// CORSI
// ────────────────────────────────────────────────────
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
        container.innerHTML = '<div style="color:var(--c-muted); padding:20px;">Nessun corso trovato.</div>';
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
        container.innerHTML = '<div style="color:var(--c-muted); padding:20px;">Nessun corso soddisfa il filtro.</div>';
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
            // Aggiorna lo stato localmente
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

// Ricerca globale
$('global-search').addEventListener('input', function() {
    const q = this.value.toLowerCase().trim();
    $('clear-search').hidden = !q;

    // Cerca nella tabella voti(se è visibile)
    $$('#voti-body tr').forEach(r => {
        r.style.display = !q || r.textContent.toLowerCase().includes(q) ? '' : 'none';
    });

    // Cerca nell'agenda
    $$('#agenda-container .ag-card').forEach(c => {
        c.style.display = !q || c.textContent.toLowerCase().includes(q) ? '' : 'none';
    });
    
    // Cerca nell'orario
    $$('#orario-container .orario-card').forEach(c => {
        c.style.display = !q || c.textContent.toLowerCase().includes(q) ? '' : 'none';
    });
    
    // Cerca nei corsi
    $$('#corsi-container .corso-card').forEach(c => {
        c.style.display = !q || c.textContent.toLowerCase().includes(q) ? '' : 'none';
    });

    // Cerca nei compiti
    $$('#compiti-timeline .tl-card').forEach(c => {
        c.style.display = !q || c.textContent.toLowerCase().includes(q) ? '' : 'none';
    });
    // Nascondi i giorni vuoti nei compiti
    $$('#compiti-timeline .tl-day-block').forEach(b => {
        const visibleCards = Array.from(b.querySelectorAll('.tl-card')).filter(c => c.style.display !== 'none');
        b.style.display = (!q || visibleCards.length) ? '' : 'none';
    });

    // Cerca nelle assenze
    $$('#assenze-body tr').forEach(r => {
        r.style.display = !q || r.textContent.toLowerCase().includes(q) ? '' : 'none';
    });

    // Cerca nelle note
    $$('#note-body .note-card').forEach(c => {
        c.style.display = !q || c.textContent.toLowerCase().includes(q) ? '' : 'none';
    });

    // Cerca nei prossimi impegni (dashboard)
    $$('#dash-agenda li.ev-item').forEach(li => {
        li.style.display = !q || li.textContent.toLowerCase().includes(q) ? '' : 'none';
    });
});

$('clear-search').addEventListener('click', () => {
    $('global-search').value = '';
    $('global-search').dispatchEvent(new Event('input'));
    $('clear-search').hidden = true;
});

// ────────────────────────────────────────────────────
// AI INSIGHTS
// ────────────────────────────────────────────────────
const aiPanel = $('ai-insights-panel');
const aiOverlay = $('ai-ins-overlay');
const aiClose = $('ai-ins-close');

const openAiPanel = () => {
    aiPanel.classList.add('active');
    aiOverlay.classList.add('active');
    if (!$('ai-motivazione').textContent || $('ai-motivazione').textContent === '...') {
        fetchAiInsights();
    }
};

const closeAiPanel = () => {
    aiPanel.classList.remove('active');
    aiOverlay.classList.remove('active');
};

const aiBtnMain = $('ai-btn-mobile');
if (aiBtnMain) aiBtnMain.addEventListener('click', openAiPanel);

const aiFabAlternative = $('ai-fab');
if (aiFabAlternative) aiFabAlternative.addEventListener('click', openAiPanel);

if(aiClose) aiClose.addEventListener('click', closeAiPanel);
if(aiOverlay) aiOverlay.addEventListener('click', closeAiPanel);
$('ai-ins-retry').addEventListener('click', fetchAiInsights);
$('ai-ins-refresh').addEventListener('click', fetchAiInsights);

async function fetchAiInsights() {
    $('ai-ins-content').style.display = 'none';
    $('ai-ins-error').style.display = 'none';
    $('ai-ins-loader').style.display = 'flex';
    
    // Per limitare i token (evitando errore 503), passiamo solo un riassunto condensato
    const context = {
        nome: (State.data && State.data.utente) ? State.data.utente.name : 'Studente',
        voti: (State.data && State.data.voti) ? State.data.voti.slice(0, 15).map(v => `${v.materia}:${v.voto}`).join(',') : '',
        agenda: (State.data && State.data.agenda) ? State.data.agenda.slice(0, 5).map(a => `${a.data}:${a.titolo}`).join('|') : '',
        argomenti: (State.data && State.data.argomenti) ? State.data.argomenti.slice(0, 5).map(a => `${a.data}:${a.materia}`).join('|') : '',
        oggi: new Date().toLocaleDateString('it-IT')
    };
    
    try {
        const res = await fetch('/api/insights', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ context: context })
        });
        const data = await res.json();
        
        if (data.success && data.insights) {
            renderAiInsights(data.insights);
            $('ai-ins-loader').style.display = 'none';
            $('ai-ins-content').style.display = 'flex';
        } else {
            throw new Error(data.error || "Formato invalido.");
        }
    } catch (err) {
        console.error(err);
        $('ai-ins-loader').style.display = 'none';
        $('ai-ins-error').style.display = 'block';
        $('ai-ins-error-text').textContent = err.message || "Errore di connessione a EduTrack AI.";
    }
}

function renderAiInsights(insights) {
    $('ai-motivazione').textContent = insights.motivazione || "Continua così, ogni passo è una vittoria!";
    
    // Priorita
    const ulPriorita = $('ai-priorita');
    ulPriorita.innerHTML = '';
    if (insights.priorita && insights.priorita.length) {
        insights.priorita.forEach(p => {
            const li = document.createElement('li');
            li.innerHTML = p;
            ulPriorita.appendChild(li);
        });
    } else {
        ulPriorita.innerHTML = '<li>Nessuna priorità urgente al momento!</li>';
    }

    // Focus
    const ulFocus = $('ai-focus');
    ulFocus.innerHTML = '';
    if (insights.focus_materie && insights.focus_materie.length) {
        insights.focus_materie.forEach(f => {
            const li = document.createElement('li');
            li.innerHTML = f;
            ulFocus.appendChild(li);
        });
    } else {
        ulFocus.innerHTML = '<li>Nessun punto critico rilevato.</li>';
    }

    // Consiglio
    $('ai-consiglio').textContent = insights.consiglio_studio || "Mantieni una routine logica e organizzata.";
}

// ────────────────────────────────────────────────────
// ────────────────────────────────────────────────────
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
        // Randomly change colors
        const r = () => Math.floor(Math.random() * 256);
        document.documentElement.style.setProperty('--c-primary', `rgb(${r()}, ${r()}, ${r()})`);
        document.documentElement.style.setProperty('--c-bg', `rgb(${r()}, ${r()}, ${r()})`);
        document.documentElement.style.setProperty('--c-surface', `rgb(${r()}, ${r()}, ${r()})`);
        
        // Randomly change numbers and text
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

        // Randomly move the AI FAB
        const fab = $('ai-fab');
        if (fab) {
            fab.style.transform = `translate(${Math.random() * 100 - 50}px, ${Math.random() * 100 - 50}px) rotate(${Math.random() * 360}deg)`;
        }
    }, 150);
}

function stopMarcoChaos() {
    clearInterval(marcoInterval);
    marcoInterval = null;
    
    // Reset styles
    document.documentElement.style.removeProperty('--c-primary');
    document.documentElement.style.removeProperty('--c-bg');
    document.documentElement.style.removeProperty('--c-surface');
    
    // Re-populate data to fix text content
    if (State.data) populateAll(State.data);
    
    // Reset FAB
    const fab = $('ai-fab');
    if (fab) fab.style.transform = '';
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
}

setupChartListeners();

// Re-render charts when the user returns to the tab (fixes blank charts after tab suspend)
document.addEventListener('visibilitychange', () => {
    if (document.visibilityState === 'visible' && State.data) {
        const activeLink = document.querySelector('.sb-link.is-active, .bn-item.is-active');
        const currentView = activeLink ? activeLink.dataset.view : 'dashboard';
        renderChartIfNeeded(currentView);
    }
});

// Re-render charts on window resize after layout settles
window.addEventListener('resize', () => {
    if (State.data) {
        const activeLink = document.querySelector('.sb-link.is-active, .bn-item.is-active');
        const currentView = activeLink ? activeLink.dataset.view : 'dashboard';
        clearTimeout(window.resizeChartTimeout);
        window.resizeChartTimeout = setTimeout(() => {
            renderChartIfNeeded(currentView);
        }, 150);
    }
});

// ────────────────────────────────────────────────────
// EDUTRACK WRAPPED — SPOTIFY STYLE
// ────────────────────────────────────────────────────
let recapInterval;
let currentSlide = 0;
const TOTAL_SLIDES = 10;
const SLIDE_DURATION = 5000; // ms per slide (auto-advance)
let _recapLeaderboardData = null; // cache dati classifica

// ── Wrapped Season Logic ──
const WRAPPED_SEASON = { startMonth: 6, startDay: 1, endMonth: 7, endDay: 31 };

function isWrappedSeason() {
    // 🔑 TRUCCO: sessionStorage flag attivato con 5 click sul logo
    if (sessionStorage.getItem('wrapped_preview') === '1') return true;
    // 🔑 TRUCCO: URL param ?wrapped (es. http://localhost:5000/?wrapped)
    if (new URLSearchParams(location.search).has('wrapped')) return true;

    const now = new Date();
    const m = now.getMonth() + 1; // 1-indexed
    const d = now.getDate();
    const { startMonth: sm, startDay: sd, endMonth: em, endDay: ed } = WRAPPED_SEASON;

    const afterStart = m > sm || (m === sm && d >= sd);
    const beforeEnd  = m < em || (m === em && d <= ed);
    return afterStart && beforeEnd;
}

function _daysUntilWrapped() {
    const now = new Date();
    const target = new Date(now.getFullYear(), WRAPPED_SEASON.startMonth - 1, WRAPPED_SEASON.startDay);
    if (target <= now) return 0;
    return Math.ceil((target - now) / 86400000);
}

function initWrappedVisibility() {
    const season = isWrappedSeason();

    // Elementi entry point del Wrapped
    const banner   = document.getElementById('wrapped-banner');
    const topbarBtn = document.getElementById('recap-btn-mobile');
    const sidebarLink = document.querySelector('.sb-link-wrapped');

    if (season) {
        // Mostra tutti gli entry point
        if (banner)     banner.style.display = '';
        if (topbarBtn)  topbarBtn.style.display = 'flex';
        if (sidebarLink) sidebarLink.style.display = '';
    } else {
        // Nascondi topbar e sidebar
        if (topbarBtn)   topbarBtn.style.display = 'none';
        if (sidebarLink) sidebarLink.style.display = 'none';

        // Banner: mostra coming soon al posto del wrapped
        if (banner) {
            const days = _daysUntilWrapped();
            const titleEl = banner.querySelector('.wrapped-banner-title');
            const subEl   = banner.querySelector('.wrapped-banner-sub');
            const ctaEl   = banner.querySelector('.wrapped-banner-cta');
            if (titleEl) titleEl.textContent = 'Anno Wrapped in arrivo…';
            if (subEl)   subEl.textContent = days > 0
                ? `Disponibile tra ${days} giorn${days === 1 ? 'o' : 'i'} — il 1° giugno il tuo anno prenderà vita!`
                : 'Disponibile dal 1° giugno!';
            if (ctaEl)   ctaEl.innerHTML = '<i class="fa-solid fa-clock"></i> Prossimamente';
            // Disabilita il click
            banner.style.cursor = 'default';
            banner.onclick = null;
        }
    }

    // 🥚 EASTER EGG: 5 click rapidi sul logo sidebar → preview mode
    const brand = document.getElementById('sb-brand');
    if (brand) {
        let clickCount = 0, clickTimer = null;
        brand.addEventListener('click', () => {
            clickCount++;
            clearTimeout(clickTimer);
            clickTimer = setTimeout(() => { clickCount = 0; }, 1500);
            if (clickCount >= 5) {
                clickCount = 0;
                clearTimeout(clickTimer);
                const active = sessionStorage.getItem('wrapped_preview') === '1';
                if (active) {
                    sessionStorage.removeItem('wrapped_preview');
                    showToast('🔒 Wrapped preview disattivata');
                } else {
                    sessionStorage.setItem('wrapped_preview', '1');
                    showToast('🎬 Wrapped preview attivata!');
                }
                setTimeout(() => location.reload(), 800);
            }
        });
    }
}


// ── Frasi dinamiche ──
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

// ── Count-up animation ──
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

// ── Confetti ──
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

// ── Populate ranking slide ──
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

// ── Main init — mostra prima il modale consenso classifica ──
async function initRecap() {
    if (!State.data) { alert('Sincronizza prima i dati!'); return; }

    // 1) Controlla prima la cache locale (veloce)
    const localPref = localStorage.getItem('lb_consent');

    // 2) Consulta sempre il server — è la fonte di verità cross-device
    let serverPref = null;
    try {
        const res = await fetch('/api/leaderboard/consent');
        if (res.ok) {
            const json = await res.json();
            serverPref = json.consent; // 'yes' | 'no' | null
        }
    } catch { /* offline: usa cache locale */ }

    // 3) Sincronizza localStorage dalla risposta server
    const pref = serverPref ?? localPref;
    if (pref) localStorage.setItem('lb_consent', pref);

    if (pref === 'yes') {
        _submitLeaderboard(() => startRecapAfterConsent());
    } else if (pref === 'no') {
        startRecapAfterConsent();
    } else {
        // Prima volta assoluta: mostra modale
        const overlay = document.getElementById('lb-consent-overlay');
        if (overlay) overlay.classList.add('active');
    }
}

// Helper: salva consenso sia su server che in localStorage
function _saveConsent(value) {
    localStorage.setItem('lb_consent', value);
    fetch('/api/leaderboard/consent', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ consent: value })
    }).catch(() => {});
}


// Avvia il wrapped vero e proprio (dopo consenso risolto)
function startRecapAfterConsent() {
    const d = State.data;
    const voti = d.voti || [];
    const assenze = d.assenze || [];
    const note = d.note || [];
    const argomenti = d.argomenti || [];

    // ── Calcola statistiche voti ──
    let totalVoti = 0, positivi = 0, negativi = 0, maxVoto = 0, minVoto = 10;
    let materieMap = {}; // { materia: { sum, count } }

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

    // Media globale
    const allVals = Object.values(materieMap);
    const mediaGlob = allVals.length
        ? allVals.reduce((acc, m) => acc + m.sum / m.count, 0) / allVals.length
        : 0;

    // Migliore e peggiore materia (escluse Ed. Fisica e Civica)
    const MATERIE_ESCLUSE = ['educazione fisica', 'ed. fisica', 'ed.fisica', 'scienze motorie', 'civica', 'ed. civica', 'educazione civica', 'cittadinanza'];
    const isEsclusa = (nome) => MATERIE_ESCLUSE.some(ex => nome.toLowerCase().includes(ex));
    let bestMateria = '—', bestMedia = 0, worstMateria = '—', worstMedia = 11;
    for (const [mat, data] of Object.entries(materieMap)) {
        if (isEsclusa(mat)) continue; // Salta materie escluse
        const avg = data.sum / data.count;
        if (avg > bestMedia) { bestMedia = avg; bestMateria = mat; }
        if (avg < worstMedia) { worstMedia = avg; worstMateria = mat; }
    }

    // ── Calcola assenze (usa classifyAssenza come nel resto dell'app) ──
    let giorniA = 0, ritardi = 0, uscite = 0;
    assenze.forEach(a => {
        const cat = classifyAssenza(a);
        if (cat === 'assenza') giorniA++;
        else if (cat === 'ritardo') ritardi++;
        else if (cat === 'uscita') uscite++;
    });
    const orePerse = giorniA * 6 + Math.round((ritardi + uscite) * 0.5);

    // ── Argomenti / compiti ──
    let totArgomenti = 0, totCompiti = 0, totStudio = 0;
    argomenti.forEach(a => {
        totArgomenti++;
        const tipo = (a.tipo || '').toLowerCase();
        if (tipo.includes('compito') || tipo.includes('assegnazione')) totCompiti++;
        else totStudio++;
    });

    // ── Finale ──
    let finaleIcon = '🎉', finaleTitolo = 'Ottimo lavoro!';
    if (mediaGlob >= 8.5) { finaleIcon = '🏆'; finaleTitolo = 'Sei un campione!'; }
    else if (mediaGlob >= 7) { finaleIcon = '⭐'; finaleTitolo = 'Grande anno!'; }
    else if (mediaGlob >= 6) { finaleIcon = '👍'; finaleTitolo = 'Ce l\'hai fatta!'; }
    else if (mediaGlob > 0) { finaleIcon = '💪'; finaleTitolo = 'Sei ancora in piedi!'; }

    const fraseFinale = getFrase(FRASI_MEDIA, mediaGlob);

    // ── Popola i DOM ──
    const set = (id, val) => { const el = document.getElementById(id); if (el) el.textContent = val; };

    // Slide 1 – voti
    set('recap-tot-voti', totalVoti);
    set('recap-positivi', positivi);
    set('recap-negativi', negativi);
    set('recap-phrase-voti', getFrase(FRASI_VOTI, totalVoti));

    // Slide 2 – media
    set('recap-media-glob', mediaGlob.toFixed(2));
    set('recap-voto-max', maxVoto || '—');
    set('recap-voto-min', totalVoti > 0 ? minVoto : '—');
    set('recap-media-frase', getFrase(FRASI_MEDIA, mediaGlob));

    // Slide 3 – materia
    set('recap-top-materia', bestMateria);
    set('recap-top-media', bestMedia > 0 ? bestMedia.toFixed(2) : '—');
    set('recap-phrase-top', getFrase(FRASI_TOP, bestMedia));
    set('recap-worst-materia', worstMateria);
    set('recap-worst-media', worstMedia < 11 ? worstMedia.toFixed(2) : '—');

    // Slide 4 – assenze
    set('recap-tot-assenze', giorniA);
    set('recap-ritardi', ritardi);
    set('recap-uscite', uscite);
    set('recap-ore-perse', orePerse);
    set('recap-phrase-assenze', getFrase(FRASI_ASSENZE, giorniA));

    // Slide 5 – argomenti
    set('recap-tot-argomenti', totArgomenti);
    set('recap-tot-compiti', totCompiti);
    set('recap-tot-studio', totStudio);
    set('recap-phrase-argomenti', getFrase(FRASI_ARGOMENTI, totArgomenti));

    // Slide 6 – note
    set('recap-tot-note', note.length);
    set('recap-note-title', note.length === 0 ? 'Zero note quest\'anno!' : 'Note ricevute quest\'anno');
    set('recap-phrase-note', getFrase(FRASI_NOTE, note.length));

    // Slide 7 – classifica
    buildRanking(materieMap);

    // Slide 8 – finale
    set('recap-finale-icon', finaleIcon);
    set('recap-finale-title', finaleTitolo);
    set('recap-conclusione', fraseFinale);
    set('recap-fs-voti', totalVoti);
    set('recap-fs-media', mediaGlob.toFixed(2));
    set('recap-fs-materie', Object.keys(materieMap).length);

    // Aggiorna banner home
    set('wb-media-preview', mediaGlob > 0 ? mediaGlob.toFixed(2) : '—');
    set('wb-assenze-preview', giorniA + ' ass.');

    // Avvia
    const overlay = document.getElementById('recap-overlay');
    if (overlay) overlay.classList.add('active');
    document.body.style.overflow = 'hidden';
    showRecapSlide(0);
}

function showRecapSlide(index) {
    currentSlide = index;

    // Reset all slides & bars
    for (let i = 0; i < TOTAL_SLIDES; i++) {
        const slide = document.getElementById('recap-slide-' + i);
        if (slide) slide.classList.remove('active');
        const bar = document.getElementById('recap-bar-' + i);
        if (bar) { bar.style.transition = 'none'; bar.style.width = '0%'; }
    }

    // Activate current slide
    const actSlide = document.getElementById('recap-slide-' + index);
    if (actSlide) actSlide.classList.add('active');

    // Fill past bars instantly
    for (let i = 0; i < index; i++) {
        const bar = document.getElementById('recap-bar-' + i);
        if (bar) bar.style.width = '100%';
    }

    // Animate current bar
    setTimeout(() => {
        const bar = document.getElementById('recap-bar-' + index);
        if (bar) {
            bar.style.transition = `width ${SLIDE_DURATION}ms linear`;
            bar.style.width = '100%';
        }
    }, 60);

    // Count-up for big numbers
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
    // Media circle count-up
    if (index === 2) {
        const el = document.getElementById('recap-media-glob');
        if (el) {
            const target = parseFloat(el.textContent) || 0;
            el.textContent = '0.00';
            setTimeout(() => animateCount(el, target, 1400), 300);
        }
    }
    // Confetti on finale (slide 9)
    if (index === 9) {
        setTimeout(spawnConfetti, 400);
    }
    // Carica classifica quando si arriva alla slide 8
    if (index === 8) {
        buildLeaderboard();
    }

    // Auto-advance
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

// ── Event Listeners ──
document.addEventListener('DOMContentLoaded', () => {
    const btnClose = document.getElementById('recap-close');
    if (btnClose) btnClose.addEventListener('click', e => { e.stopPropagation(); closeRecap(); });

    const btnRestart = document.getElementById('recap-restart');
    if (btnRestart) btnRestart.addEventListener('click', e => { e.stopPropagation(); showRecapSlide(0); });

    // Share button
    const btnShare = document.getElementById('recap-share-btn');
    if (btnShare) btnShare.addEventListener('click', e => { e.stopPropagation(); shareWrapped(); });

    // Tap prev/next areas
    const navPrev = document.getElementById('recap-nav-prev');
    if (navPrev) navPrev.addEventListener('click', () => {
        if (currentSlide > 0) showRecapSlide(currentSlide - 1);
    });
    const navNext = document.getElementById('recap-nav-next');
    if (navNext) navNext.addEventListener('click', () => {
        if (currentSlide < TOTAL_SLIDES - 1) showRecapSlide(currentSlide + 1);
        else closeRecap();
    });

    // Mobile recap button in topbar
    const recapBtnMobile = document.getElementById('recap-btn-mobile');
    if (recapBtnMobile) recapBtnMobile.addEventListener('click', () => initRecap());

    // Keyboard nav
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

    // ── Consenso classifica ──
    const consentOverlay = document.getElementById('lb-consent-overlay');

    document.getElementById('lb-consent-yes')?.addEventListener('click', () => {
        _saveConsent('yes');
        consentOverlay?.classList.remove('active');
        _submitLeaderboard(() => startRecapAfterConsent());
    });

    document.getElementById('lb-consent-no')?.addEventListener('click', () => {
        _saveConsent('no');
        consentOverlay?.classList.remove('active');
        startRecapAfterConsent();
    });

    // Pulsante "Partecipa ora" nella slide 9
    document.getElementById('lb-join-btn')?.addEventListener('click', () => {
        _saveConsent('yes');
        _submitLeaderboard(() => buildLeaderboard());
    });
});

// ── Leaderboard helpers ──
function _getDisplayName() {
    // Prende il primo nome dalla sidebar o dai dati utente
    const nameEl = document.getElementById('user-display');
    const full = (nameEl?.textContent || State.data?.utente?.cognome_nome || 'Studente').trim();
    // Prende solo il primo token (nome di battesimo)
    return full.split(/[\s,]+/)[0] || 'Studente';
}

function _getMediaGlob() {
    const el = document.getElementById('recap-fs-media');
    return el ? parseFloat(el.textContent) || 0 : 0;
}

function _submitLeaderboard(callback) {
    const media = _getMediaGlob();
    const name  = _getDisplayName();
    if (!media) { if (callback) callback(); return; }
    fetch('/api/leaderboard/submit', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ media, display_name: name })
    }).catch(() => {}).finally(() => { if (callback) callback(); });
}

async function buildLeaderboard() {
    const noPartEl    = document.getElementById('lb-no-part');
    const myRankEl    = document.getElementById('lb-my-rank');
    const podiumEl    = document.getElementById('lb-podium');
    const listEl      = document.getElementById('lb-list');
    const badgeEl     = document.getElementById('lb-rank-badge');
    const myMediaEl   = document.getElementById('lb-my-media');
    const totalEl     = document.getElementById('lb-rank-total');
    const participated = localStorage.getItem('lb_consent') === 'yes';

    try {
        const res  = await fetch('/api/leaderboard');
        const data = await res.json();
        if (!data.success) throw new Error();

        const entries = data.entries || [];
        const myPos   = data.my_position;
        const total   = data.total;

        // ── Posizione personale ──
        if (myPos) {
            if (myRankEl) myRankEl.style.display = 'flex';
            if (noPartEl) noPartEl.style.display  = 'none';
            if (badgeEl)  badgeEl.textContent  = `#${myPos.rank}`;
            if (myMediaEl) myMediaEl.textContent = myPos.media.toFixed(2);
            if (totalEl)   totalEl.textContent  = `su ${total} student${total === 1 ? 'e' : 'i'}`;
        } else {
            if (myRankEl) myRankEl.style.display = 'none';
            if (noPartEl) noPartEl.style.display  = participated ? 'none' : 'flex';
        }

        // ── Podio top 3 ──
        if (podiumEl) {
            podiumEl.innerHTML = '';
            const medals = [{ cls:'p1', icon:'🥇' }, { cls:'p2', icon:'🥈' }, { cls:'p3', icon:'🥉' }];
            // Ordine visivo: 2° - 1° - 3°
            const podiumOrder = [1, 0, 2]; // indici in entries
            podiumOrder.forEach(idx => {
                const e = entries[idx];
                if (!e) return;
                const m = medals[idx];
                const isMe = myPos && e.rank === myPos.rank;
                const item = document.createElement('div');
                item.className = 'lb-podium-item';
                item.innerHTML = `
                    <div class="lb-podium-name" title="${e.name}">${isMe ? '⭐ ' : ''}${e.name}</div>
                    <div class="lb-podium-block ${m.cls}">
                        <div class="lb-podium-medal">${m.icon}</div>
                        <div class="lb-podium-media">${e.media.toFixed(2)}</div>
                    </div>
                `;
                podiumEl.appendChild(item);
            });
        }

        // ── Lista dal 4° in poi ──
        if (listEl) {
            listEl.innerHTML = '';
            entries.slice(3).forEach(e => {
                const isMe = myPos && e.rank === myPos.rank;
                const li = document.createElement('div');
                li.className = 'lb-list-item' + (isMe ? ' lb-is-me' : '');
                li.innerHTML = `
                    <span class="lb-list-rank">${e.rank}</span>
                    <span class="lb-list-name">${isMe ? '⭐ ' : ''}${e.name}</span>
                    <span class="lb-list-media">${e.media.toFixed(2)}</span>
                `;
                listEl.appendChild(li);
            });
        }

    } catch {
        if (podiumEl) podiumEl.innerHTML = '<div style="color:rgba(255,255,255,.4);font-size:.85rem">Nessun dato disponibile</div>';
    }
}

async function shareWrapped() {
    const btn = document.getElementById('recap-share-btn');
    if (btn) { btn.classList.add('loading'); btn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Generando...'; }

    try {
        // Popola la share card con i dati correnti
        const get = id => { const el = document.getElementById(id); return el ? el.textContent : '—'; };
        const setW = (id, val) => { const el = document.getElementById(id); if (el) el.textContent = val; };

        // Leggi nome studente dall'header della sidebar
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

        // Rende la card temporaneamente visibile per html2canvas
        const card = document.getElementById('wrapped-share-card');
        card.style.left = '-9999px';
        card.style.visibility = 'visible';

        await new Promise(r => setTimeout(r, 100)); // attendi paint

        const canvas = await html2canvas(card.querySelector('.wsc-inner'), {
            scale: 2,
            useCORS: true,
            allowTaint: true,
            backgroundColor: '#0a0010',
            logging: false,
        });

        card.style.left = '-9999px'; // rimetti fuori schermo

        const dataUrl = canvas.toDataURL('image/png');
        const blob = await (await fetch(dataUrl)).blob();
        const file = new File([blob], 'edutrack-wrapped-2026.png', { type: 'image/png' });

        // Mostra modal di preview
        showShareModal(dataUrl, file);

    } catch (err) {
        console.error('Share error:', err);
        alert('Errore nella generazione dell\'immagine. Riprova!');
    } finally {
        if (btn) { btn.classList.remove('loading'); btn.innerHTML = '<i class="fa-solid fa-share-nodes"></i> Condividi'; }
    }
}

function showShareModal(dataUrl, file) {
    // Rimuovi modal precedente se esiste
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

    // Download
    document.getElementById('wsi-btn-download')?.addEventListener('click', () => {
        const a = document.createElement('a');
        a.href = dataUrl;
        a.download = 'edutrack-wrapped-2026.png';
        a.click();
    });

    // Native share (mobile)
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

    // Chiudi
    document.getElementById('wsi-btn-close')?.addEventListener('click', () => overlay.remove());
    overlay.addEventListener('click', e => { if (e.target === overlay) overlay.remove(); });
}





// ============================================
// MONITORAGGIO MATERIE & RECUPERO
// ============================================
let monitVotiData = [];
let rawMonitVoti = [];
let monitSimVoti = [];
let monitAndChart = null;
let monitDistChart = null;
let monitVotiOverrides = {}; // { globalIndex: nuovoValore } — override voti per simulazione modifica

// ── POPULATE ─────────────────────────────────────────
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

    // 🥚 EASTER EGG: Matteo Busca god mode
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
    // Renderizza lista voti modificabili per materia corrente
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
        el.innerHTML = prefix + opts;
        if (materie.includes(prev)) el.value = prev;
        else if (materie.length) el.value = materie[0];
    });
    $('monit-chart-materia')?.addEventListener('change', _monitAndamento);
    $('monit-storico-materia')?.addEventListener('change', _monitStorico);
    $('monit-calc-materia')?.addEventListener('change', _monitCalcObiettivo);
    $('monit-calc-target')?.addEventListener('input', _monitCalcObiettivo);
    $('monit-dist-materia')?.addEventListener('change', _monitDist);
}

// ── KPIs ─────────────────────────────────────────────
function _monitKPIs() {
    const all = monitVotiData;
    if (!all.length) return;

    // Media globale
    const globMedia = all.reduce((s, v) => s + parseVoto(v.voto), 0) / all.length;
    const mv = $('mkpi-media-val');
    if (mv) { mv.textContent = globMedia.toFixed(2); mv.style.color = globMedia >= 6 ? 'var(--c-ok)' : 'var(--c-danger)'; }
    const mb = $('mkpi-media-badge');
    if (mb) { mb.textContent = globMedia >= 6 ? '✓ Sufficiente' : '✗ Insufficiente'; mb.style.color = globMedia >= 6 ? 'var(--c-ok)' : 'var(--c-danger)'; }

    // Trend ultimo mese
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

    // Materia migliore
    const byMat = {};
    all.forEach(v => { const m = v.materia; if (!byMat[m]) byMat[m]=[]; byMat[m].push(parseVoto(v.voto)); });
    const ranked = Object.entries(byMat).map(([m,vs]) => [m, vs.reduce((a,b)=>a+b,0)/vs.length]).sort((a,b)=>b[1]-a[1]);
    const topV = $('mkpi-top-val');
    if (topV && ranked.length) { topV.textContent = truncate(ranked[0][0],16); topV.title = ranked[0][0] + ' — ' + ranked[0][1].toFixed(2); }

    // Materie a rischio (<6)
    const atRisk = Object.values(byMat).filter(vs => vs.reduce((a,b)=>a+b,0)/vs.length < 6).length;
    const rv = $('mkpi-risk-val'); if (rv) rv.textContent = atRisk;

    // Voti totali
    const vv = $('mkpi-voti-val'); if (vv) vv.textContent = all.length;

    // Proiezione finale (media delle medie per materia)
    const proj = ranked.reduce((s,[,avg])=>s+avg,0)/ranked.length;
    const pv = $('mkpi-prom-val');
    if (pv) { pv.textContent = proj.toFixed(2); pv.style.color = proj >= 6 ? 'var(--c-ok)' : 'var(--c-danger)'; }
}

// ── INSUFFICIENZE ──────────────────────────────────────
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

// ── RANKING ───────────────────────────────────────────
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

// ── ANDAMENTO CHART ───────────────────────────────────
function _monitAndamento() {
    const materia = $('monit-chart-materia')?.value;
    if (!materia) return;
    const vs = monitVotiData.filter(v=>v.materia===materia).sort((a,b)=>parseDateIT(a.data)-parseDateIT(b.data));
    const labels = vs.map(v=>formatDate(v.data));
    const data = vs.map(v=>parseVoto(v.voto));
    const avg = data.length ? data.reduce((a,b)=>a+b,0)/data.length : 0;

    // Stats bar
    const stats = $('monit-chart-stats');
    if (stats) {
        const mn = data.length ? Math.min(...data) : '--';
        const mx = data.length ? Math.max(...data) : '--';
        stats.innerHTML = [
            ['Media',avg.toFixed(2)],['Minimo',mn],['Massimo',mx],['N° Voti',data.length]
        ].map(([l,v])=>`<div style="flex:1;padding:10px;text-align:center;border-right:1px solid var(--c-border);"><div style="font-size:0.72rem;font-weight:800;color:var(--c-muted);text-transform:uppercase;">${l}</div><div style="font-size:1rem;font-weight:900;">${v}</div></div>`).join('');
    }

    let canvas = $('monitAndamentoChart');
    if (!canvas) return;
    if (!canvas.parentElement || !canvas.parentElement.offsetParent || canvas.parentElement.clientWidth === 0) return; // Non renderizzare se nascosto o non pronto
    if (monitAndChart) { monitAndChart.destroy(); monitAndChart=null; }
    const nc = document.createElement('canvas'); nc.id='monitAndamentoChart';
    canvas.parentElement.replaceChild(nc, canvas); canvas=nc;
    const ctx = canvas.getContext('2d');
    const grad = ctx.createLinearGradient(0,0,0,240);
    grad.addColorStop(0,'rgba(37,99,235,.3)'); grad.addColorStop(1,'rgba(37,99,235,0)');
    monitAndChart = new Chart(ctx, {
        type:'line',
        data:{ labels, datasets:[{ data, fill:true, backgroundColor:grad, borderColor:'#2563eb', borderWidth:2.5, tension:.4, pointRadius:5, pointBackgroundColor:'#fff', pointBorderColor:'#2563eb', pointHoverRadius:8 },
            { data:Array(data.length).fill(avg), borderColor:'rgba(239,68,68,.5)', borderDash:[6,4], borderWidth:1.5, pointRadius:0, fill:false, label:'Media' }]},
        options:{ responsive:true, maintainAspectRatio:false, plugins:{ legend:{display:false}, tooltip:{ padding:12, cornerRadius:10, callbacks:{ title:ctx=>labels[ctx[0].dataIndex]+' — '+materia } }},
            scales:{ y:{min:2,max:10,grid:{color:gridColor()},border:{dash:[4,4]},ticks:{color:'#8b8b9e',font:{size:10}}}, x:{grid:{display:false},ticks:{color:'#8b8b9e',font:{size:10},maxRotation:0}} }}
    });
}

// ── DISTRIBUZIONE CHART ───────────────────────────────
function _monitDist() {
    const sel = $('monit-dist-materia')?.value;
    const vs = sel==='all' ? monitVotiData : monitVotiData.filter(v=>v.materia===sel);
    const buckets = {'2-3':0,'4-5':0,'6-7':0,'8-9':0,'10':0};
    vs.forEach(v => {
        const n = parseVoto(v.voto);
        if (n<=3) buckets['2-3']++;
        else if (n<=5) buckets['4-5']++;
        else if (n<=7) buckets['6-7']++;
        else if (n<=9) buckets['8-9']++;
        else buckets['10']++;
    });
    const labels = Object.keys(buckets);
    const data = Object.values(buckets);
    const colors = ['#ef4444','#f97316','#2563eb','#10b981','#8b5cf6'];

    const stats = $('monit-dist-stats');
    if (stats) {
        const pos = vs.filter(v=>parseVoto(v.voto)>=6).length;
        const neg = vs.length-pos;
        stats.innerHTML = [['Sufficienti',pos,'var(--c-ok)'],['Insufficienti',neg,'var(--c-danger)'],['Totale',vs.length,'var(--c-primary)']].map(([l,v,c])=>
            `<div style="flex:1;padding:10px;text-align:center;border-right:1px solid var(--c-border);"><div style="font-size:0.72rem;font-weight:800;color:${c};text-transform:uppercase;">${l}</div><div style="font-size:1rem;font-weight:900;">${v}</div></div>`).join('');
    }

    let canvas = $('monitDistChart');
    if (!canvas) return;
    if (!canvas.parentElement || !canvas.parentElement.offsetParent || canvas.parentElement.clientWidth === 0) return; // Non renderizzare se nascosto o non pronto
    if (monitDistChart) { monitDistChart.destroy(); monitDistChart=null; }
    const nc = document.createElement('canvas'); nc.id='monitDistChart';
    canvas.parentElement.replaceChild(nc, canvas); canvas=nc;
    monitDistChart = new Chart(canvas.getContext('2d'), {
        type:'bar',
        data:{ labels, datasets:[{data, backgroundColor:colors, borderRadius:8, barPercentage:.65}]},
        options:{ responsive:true, maintainAspectRatio:false, plugins:{legend:{display:false}},
            scales:{ y:{min:0,beginAtZero:true,grid:{color:gridColor()},ticks:{color:'#8b8b9e',stepSize:1}}, x:{grid:{display:false},ticks:{color:'#8b8b9e'}} }}
    });
}

// ── STORICO ───────────────────────────────────────────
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

// ── SIMULATORE MULTI-VOTO ─────────────────────────────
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

// ── MODIFICA VOTI ESISTENTI ───────────────────────────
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
            // Aggiorna solo il chip e il bordo della riga corrente
            const row = inp.closest('div[style]');
            const chip = row?.querySelector('.voto-chip');
            const curV = monitVotiOverrides[idx] !== undefined ? monitVotiOverrides[idx] : orig;
            const isChanged = monitVotiOverrides[idx] !== undefined;
            if (chip) { chip.textContent = isChanged ? curV.toFixed(2) : inp.dataset.origStr || orig.toString(); chip.className = 'voto-chip ' + votoClass(curV); }
            if (row) row.style.borderColor = isChanged ? 'var(--c-primary)' : 'var(--c-border)';
            inp.style.borderColor = isChanged ? 'var(--c-primary)' : 'var(--c-border)';
            // Aggiorna label modifica
            const lbl = row?.querySelector('div > div:last-child');
            if (lbl) lbl.innerHTML = `${inp.dataset.tipo || '—'}${isChanged ? ' <span style="color:var(--c-primary);font-weight:800;">(mod.)</span>' : ''}`;
        });
    });
}

function updateMonitoraggioCalcs() {
    const mat = $('monit-materia')?.value; if (!mat) return;
    const target = parseFloat($('monit-target')?.value||'6');

    // Voti reali della materia con eventuali override
    const votiMateriaRaw = monitVotiData.map((v, i) => ({ v, i })).filter(({ v }) => v.materia === mat);
    const vsEffettivi = votiMateriaRaw.map(({ v, i }) =>
        monitVotiOverrides[i] !== undefined ? monitVotiOverrides[i] : parseVoto(v.voto)
    ).filter(x => x !== null);

    const count = vsEffettivi.length;
    const sum   = vsEffettivi.reduce((a, b) => a + b, 0);
    const cur   = count ? sum / count : 0;

    // Aggiorna "Media attuale" con evidenziazione se ci sono override
    const hasOverrides = Object.keys(monitVotiOverrides).length > 0;
    const mn = $('monit-media-now');
    if (mn) {
        mn.textContent = count ? cur.toFixed(2) : '--';
        mn.style.color = hasOverrides && count ? 'var(--c-primary)' : '';
        mn.title = hasOverrides ? 'Calcolata con voti modificati' : '';
    }

    // Voti simulati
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
    // compat range slider
    const sl = $('monit-voto'); if (sl && monitSimVoti.length) sl.value = monitSimVoti[0].val;
    const sv = $('monit-voto-val'); if (sv && monitSimVoti.length) sv.textContent = monitSimVoti[0].val.toFixed(2);
}

// ── CALCOLATORE OBIETTIVO ────────────────────────────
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
    // Scenari: con 1, 2, 3 voti aggiuntivi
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

// ── LEGACY COMPAT ──────────────────────────────────────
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

// Init one sim-voto row
_renderSimVoti();



// ============================================
// SCHOOL ADMIN DASHBOARD (MAPPING ONLINE DB)
// ============================================


// ────────────────────────────────────────────────────
// CONFRONTA VOTI LOGIC
// ────────────────────────────────────────────────────
if ($('btn-generate-code')) {
    $('btn-generate-code').addEventListener('click', async () => {
        const btn = $('btn-generate-code');
        btn.disabled = true;
        btn.innerHTML = '<i class="fa-solid fa-circle-notch fa-spin"></i> Generazione...';
        try {
            const res = await fetch('/api/share/generate', { method: 'POST' });
            const data = await res.json();
            if (data.success) {
                $('my-share-code').textContent = data.code;
            } else {
                alert(data.error || 'Errore durante la generazione');
            }
        } catch (err) {
            alert('Errore di connessione');
        }
        btn.disabled = false;
        btn.innerHTML = 'Genera Nuovo Codice';
    });
}

if ($('btn-compare-code')) {
    $('btn-compare-code').addEventListener('click', async () => {
        const input = $('friend-code-input').value.trim();
        const errEl = $('compare-error');
        const btn = $('btn-compare-code');
        
        errEl.style.display = 'none';
        if (!input) {
            errEl.textContent = 'Inserisci un codice valido.';
            errEl.style.display = 'block';
            return;
        }

        btn.disabled = true;
        btn.innerHTML = '<i class="fa-solid fa-circle-notch fa-spin"></i> Ricerca...';
        
        try {
            const res = await fetch(`/api/share/compare/${input}`);
            const data = await res.json();
            
            if (data.success) {
                startBattle(data.data);
            } else {
                errEl.textContent = data.error || 'Errore durante il confronto';
                errEl.style.display = 'block';
            }
        } catch (err) {
            errEl.textContent = 'Errore di connessione.';
            errEl.style.display = 'block';
        }
        
        btn.disabled = false;
        btn.innerHTML = '<i class="fa-solid fa-magnifying-glass-chart"></i> Confronta';
    });
}

let compareChartInstance = null;
let battleData = null; // Store data for slides

function startBattle(friendData) {
    // Hide inputs, show overlay
    $('confronta-inputs').style.display = 'none';
    $('battle-overlay').style.display = 'flex';
    
    // My Data
    const myVoti = State.data.voti.filter(v => parseVoto(v.voto) !== null && !v.peso_zero);
    const myVotiNums = myVoti.map(v => parseVoto(v.voto));
    const myMedia = myVotiNums.length ? myVotiNums.reduce((a,b)=>a+b,0)/myVotiNums.length : 0;
    const myMaterieMap = buildMaterieMap(myVoti);
    
    let myBestSub = "Nessuna";
    let myBestVal = 0;
    for (const [mat, data] of Object.entries(myMaterieMap)) {
        if (data.media > myBestVal) { myBestVal = data.media; myBestSub = mat; }
    }

    // Friend Data
    const frMedia = friendData.media_globale;
    const frName = friendData.name || 'Amico';
    let frBestSub = "Nessuna";
    let frBestVal = 0;
    for (const [mat, val] of Object.entries(friendData.medie_materie)) {
        if (val > frBestVal) { frBestVal = val; frBestSub = mat; }
    }
    
    // Setup Battle Data
    battleData = {
        me: {
            name: State.data.utente?.name || 'Tu',
            init: (State.data.utente?.name || 'T')[0].toUpperCase(),
            media: myMedia,
            count: myVotiNums.length,
            bestSub: myBestSub,
            bestVal: myBestVal,
            assenze: State.data.assenze ? State.data.assenze.length : 0,
            materie: myMaterieMap
        },
        friend: {
            name: frName,
            init: frName[0].toUpperCase(),
            media: frMedia,
            count: friendData.voti_count,
            bestSub: frBestSub,
            bestVal: frBestVal,
            assenze: friendData.assenze_count || 0,
            materie: friendData.medie_materie
        },
        score: { me: 0, friend: 0 }
    };
    
    // Setup Slide 0 (Intro)
    $('b-my-av').textContent = battleData.me.init;
    $('b-fr-av').textContent = battleData.friend.init;
    $('b-fr-name').textContent = truncate(battleData.friend.name, 12);
    
    // Reset slides
    document.querySelectorAll('.battle-slide-native').forEach(s => s.classList.remove('active'));
    document.querySelectorAll('.story-fill').forEach(f => {
        f.style.transition = 'none'; f.style.width = '0%';
    });
    
    $('bslide-0').classList.add('active');
    
    // Auto-advance
    if (battleTimer) clearTimeout(battleTimer);
    battleTimer = setTimeout(() => {
        nextBattleSlide(1);
    }, 2500);
}

let battleTimer = null;
const STORY_DURATION = 4000;

window.nextBattleSlide = function(idx) {
    if (battleTimer) clearTimeout(battleTimer);

    document.querySelectorAll('.battle-slide-native').forEach(s => s.classList.remove('active'));
    const target = $('bslide-' + idx);
    if (!target) return;
    target.classList.add('active');
    
    // Progress bars logic
    for (let i = 0; i <= 6; i++) {
        const fill = $('sb-' + i);
        if (!fill) continue;
        if (i < idx) {
            fill.style.transition = 'none'; fill.style.width = '100%';
        } else if (i === idx) {
            fill.style.transition = `width ${STORY_DURATION}ms linear`;
            setTimeout(() => { fill.style.width = '100%'; }, 50);
        } else {
            fill.style.transition = 'none'; fill.style.width = '0%';
        }
    }

    const bd = battleData;
    
    if (idx === 1) {
        $('b-lbl-fr1').textContent = bd.friend.name;
        animateValue($('b-my-media'), 0, bd.me.media, 1000, 1);
        animateValue($('b-fr-media'), 0, bd.friend.media, 1000, 1);
        
        setTimeout(() => {
            let t = $('b-win-media');
            if (bd.me.media > bd.friend.media) { t.textContent = "🏆 Hai la media più alta! +1"; bd.score.me++; t.style.color = 'var(--c-primary)'; }
            else if (bd.me.media < bd.friend.media) { t.textContent = "Punto a " + bd.friend.name + " +1"; bd.score.friend++; t.style.color = 'var(--c-ok)'; }
            else { t.textContent = "Pareggio perfetto!"; t.style.color = 'var(--c-text)'; }
        }, 1100);
        battleTimer = setTimeout(() => nextBattleSlide(idx + 1), STORY_DURATION);
    }
    else if (idx === 2) {
        $('b-lbl-fr2').textContent = bd.friend.name;
        animateValue($('b-my-count'), 0, bd.me.count, 1000);
        animateValue($('b-fr-count'), 0, bd.friend.count, 1000);
        
        setTimeout(() => {
            let t = $('b-win-count');
            if (bd.me.count > bd.friend.count) { t.textContent = "🏆 Più voti presi! +1"; bd.score.me++; t.style.color = 'var(--c-primary)'; }
            else if (bd.me.count < bd.friend.count) { t.textContent = "Punto a " + bd.friend.name; bd.score.friend++; t.style.color = 'var(--c-ok)'; }
            else { t.textContent = "Stesso numero di voti!"; t.style.color = 'var(--c-text)'; }
        }, 1100);
        battleTimer = setTimeout(() => nextBattleSlide(idx + 1), STORY_DURATION);
    }
    else if (idx === 3) {
        $('b-my-best-sub').textContent = truncate(bd.me.bestSub, 15);
        $('b-fr-best-sub').textContent = truncate(bd.friend.bestSub, 15);
        animateValue($('b-my-best-val'), 0, bd.me.bestVal, 1000, 1);
        animateValue($('b-fr-best-val'), 0, bd.friend.bestVal, 1000, 1);
        
        setTimeout(() => {
            let t = $('b-win-best');
            if (bd.me.bestVal > bd.friend.bestVal) { t.textContent = "🏆 Picco più alto! +1"; bd.score.me++; t.style.color = 'var(--c-primary)'; }
            else if (bd.me.bestVal < bd.friend.bestVal) { t.textContent = "Punto a " + bd.friend.name; bd.score.friend++; t.style.color = 'var(--c-ok)'; }
            else { t.textContent = "Cervelloni alla pari!"; t.style.color = 'var(--c-text)'; }
        }, 1100);
        battleTimer = setTimeout(() => nextBattleSlide(idx + 1), STORY_DURATION);
    }
    else if (idx === 4) {
        $('b-lbl-fr3').textContent = bd.friend.name;
        animateValue($('b-my-assenze'), 0, bd.me.assenze, 1000);
        animateValue($('b-fr-assenze'), 0, bd.friend.assenze, 1000);
        
        setTimeout(() => {
            let t = $('b-win-assenze');
            if (bd.me.assenze < bd.friend.assenze) { t.textContent = "🏆 Meno assenze fatte! +1"; bd.score.me++; t.style.color = 'var(--c-primary)'; }
            else if (bd.me.assenze > bd.friend.assenze) { t.textContent = "Punto a " + bd.friend.name; bd.score.friend++; t.style.color = 'var(--c-ok)'; }
            else { t.textContent = "Ugualmente presenti!"; t.style.color = 'var(--c-text)'; }
        }, 1100);
        battleTimer = setTimeout(() => nextBattleSlide(idx + 1), STORY_DURATION);
    }
    else if (idx === 5) {
        const allSubjects = new Set([...Object.keys(bd.me.materie), ...Object.keys(bd.friend.materie)]);
        const labels = Array.from(allSubjects);
        const myData = labels.map(sub => bd.me.materie[sub] ? bd.me.materie[sub].media : null);
        const frData = labels.map(sub => bd.friend.materie[sub] || null);

        const isLight = document.documentElement.getAttribute('data-theme') === 'light';
        const txtColor = isLight ? '#1a1a25' : '#8b8b9e';
        const mutColor = isLight ? 'rgba(0,0,0,0.05)' : 'rgba(255,255,255,0.05)';

        const ctx = $('battleRadarChart').getContext('2d');
        if (compareChartInstance) compareChartInstance.destroy();
        compareChartInstance = new Chart(ctx, {
            type: 'radar',
            data: {
                labels: labels.map(l => truncate(l, 10)),
                datasets: [
                    { label: 'Tu', data: myData, backgroundColor: 'rgba(37, 99, 235, 0.2)', borderColor: '#2563eb', pointBackgroundColor: '#2563eb', borderWidth: 2 },
                    { label: bd.friend.name, data: frData, backgroundColor: 'rgba(34, 197, 94, 0.2)', borderColor: '#22c55e', pointBackgroundColor: '#22c55e', borderWidth: 2 }
                ]
            },
            options: {
                responsive: true, maintainAspectRatio: false,
                scales: {
                    r: { min: 0, max: 10, ticks: { display: false }, grid: { color: mutColor }, angleLines: { color: mutColor }, pointLabels: { color: txtColor, font: { weight: 'bold' } } }
                }
            }
        });
        battleTimer = setTimeout(() => nextBattleSlide(idx + 1), 6000);
    }
    else if (idx === 6) {
        const winEl = $('b-final-winner');
        const descEl = $('b-final-desc');
        const trophy = $('final-trophy');
        
        if (bd.score.me > bd.score.friend) {
            winEl.innerHTML = "HAI VINTO!";
            winEl.style.color = 'var(--c-ok)';
            descEl.textContent = `Hai dominato per ${bd.score.me} a ${bd.score.friend}. Ottima performance!`;
            trophy.style.color = 'var(--c-warn)';
        } else if (bd.score.me < bd.score.friend) {
            winEl.innerHTML = "SCONFITTA";
            winEl.style.color = 'var(--c-danger)';
            descEl.textContent = `${bd.friend.name} ha vinto ${bd.score.friend} ad ${bd.score.me}. Devi recuperare!`;
            trophy.style.color = 'var(--c-muted)';
        } else {
            winEl.innerHTML = "PAREGGIO";
            winEl.style.color = 'var(--c-primary)';
            descEl.textContent = `Avete pareggiato ${bd.score.me} a ${bd.score.friend}. Siete allo stesso livello!`;
            trophy.style.color = 'var(--c-primary)';
        }
    }
};

window.closeBattle = function() {
    if (battleTimer) clearTimeout(battleTimer);
    $('battle-overlay').style.display = 'none';
    $('confronta-inputs').style.display = 'grid';
    if (compareChartInstance) { compareChartInstance.destroy(); compareChartInstance = null; }
};

window.printCertificate = async function() {
    if (!battleData) return;
    const bd = battleData;
    
    // Fill the hidden export template
    $('cert-my-name').textContent = bd.me.name;
    $('cert-fr-name').textContent = bd.friend.name;
    $('cert-score').textContent = `${bd.score.me} - ${bd.score.friend}`;
    $('cert-media').textContent = (bd.score.me >= bd.score.friend ? bd.me.media : bd.friend.media).toFixed(2);
    $('cert-date').textContent = new Date().toLocaleDateString('it-IT') + " — EDU-TRACK";

    const target = $('certificate-export');
    const btn = event.currentTarget;
    btn.disabled = true;
    btn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Generazione...';

    try {
        const canvas = await html2canvas(target, {
            backgroundColor: '#0a0a0f',
            scale: 2,
            logging: false,
            useCORS: true
        });
        
        const link = document.createElement('a');
        link.download = `Certificato_EduTrack_${bd.me.name.replace(/\s/g,'_')}.png`;
        link.href = canvas.toDataURL('image/png');
        link.click();
    } catch(e) {
        console.error("Export failed", e);
        showToast("Errore durante il download. Prova la stampa.", "error");
        window.print();
    } finally {
        btn.disabled = false;
        btn.innerHTML = '<i class="fa-solid fa-download"></i> Scarica Attestato (.png)';
    }
};
// Feedback Modal Functions
window.openFeedbackModal = function() {
    $('feedback-modal').style.display = 'flex';
    $('feedback-text').value = '';
    // If mobile menu is open, close it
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
        // Usiamo la tua mail direttamente come endpoint per Formspree
        const resp = await fetch('https://formspree.io/f/xvgzlowz'.replace('xvgzlowz', 'lorenzo.ruscica2008@gmail.com'), { 
            method: 'POST',
            mode: 'cors',
            headers: { 
                'Content-Type': 'application/json',
                'Accept': 'application/json'
            },
            body: JSON.stringify({ 
                _subject: `EduTrack Feedback: ${type}`,
                tipo: type, 
                studente: (State.data && State.data.utente) ? State.data.utente.name : 'Utente EduTrack',
                messaggio: text 
            })
        });
        
        if (resp.ok) {
            showToast("Feedback inviato con successo!", "success");
            closeFeedbackModal();
        } else {
            console.error("Formspree Error:", await resp.text());
            showToast("Errore nell'invio. Verifica la tua mail per attivare Formspree.", "error");
        }
    } catch(e) {
        console.error("Fetch Error:", e);
        showToast("Errore di connessione.", "error");
    } finally {
        btn.disabled = false;
        btn.innerHTML = 'Invia';
    }
};
