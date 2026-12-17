/* ═══════════════════════════════════════════════════════════════════════════
   EDUTRACK WRAPPED — Story Engine, DB Integration & HD Poster Exporter
   ═══════════════════════════════════════════════════════════════════════════ */
(function () {
    'use strict';

    const TOTAL_SLIDES = 11;
    const SLIDE_DURATIONS = [
        5200, // 0: Cover
        6200, // 1: Voti & Serie
        6800, // 2: Media & Trend
        5800, // 3: Mese d'oro
        6200, // 4: Materia #1
        6800, // 5: Top 5
        6200, // 6: Presenza & Assenze
        5600, // 7: Argomenti & Compiti
        6600, // 8: Termometro Note
        6200, // 9: Archetipo
        0,    // 10: Gran Finale (resta aperto)
    ];

    const RING_CIRCUMFERENCE = 2 * Math.PI * 60; // r=60 -> ~376.99

    const ARCHETYPE_SVGS = {
        crown: `<svg viewBox="0 0 64 64" fill="none"><path d="M10 46L14 20L26 31L32 14L38 31L50 20L54 46H10Z" fill="currentColor"/><rect x="10" y="50" width="44" height="5" rx="2.5" fill="currentColor"/></svg>`,
        flame: `<svg viewBox="0 0 64 64" fill="none"><path d="M34 8C34 20 22 24 22 36C22 44 27.5 52 36 54C45 52 50 44 50 35C50 23 41 14 34 8Z" fill="currentColor"/><path d="M22 24C16 29 14 35 14 40C14 48 20 55 30 56C24 51 22 44 24 38C25.5 33 24 28 22 24Z" fill="currentColor" opacity="0.65"/></svg>`,
        shield: `<svg viewBox="0 0 64 64" fill="none"><path d="M32 8L52 16V31C52 44 43.2 53.2 32 57C20.8 53.2 12 44 12 31V16L32 8Z" fill="currentColor"/><path d="M24 33L29.5 38.5L41 26" stroke="#0b182c" stroke-width="4.5" stroke-linecap="round" stroke-linejoin="round"/></svg>`,
        compass: `<svg viewBox="0 0 64 64" fill="none"><circle cx="32" cy="32" r="23" stroke="currentColor" stroke-width="5"/><polygon points="32,16 38,32 32,48 26,32" fill="currentColor"/><circle cx="32" cy="32" r="3.5" fill="#0f0f15"/></svg>`,
        bolt: `<svg viewBox="0 0 64 64" fill="none"><polygon points="36,8 14,36 30,36 26,56 50,27 34,27" fill="currentColor"/></svg>`,
        orbit: `<svg viewBox="0 0 64 64" fill="none"><circle cx="32" cy="32" r="10" fill="currentColor"/><ellipse cx="32" cy="32" rx="25" ry="10" transform="rotate(-28 32 32)" stroke="currentColor" stroke-width="4.5"/><ellipse cx="32" cy="32" rx="25" ry="10" transform="rotate(28 32 32)" stroke="currentColor" stroke-width="4.5" opacity="0.55"/></svg>`,
        spark: `<svg viewBox="0 0 64 64" fill="none"><path d="M32 8L38 26L56 32L38 38L32 56L26 38L8 32L26 26L32 8Z" fill="currentColor"/></svg>`,
    };

    const WSC_ART_MAP = {
        lime: {
            bgColor: '#0e0e13',
            svg: `<svg viewBox="0 0 400 711" width="400" height="711" preserveAspectRatio="none">
                <circle cx="365" cy="86" r="115" fill="#1c3faa" opacity="0.48"/>
                <path d="M-20,625 C120,575 260,680 420,605 L420,720 L-20,720 Z" fill="#c8ff2e" opacity="0.16"/>
                <circle cx="38" cy="540" r="56" fill="none" stroke="#c8ff2e" stroke-width="2.5" opacity="0.32"/>
            </svg>`,
        },
        cobalt: {
            bgColor: '#1737a0',
            svg: `<svg viewBox="0 0 400 711" width="400" height="711" preserveAspectRatio="none">
                <polygon points="0,0 400,0 400,155 0,80" fill="#10297a"/>
                <polygon points="0,610 400,535 400,711 0,711" fill="#0d2163"/>
                <circle cx="352" cy="118" r="48" fill="none" stroke="#ffe14d" stroke-width="3" opacity="0.45"/>
            </svg>`,
        },
        cream: {
            bgColor: '#f6efe2',
            svg: `<svg viewBox="0 0 400 711" width="400" height="711" preserveAspectRatio="none">
                <circle cx="355" cy="110" r="120" fill="#ece2ce"/>
                <path d="M-20,615 L420,565 L420,720 L-20,720 Z" fill="#ebe0ca"/>
                <circle cx="48" cy="158" r="24" fill="#ff4d2e" opacity="0.16"/>
            </svg>`,
        },
    };

    const state = {
        isOpen: false,
        currentSlide: 0,
        isPaused: false,
        isHolding: false,
        elapsedMs: 0,
        lastFrameTs: 0,
        rafId: null,
        holdTimer: null,
        suppressNextClick: false,
        thermoTimers: [],
        payload: null,
        activeShareTheme: 'lime',
        listenersBound: false,
    };

    function esc(str) {
        return String(str == null ? '' : str)
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;')
            .replace(/'/g, '&#39;');
    }

    function byId(id) {
        return document.getElementById(id);
    }

    function setTxt(id, val) {
        const el = byId(id);
        if (el) el.textContent = val;
    }

    function prefersReducedMotion() {
        return !!(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);
    }

    // ── Ciclo annuale visibilità Wrapped ────────────────────────────────────
    // TEASER : 1 maggio -> 31 maggio
    // ACTIVE : 1 giugno -> 12 luglio (oppure ?wrapped nell'URL)
    // HIDDEN : 13 luglio -> 30 aprile
    function getWrappedPhase() {
        try {
            const sp = new URLSearchParams(window.location.search);
            if (sp.has('wrapped') && sp.get('wrapped') !== '0' && sp.get('wrapped') !== 'false') {
                return 'active';
            }
        } catch (e) {}

        const now = new Date();
        const m = now.getMonth() + 1;
        const d = now.getDate();

        const afterJun1 = m > 6 || (m === 6 && d >= 1);
        const beforeJul13 = m < 7 || (m === 7 && d <= 12);
        if (afterJun1 && beforeJul13) return 'active';
        if (m === 5) return 'teaser';
        return 'hidden';
    }

    function _daysUntilWrapped() {
        const now = new Date();
        let year = now.getFullYear();
        const target = new Date(year, 5, 1);
        if (target <= now) target.setFullYear(year + 1);
        return Math.max(0, Math.ceil((target - now) / 86400000));
    }

    function updateWrappedBannerPreview(data) {
        if (!data) return;
        const voti = Array.isArray(data.voti) ? data.voti : [];
        const assenze = Array.isArray(data.assenze) ? data.assenze : [];
        const media = typeof window.calculateAverage === 'function' ? window.calculateAverage(voti) : 0;
        const nAss = typeof window.classifyAssenza === 'function'
            ? assenze.filter(a => window.classifyAssenza(a) === 'assenza').length
            : assenze.length;
        setTxt('wb-media-preview', media > 0 ? media.toFixed(2) : '—');
        setTxt('wb-assenze-preview', `${nAss} ass.`);
    }

    function initWrappedVisibility() {
        const phase = getWrappedPhase();
        const banner = byId('wrapped-banner');
        const topbarBtn = byId('recap-btn-mobile');
        const sidebarLink = document.querySelector('.sb-link-wrapped');

        if (phase === 'active') {
            if (banner) {
                banner.style.display = '';
                banner.style.cursor = 'pointer';
                banner.onclick = () => initRecap();
            }
            if (topbarBtn) topbarBtn.style.display = 'flex';
            if (sidebarLink) sidebarLink.style.display = '';
        } else if (phase === 'teaser') {
            if (topbarBtn) topbarBtn.style.display = 'none';
            if (sidebarLink) sidebarLink.style.display = 'none';
            if (banner) {
                banner.style.display = '';
                const days = _daysUntilWrapped();
                const titleEl = banner.querySelector('.wrapped-banner-title');
                const subEl = banner.querySelector('.wrapped-banner-sub');
                const ctaEl = banner.querySelector('.wrapped-banner-cta');
                if (titleEl) titleEl.textContent = 'Anno Wrapped in arrivo…';
                if (subEl) {
                    subEl.textContent = days > 0
                        ? `Disponibile tra ${days} giorn${days === 1 ? 'o' : 'i'} — il 1° giugno il tuo anno prenderà vita!`
                        : 'Disponibile tra pochissimo — il 1° giugno!';
                }
                if (ctaEl) ctaEl.innerHTML = '<i class="fa-solid fa-clock" aria-hidden="true"></i> Prossimamente';
                banner.style.cursor = 'default';
                banner.onclick = null;
            }
        } else {
            if (banner) banner.style.display = 'none';
            if (topbarBtn) topbarBtn.style.display = 'none';
            if (sidebarLink) sidebarLink.style.display = 'none';
        }

        if (window.State && window.State.data) {
            updateWrappedBannerPreview(window.State.data);
        }
    }

    // ── Fetch autorevole dal Database (/api/wrapped) ────────────────────────
    async function fetchWrappedFromDB() {
        let res = await fetch('/api/wrapped', { credentials: 'same-origin' });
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
                    }),
                });
                const lj = await lr.json().catch(() => ({}));
                if (lj && lj.success) {
                    res = await fetch('/api/wrapped', { credentials: 'same-origin' });
                }
            }
        }
        if (res.status === 403) {
            const body = await res.json().catch(() => ({}));
            if (typeof window.showBanScreen === 'function' && body.ban) {
                window.showBanScreen(body.ban);
            }
            throw new Error(body.message || 'Accesso sospeso.');
        }
        if (!res.ok) {
            throw new Error(`HTTP ${res.status}`);
        }
        const json = await res.json();
        if (!json || !json.success || !json.wrapped) {
            throw new Error(json?.error || 'Dati Wrapped non disponibili');
        }
        return json.wrapped;
    }

    // Fallback offline coerente se la rete cade momentaneamente
    function buildOfflineFallback(d) {
        const voti = Array.isArray(d?.voti) ? d.voti : [];
        const assenze = Array.isArray(d?.assenze) ? d.assenze : [];
        const argomenti = Array.isArray(d?.argomenti) ? d.argomenti : [];
        const agenda = Array.isArray(d?.agenda) ? d.agenda : [];
        const note = Array.isArray(d?.note) ? d.note : [];
        const parseV = typeof window.parseVoto === 'function' ? window.parseVoto : (x => parseFloat(String(x || '').replace(',', '.')) || null);

        const validi = [];
        const matMap = {};
        let pos = 0, neg = 0, ecc = 0, sumW = 0, totW = 0;
        let maxObj = null, minObj = null;

        voti.forEach(v => {
            if (!v || v.peso_zero) return;
            const val = parseV(v.voto);
            if (val === null || isNaN(val)) return;
            const p = v.peso !== undefined && v.peso !== null ? Number(v.peso) : 1;
            if (p <= 0) return;
            const mat = (v.materia || 'Sconosciuta').trim();
            validi.push({ val, p, mat, display: String(v.voto || val), data: v.data || '' });
            sumW += val * p;
            totW += p;
            if (val >= 6) pos++; else neg++;
            if (val >= 8) ecc++;
            if (!maxObj || val > maxObj.value) maxObj = { value: val, display: String(v.voto || val), materia: mat, data: v.data || '' };
            if (!minObj || val < minObj.value) minObj = { value: val, display: String(v.voto || val), materia: mat, data: v.data || '' };
            if (!matMap[mat]) matMap[mat] = { sw: 0, tw: 0, cnt: 0, bestVal: -1, bestDisp: '—' };
            matMap[mat].sw += val * p;
            matMap[mat].tw += p;
            matMap[mat].cnt += 1;
            if (val > matMap[mat].bestVal) {
                matMap[mat].bestVal = val;
                matMap[mat].bestDisp = String(v.voto || val);
            }
        });

        const media = totW > 0 ? Math.round((sumW / totW) * 100) / 100 : 0;
        const ranked = Object.entries(matMap)
            .map(([name, m]) => ({ name, media: Math.round((m.sw / m.tw) * 100) / 100, count: m.cnt, best_voto: m.bestDisp }))
            .sort((a, b) => b.media - a.media);

        const excl = ['educazione fisica', 'ed. fisica', 'scienze motorie', 'civica', 'cittadinanza'];
        const acad = ranked.filter(m => !excl.some(ex => m.name.toLowerCase().includes(ex)));
        const pool = acad.length ? acad : ranked;

        let giorni = 0, ritardi = 0, uscite = 0, orePerse = 0;
        assenze.forEach(a => {
            const cat = typeof window.classifyAssenza === 'function' ? window.classifyAssenza(a) : 'assenza';
            const ore = typeof window.calcOreAssenza === 'function' ? window.calcOreAssenza(a) : 6;
            orePerse += ore;
            if (cat === 'assenza') giorni++;
            else if (cat === 'ritardo') ritardi++;
            else if (cat === 'uscita') uscite++;
        });
        const presenzaPct = Math.round(Math.max(0, 100 - (orePerse / 1056) * 100) * 10) / 10;

        let compiti = 0, studio = 0;
        argomenti.forEach(a => {
            const t = String(a?.tipo || '').toLowerCase();
            if (t.includes('compit') || t.includes('asseg')) compiti++;
            else studio++;
        });

        const now = new Date();
        const sy = now.getMonth() >= 8 ? now.getFullYear() : now.getFullYear() - 1;
        const ey = sy + 1;
        const fullName = d?.utente?.name || 'Studente';

        const noteLevels = [
            { min: 0, max: 0, level: 1, icon: '🌟', name: 'Meraviglioso', range: '0 note' },
            { min: 1, max: 5, level: 2, icon: '👍', name: 'Bene', range: '1–5 note' },
            { min: 6, max: 10, level: 3, icon: '😬', name: 'Attenzione', range: '6–10 note' },
            { min: 11, max: 15, level: 4, icon: '⚠️', name: 'A Rischio', range: '11–15 note' },
            { min: 16, max: 20, level: 5, icon: '🚨', name: 'Critico', range: '16–20 note' },
            { min: 21, max: 25, level: 6, icon: '🔥', name: 'Disastroso', range: '21–25 note' },
            { min: 26, max: 9999, level: 7, icon: '💀', name: 'Senza Speranza', range: '26+ note' },
        ];
        const noteRank = noteLevels.find(l => note.length >= l.min && note.length <= l.max) || noteLevels[noteLevels.length - 1];

        return {
            meta: { school_year: `${sy}/${ey}`, year_short: String(ey), last_sync: 0, has_data: validi.length > 0 },
            student: { name: fullName, first_name: fullName.split(' ')[0] || 'Studente', initials: fullName.charAt(0).toUpperCase() || 'S', foto: d?.utente?.foto || '' },
            voti: {
                total: validi.length, positivi: pos, negativi: neg, eccellenze: ecc,
                sufficienza_pct: validi.length ? Math.round((pos / validi.length) * 100) : 0,
                media_globale: media, media_q1: null, media_q2: null, q_delta: null,
                voto_max: maxObj, voto_min: minObj, longest_streak: 0, costanza_pct: 80,
                monthly_trend: [], best_month: null, busiest_month: null, busiest_weekday: null,
                phrase_voti: 'Ogni voto racconta una tappa del tuo percorso.',
                phrase_media: media >= 7 ? 'Ottima tenuta tutto l\'anno' : (media >= 6 ? 'Obiettivo centrato' : 'Pronto per la rimonta'),
            },
            materie: {
                count: ranked.length,
                sufficienti: ranked.filter(m => m.media >= 6).length,
                excluded_non_core: acad.length > 0,
                top: pool[0] || null,
                worst: pool.length >= 2 ? pool[pool.length - 1] : null,
                top_5: ranked.slice(0, 5).map((m, i) => ({ rank: i + 1, name: m.name, media: m.media, count: m.count })),
                phrase_top: 'La materia in cui hai brillato di più.',
            },
            assenze: {
                giorni, ritardi, uscite, giustificate: 0, da_giustificare: 0,
                ore_perse: orePerse, monte_ore: 1056, presenza_pct: presenzaPct, assenza_pct: Math.round((100 - presenzaPct) * 10) / 10,
                phrase: giorni <= 3 ? 'Costanza da manuale.' : 'Ogni ora in classe conta.',
            },
            studio: { tot_argomenti: argomenti.length, tot_compiti: compiti, tot_studio: studio, tot_agenda: agenda.length, tot_verifiche: 0, phrase: 'Ogni lezione ha aggiunto un tassello al tuo anno.' },
            note: { total: note.length, level: noteRank.level, rank_name: noteRank.name, rank_icon: noteRank.icon, rank_range: noteRank.range, title: `${note.length} note`, phrase: note.length === 0 ? 'Zero note in tutto l\'anno: comportamento impeccabile.' : 'Il comportamento fa parte del percorso.' },
            archetype: { id: 'esploratore', kicker: `Archetipo ${ey}`, title: 'L\'Esploratore', description: 'Hai affrontato l\'anno con equilibrio e carattere.', traits: [`Media ${media.toFixed(2)}`, `${presenzaPct.toFixed(0)}% presenza`, `${validi.length} voti`], palette: 'lime', emblem: 'orbit' },
            finale: { title: 'Un anno da ricordare.', subtitle: '' },
        };
    }

    // ── Animazione contatori numerici ───────────────────────────────────────
    function animateNumber(el, target, opts = {}) {
        if (!el) return;
        const decimals = opts.decimals || 0;
        const suffix = opts.suffix || '';
        const duration = prefersReducedMotion() ? 0 : (opts.duration || 950);
        const end = Number(target) || 0;

        if (duration <= 0) {
            el.textContent = (decimals > 0 ? end.toFixed(decimals) : Math.round(end)) + suffix;
            return;
        }
        const t0 = performance.now();
        function frame(now) {
            const p = Math.min(1, (now - t0) / duration);
            const eased = 1 - Math.pow(1 - p, 3);
            const cur = end * eased;
            el.textContent = (decimals > 0 ? cur.toFixed(decimals) : Math.round(cur)) + suffix;
            if (p < 1) requestAnimationFrame(frame);
        }
        requestAnimationFrame(frame);
    }

    // ── Grafico SVG mensile inline (Slide 2) ────────────────────────────────
    function renderMonthlyTrendSvg(points) {
        const host = byId('wrp-trend-chart');
        if (!host) return;
        if (!Array.isArray(points) || points.length < 2) {
            host.innerHTML = `<div style="height:100%;display:flex;align-items:center;justify-content:center;font-size:0.78rem;font-weight:700;color:rgba(220,252,231,0.5);">Servono voti in almeno 2 mesi per il grafico</div>`;
            return;
        }

        const W = 340, H = 90;
        const padX = 18, padTop = 16, padBot = 22;
        const plotW = W - padX * 2;
        const plotH = H - padTop - padBot;

        const avgs = points.map(p => Number(p.avg) || 0);
        const minV = Math.max(2, Math.floor(Math.min(...avgs, 5.5) - 0.6));
        const maxV = Math.min(10, Math.ceil(Math.max(...avgs, 8.5) + 0.4));
        const span = Math.max(1.5, maxV - minV);

        const coords = points.map((p, idx) => {
            const x = padX + (idx / (points.length - 1)) * plotW;
            const y = padTop + (1 - (p.avg - minV) / span) * plotH;
            return { x, y, short: p.short, avg: p.avg };
        });

        const linePts = coords.map(c => `${c.x.toFixed(1)},${c.y.toFixed(1)}`).join(' ');
        const areaPts = `${coords[0].x.toFixed(1)},${(H - padBot).toFixed(1)} ${linePts} ${coords[coords.length - 1].x.toFixed(1)},${(H - padBot).toFixed(1)}`;
        const y6 = padTop + (1 - (6 - minV) / span) * plotH;
        const showRef6 = y6 >= padTop && y6 <= H - padBot;

        const dotsHtml = coords.map((c, idx) => {
            const isPeak = c.avg === Math.max(...avgs);
            const showLbl = points.length <= 7 || idx === 0 || idx === points.length - 1 || idx % 2 === 0;
            return `
                <circle cx="${c.x.toFixed(1)}" cy="${c.y.toFixed(1)}" r="${isPeak ? 4.4 : 3.2}" fill="${isPeak ? '#c8ff2e' : '#1ed760'}" stroke="#0a261f" stroke-width="1.8"/>
                ${showLbl ? `<text x="${c.x.toFixed(1)}" y="${H - 5}" text-anchor="middle" fill="rgba(220,252,231,0.68)" font-size="9.5" font-weight="700" font-family="Inter,sans-serif">${esc(c.short)}</text>` : ''}
            `;
        }).join('');

        host.innerHTML = `
            <svg viewBox="0 0 ${W} ${H}" width="100%" height="100%" preserveAspectRatio="none" role="img" aria-label="Andamento mensile della media">
                <defs>
                    <linearGradient id="wrpTrendGrad" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="0%" stop-color="#1ed760" stop-opacity="0.34"/>
                        <stop offset="100%" stop-color="#1ed760" stop-opacity="0"/>
                    </linearGradient>
                </defs>
                ${showRef6 ? `<line x1="${padX}" y1="${y6.toFixed(1)}" x2="${W - padX}" y2="${y6.toFixed(1)}" stroke="rgba(255,255,255,0.2)" stroke-dasharray="3 3" stroke-width="1"/>` : ''}
                <polygon points="${areaPts}" fill="url(#wrpTrendGrad)"/>
                <polyline points="${linePts}" fill="none" stroke="#1ed760" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/>
                ${dotsHtml}
            </svg>
        `;
    }

    // ── Popolamento completo DOM dai dati DB ────────────────────────────────
    function populateWrappedDOM(w) {
        const meta = w.meta || {};
        const st = w.student || {};
        const v = w.voti || {};
        const m = w.materie || {};
        const a = w.assenze || {};
        const s = w.studio || {};
        const n = w.note || {};
        const arch = w.archetype || {};
        const fin = w.finale || {};

        const yearShort = meta.year_short || String(new Date().getFullYear());
        const schoolYear = meta.school_year || `${Number(yearShort) - 1}/${yearShort}`;

        // Chrome
        setTxt('wrp-brand-year', yearShort);

        // Slide 0: Cover
        const avEl = byId('wrp-s0-avatar');
        if (avEl) {
            if (st.foto) {
                avEl.innerHTML = `<img src="${esc(st.foto)}" alt="">`;
            } else {
                avEl.textContent = st.initials || 'S';
            }
        }
        setTxt('wrp-s0-name', st.name || 'Studente');
        setTxt('wrp-s0-year-outline', yearShort);
        setTxt('wrp-s0-school-year', schoolYear);

        // Slide 1: Voti
        setTxt('recap-tot-voti', v.total || 0);
        setTxt('wrp-split-pos-lbl', `${v.sufficienza_pct || 0}% sufficienti`);
        setTxt('wrp-split-neg-lbl', `${v.negativi || 0} insuff.`);
        setTxt('recap-positivi', v.positivi || 0);
        setTxt('recap-negativi', v.negativi || 0);
        setTxt('wrp-streak-val', v.longest_streak || 0);
        setTxt('wrp-eccellenze-val', v.eccellenze || 0);
        setTxt('recap-phrase-voti', v.phrase_voti || '');

        // Slide 2: Media & Trend
        setTxt('recap-media-glob', (Number(v.media_globale) || 0).toFixed(2));
        setTxt('recap-media-frase', v.phrase_media || 'Il tuo rendimento');
        const deltaEl = byId('wrp-q-delta');
        if (deltaEl) {
            if (v.q_delta !== null && v.q_delta !== undefined) {
                const up = v.q_delta >= 0;
                deltaEl.style.display = 'inline-flex';
                deltaEl.classList.toggle('is-down', !up);
                deltaEl.innerHTML = `<i class="fa-solid ${up ? 'fa-arrow-trend-up' : 'fa-arrow-trend-down'}" aria-hidden="true"></i> ${up ? '+' : ''}${Number(v.q_delta).toFixed(2)} nel 2° periodo`;
            } else {
                deltaEl.style.display = 'none';
            }
        }
        const trend = Array.isArray(v.monthly_trend) ? v.monthly_trend : [];
        if (trend.length >= 2) {
            setTxt('wrp-trend-range', `${trend[0].short} – ${trend[trend.length - 1].short}`);
        } else {
            setTxt('wrp-trend-range', schoolYear);
        }
        renderMonthlyTrendSvg(trend);

        if (v.voto_max) {
            setTxt('recap-voto-max', v.voto_max.display || v.voto_max.value);
            setTxt('wrp-voto-max-sub', v.voto_max.materia || '—');
        } else {
            setTxt('recap-voto-max', '—');
            setTxt('wrp-voto-max-sub', 'Nessun voto');
        }
        if (v.voto_min) {
            setTxt('recap-voto-min', v.voto_min.display || v.voto_min.value);
            setTxt('wrp-voto-min-sub', v.voto_min.materia || '—');
        } else {
            setTxt('recap-voto-min', '—');
            setTxt('wrp-voto-min-sub', 'Nessun voto');
        }

        // Slide 3: Mese d'oro
        if (v.best_month) {
            setTxt('wrp-best-month', v.best_month.label);
            const mb = byId('wrp-best-month-badge');
            if (mb) mb.innerHTML = `Media <strong>${Number(v.best_month.avg).toFixed(2)}</strong> • ${v.best_month.count} vot${v.best_month.count === 1 ? 'o' : 'i'}`;
            setTxt('wrp-month-quip', v.busiest_month && v.busiest_month.label !== v.best_month.label
                ? `Mese più intenso: ${v.busiest_month.label} con ${v.busiest_month.count} valutazioni.`
                : `In ${v.best_month.label} eri letteralmente inarrestabile.`);
        } else {
            setTxt('wrp-best-month', 'In arrivo');
            const mb = byId('wrp-best-month-badge');
            if (mb) mb.innerHTML = `Media <strong>—</strong>`;
            setTxt('wrp-month-quip', 'Appena arrivano i voti comparirà qui il tuo mese top.');
        }

        if (v.busiest_weekday) {
            setTxt('wrp-busiest-day', v.busiest_weekday.label);
            setTxt('wrp-busiest-day-sub', `${v.busiest_weekday.count} voti presi`);
        } else {
            setTxt('wrp-busiest-day', '—');
            setTxt('wrp-busiest-day-sub', 'Nessun dato');
        }
        setTxt('wrp-costanza-val', v.total >= 2 ? `${v.costanza_pct}%` : '—');

        // Slide 4: Materia #1
        if (m.top) {
            setTxt('recap-top-materia', m.top.name);
            setTxt('recap-top-media', Number(m.top.media).toFixed(2));
            setTxt('wrp-top-sub-cnt', `${m.top.count} vot${m.top.count === 1 ? 'o' : 'i'} registrati`);
            setTxt('wrp-top-sub-best', `Picco: ${m.top.best_voto || '—'}`);
        } else {
            setTxt('recap-top-materia', 'Nessuna materia');
            setTxt('recap-top-media', '—');
            setTxt('wrp-top-sub-cnt', '0 voti');
            setTxt('wrp-top-sub-best', '');
        }
        setTxt('recap-phrase-top', m.phrase_top || '');

        const worstStrip = byId('wrp-worst-strip');
        if (worstStrip) {
            if (m.worst) {
                worstStrip.style.display = 'flex';
                setTxt('recap-worst-materia', m.worst.name);
                setTxt('recap-worst-media', Number(m.worst.media).toFixed(2));
            } else {
                worstStrip.style.display = 'none';
            }
        }
        const exclEl = byId('wrp-excl-note');
        if (exclEl) exclEl.style.display = m.excluded_non_core ? 'flex' : 'none';

        // Slide 5: Top 5 Materie
        const rankCont = byId('recap-ranking-materie');
        if (rankCont) {
            const list = Array.isArray(m.top_5) ? m.top_5 : [];
            if (!list.length) {
                rankCont.innerHTML = `<div style="padding:20px;border-radius:16px;background:rgba(255,255,255,0.08);text-align:center;font-weight:700;opacity:0.75;">Nessuna materia valutata quest'anno.</div>`;
            } else {
                const maxM = Math.max(list[0].media || 10, 1);
                rankCont.innerHTML = list.map((item, idx) => {
                    const pct = Math.min(100, Math.max(12, Math.round((item.media / maxM) * 100)));
                    return `
                        <div class="wrp-top5-row ${idx === 0 ? 'is-first' : ''}" style="animation-delay:${idx * 75}ms">
                            <span class="wrp-top5-idx">0${idx + 1}</span>
                            <div class="wrp-top5-main">
                                <div class="wrp-top5-head">
                                    <span class="wrp-top5-name" title="${esc(item.name)}">${esc(item.name)}</span>
                                    <span class="wrp-top5-cnt">${item.count}v</span>
                                </div>
                                <div class="wrp-top5-bar">
                                    <div class="wrp-top5-bar-fill" data-target-w="${pct}%" style="width:0%"></div>
                                </div>
                            </div>
                            <span class="wrp-top5-score">${Number(item.media).toFixed(2)}</span>
                        </div>
                    `;
                }).join('');
            }
        }

        // Slide 6: Presenza & Assenze
        setTxt('wrp-presenza-pct', `${Number(a.presenza_pct ?? 100).toFixed(1)}%`);
        setTxt('wrp-att-hours-lbl', `${a.ore_perse || 0}h perse su ${a.monte_ore || 1056}h`);
        setTxt('recap-tot-assenze', a.giorni || 0);
        setTxt('recap-ritardi', a.ritardi || 0);
        setTxt('recap-uscite', a.uscite || 0);
        setTxt('recap-phrase-assenze', a.phrase || '');

        // Slide 7: Impegno & Argomenti
        setTxt('recap-tot-argomenti', s.tot_argomenti || 0);
        setTxt('recap-tot-compiti', s.tot_compiti || 0);
        setTxt('recap-tot-studio', s.tot_studio || 0);
        setTxt('wrp-tot-agenda', s.tot_agenda || 0);
        setTxt('recap-phrase-argomenti', s.phrase || '');

        // Slide 8: Termometro Note
        setTxt('recap-tot-note', n.total || 0);
        setTxt('wrp-note-rank-ico', n.rank_icon || '🌟');
        setTxt('wrp-note-rank-name', n.rank_name || 'Meraviglioso');
        setTxt('wrp-note-rank-range', n.rank_range || '0 note');
        setTxt('recap-phrase-note', n.phrase || '');

        // Slide 9: Archetipo
        const s9 = byId('recap-slide-9');
        if (s9) s9.setAttribute('data-arch', arch.palette || 'lime');
        setTxt('wrp-arch-kicker', arch.kicker || `Archetipo ${yearShort}`);
        const crestEl = byId('wrp-arch-crest');
        if (crestEl) crestEl.innerHTML = ARCHETYPE_SVGS[arch.emblem] || ARCHETYPE_SVGS.spark;
        setTxt('wrp-arch-title', arch.title || 'L\'Esploratore');
        setTxt('wrp-arch-desc', arch.description || '');
        const traitsEl = byId('wrp-arch-traits');
        if (traitsEl) {
            const traits = Array.isArray(arch.traits) ? arch.traits : [];
            traitsEl.innerHTML = traits.map(t => `<span class="wrp-arch-trait">${esc(t)}</span>`).join('');
        }

        // Slide 10: Finale
        setTxt('recap-finale-title', fin.title || 'Un anno da ricordare.');
        setTxt('wrp-fp-name', st.name || 'Studente');
        setTxt('wrp-fp-arch', arch.title || 'Wrapped');
        setTxt('recap-fs-media', (Number(v.media_globale) || 0).toFixed(2));
        setTxt('recap-fs-voti', v.total || 0);
        setTxt('wrp-fp-presenza', `${Math.round(Number(a.presenza_pct ?? 100))}%`);

        const fpTop3 = byId('wrp-fp-top3');
        if (fpTop3) {
            const top3 = (Array.isArray(m.top_5) ? m.top_5 : []).slice(0, 3);
            if (!top3.length) {
                fpTop3.innerHTML = `<div class="wrp-fp-top3-row"><span class="wrp-fp-top3-name" style="opacity:0.55">Nessuna materia valutata</span></div>`;
            } else {
                fpTop3.innerHTML = top3.map((item, idx) => `
                    <div class="wrp-fp-top3-row">
                        <span class="wrp-fp-top3-num">${idx + 1}</span>
                        <span class="wrp-fp-top3-name">${esc(item.name)}</span>
                        <span class="wrp-fp-top3-val">${Number(item.media).toFixed(2)}</span>
                    </div>
                `).join('');
            }
        }

        // Aggiorna anche le pillole anteprima sul banner Dashboard
        setTxt('wb-media-preview', (Number(v.media_globale) || 0) > 0 ? Number(v.media_globale).toFixed(2) : '—');
        setTxt('wb-assenze-preview', `${a.giorni || 0} ass.`);
    }

    // ── Motore Story Player (rAF Progress + Pause/Hold + Slide Animations) ──
    function stopProgressLoop() {
        if (state.rafId) {
            cancelAnimationFrame(state.rafId);
            state.rafId = null;
        }
    }

    function clearThermoTimers() {
        state.thermoTimers.forEach(t => clearTimeout(t));
        state.thermoTimers = [];
    }

    function updatePauseButtonUI() {
        const btn = byId('recap-pause-btn');
        if (!btn) return;
        const icon = btn.querySelector('i');
        if (icon) {
            icon.className = state.isPaused ? 'fa-solid fa-play' : 'fa-solid fa-pause';
        }
        btn.setAttribute('aria-label', state.isPaused ? 'Riprendi riproduzione' : 'Metti in pausa');
    }

    function updateDesktopArrows() {
        const prev = byId('wrp-desktop-prev');
        const next = byId('wrp-desktop-next');
        if (prev) prev.disabled = state.currentSlide <= 0;
        if (next) next.disabled = state.currentSlide >= TOTAL_SLIDES - 1;
    }

    function tickProgress(ts) {
        if (!state.isOpen) return;
        const dur = SLIDE_DURATIONS[state.currentSlide] || 0;
        if (dur <= 0) {
            const bar = byId(`recap-bar-${state.currentSlide}`);
            if (bar) bar.style.width = '100%';
            return;
        }

        if (!state.lastFrameTs) state.lastFrameTs = ts;
        const dt = Math.min(100, ts - state.lastFrameTs);
        state.lastFrameTs = ts;

        if (!state.isPaused && !state.isHolding) {
            state.elapsedMs += dt;
            const pct = Math.min(100, (state.elapsedMs / dur) * 100);
            const bar = byId(`recap-bar-${state.currentSlide}`);
            if (bar) bar.style.width = `${pct}%`;

            if (state.elapsedMs >= dur) {
                if (state.currentSlide < TOTAL_SLIDES - 1) {
                    showRecapSlide(state.currentSlide + 1);
                    return;
                }
            }
        }
        state.rafId = requestAnimationFrame(tickProgress);
    }

    function triggerSlideVisuals(index) {
        clearThermoTimers();
        const w = state.payload;
        if (!w) return;

        if (index === 1) {
            animateNumber(byId('recap-tot-voti'), w.voti?.total || 0, { duration: 900 });
            const fill = byId('wrp-split-fill');
            if (fill) {
                fill.style.width = '0%';
                requestAnimationFrame(() => requestAnimationFrame(() => {
                    fill.style.width = `${w.voti?.sufficienza_pct || 0}%`;
                }));
            }
        }

        if (index === 2) {
            const media = Number(w.voti?.media_globale) || 0;
            animateNumber(byId('recap-media-glob'), media, { decimals: 2, duration: 1100 });
            const ring = byId('wrp-ring-fg');
            if (ring) {
                ring.style.strokeDasharray = `${RING_CIRCUMFERENCE}`;
                ring.style.strokeDashoffset = `${RING_CIRCUMFERENCE}`;
                const targetOffset = RING_CIRCUMFERENCE * (1 - Math.max(0, Math.min(10, media)) / 10);
                requestAnimationFrame(() => requestAnimationFrame(() => {
                    ring.style.strokeDashoffset = `${targetOffset}`;
                }));
            }
        }

        if (index === 4 && w.materie?.top) {
            animateNumber(byId('recap-top-media'), w.materie.top.media, { decimals: 2, duration: 900 });
        }

        if (index === 5) {
            const bars = document.querySelectorAll('#recap-ranking-materie .wrp-top5-bar-fill');
            bars.forEach(b => { b.style.width = '0%'; });
            requestAnimationFrame(() => requestAnimationFrame(() => {
                bars.forEach(b => { b.style.width = b.dataset.targetW || '0%'; });
            }));
        }

        if (index === 6) {
            const pct = Number(w.assenze?.presenza_pct ?? 100);
            animateNumber(byId('wrp-presenza-pct'), pct, { decimals: 1, suffix: '%', duration: 950 });
            const attFill = byId('wrp-att-fill');
            if (attFill) {
                attFill.style.width = '0%';
                requestAnimationFrame(() => requestAnimationFrame(() => {
                    attFill.style.width = `${Math.max(0, Math.min(100, pct))}%`;
                }));
            }
        }

        if (index === 7) {
            animateNumber(byId('recap-tot-argomenti'), w.studio?.tot_argomenti || 0, { duration: 950 });
        }

        if (index === 8) {
            animateNumber(byId('recap-tot-note'), w.note?.total || 0, { duration: 750 });
            const targetLevel = Math.max(1, Math.min(7, Number(w.note?.level) || 1));
            const fillEl = byId('recap-thermo-fill');

            for (let lvl = 1; lvl <= 7; lvl++) {
                const row = byId(`wrp-thermo-row-${lvl}`);
                if (row) row.classList.remove('is-reached', 'is-current');
            }
            if (fillEl) {
                fillEl.style.transition = 'none';
                fillEl.style.height = '0%';
            }

            const tStart = setTimeout(() => {
                const pct = targetLevel === 1 ? 0 : ((targetLevel - 1) / 6) * 100;
                const animMs = prefersReducedMotion() ? 0 : (targetLevel === 1 ? 0 : 280 + (targetLevel - 1) * 200);
                if (fillEl) {
                    fillEl.style.transition = animMs > 0 ? `height ${animMs}ms cubic-bezier(0.16,1,0.3,1)` : 'none';
                    fillEl.style.height = `${pct}%`;
                }
                for (let lvl = 1; lvl <= targetLevel; lvl++) {
                    const isTop = lvl === targetLevel;
                    const delay = animMs === 0 ? 0 : (targetLevel <= 1 ? 0 : ((lvl - 1) / (targetLevel - 1)) * animMs * 0.85);
                    const tRow = setTimeout(() => {
                        const row = byId(`wrp-thermo-row-${lvl}`);
                        if (row) {
                            row.classList.add('is-reached');
                            if (isTop) row.classList.add('is-current');
                        }
                    }, delay);
                    state.thermoTimers.push(tRow);
                }
            }, 90);
            state.thermoTimers.push(tStart);
        }

        if (index === 10 && !prefersReducedMotion()) {
            fireFinaleConfetti();
        }
    }

    function fireFinaleConfetti() {
        if (typeof window.confetti !== 'function') return;
        try {
            window.confetti({
                particleCount: 55,
                spread: 68,
                origin: { y: 0.72 },
                colors: ['#c8ff2e', '#1ed760', '#38bdf8', '#ff4d3d', '#facc15'],
                zIndex: 25000,
                disableForReducedMotion: true,
            });
        } catch (e) {}
    }

    function showRecapSlide(index) {
        if (index < 0 || index >= TOTAL_SLIDES) return;
        stopProgressLoop();
        state.currentSlide = index;
        state.elapsedMs = 0;
        state.lastFrameTs = 0;

        const overlay = byId('recap-overlay');
        const stage = byId('wrp-stage');

        for (let i = 0; i < TOTAL_SLIDES; i++) {
            const sl = byId(`recap-slide-${i}`);
            if (sl) sl.classList.toggle('active', i === index);
            const bar = byId(`recap-bar-${i}`);
            if (bar) bar.style.width = i < index ? '100%' : (i === index && SLIDE_DURATIONS[i] === 0 ? '100%' : '0%');
        }

        const activeSlide = byId(`recap-slide-${index}`);
        const hudMode = activeSlide ? (activeSlide.getAttribute('data-hud') || 'light') : 'light';
        if (stage) {
            stage.setAttribute('data-hud', hudMode);
            stage.setAttribute('data-slide', String(index));
        }
        if (overlay) {
            overlay.setAttribute('data-hud', hudMode);
            if (activeSlide) {
                overlay.style.setProperty('--wrp-backdrop', activeSlide.getAttribute('data-backdrop') || '#09090d');
            }
        }

        updateDesktopArrows();
        triggerSlideVisuals(index);

        if (SLIDE_DURATIONS[index] > 0) {
            state.rafId = requestAnimationFrame(tickProgress);
        }
    }

    function togglePause() {
        state.isPaused = !state.isPaused;
        state.lastFrameTs = 0;
        updatePauseButtonUI();
    }

    function closeRecap() {
        state.isOpen = false;
        state.isPaused = false;
        state.isHolding = false;
        stopProgressLoop();
        clearThermoTimers();
        if (state.holdTimer) clearTimeout(state.holdTimer);

        const overlay = byId('recap-overlay');
        const stage = byId('wrp-stage');
        if (overlay) overlay.classList.remove('active');
        if (stage) stage.classList.remove('is-holding');
        document.body.style.overflow = '';
    }

    async function initRecap() {
        bindWrappedListeners();

        const overlay = byId('recap-overlay');
        const loader = byId('wrp-loader');
        if (!overlay) return;

        state.isOpen = true;
        state.isPaused = false;
        state.isHolding = false;
        updatePauseButtonUI();

        overlay.classList.add('active');
        document.body.style.overflow = 'hidden';
        if (loader) loader.classList.add('is-visible');

        let wrappedPayload = null;
        try {
            wrappedPayload = await fetchWrappedFromDB();
        } catch (err) {
            console.warn('[Wrapped] Fallback locale:', err);
            if (window.State && window.State.data) {
                wrappedPayload = buildOfflineFallback(window.State.data);
            }
        }

        if (!state.isOpen) return;
        if (loader) loader.classList.remove('is-visible');

        if (!wrappedPayload) {
            closeRecap();
            if (typeof window.showToast === 'function') {
                window.showToast('Sincronizza prima il registro per aprire il Wrapped.', 'error');
            }
            return;
        }

        state.payload = wrappedPayload;
        populateWrappedDOM(wrappedPayload);
        showRecapSlide(0);
    }

    // ── HD Share Card Renderer (3 temi Spotify-style selezionabili) ─────────
    function populateShareCardDOM(w, themeKey) {
        const inner = byId('wsc-inner');
        const art = byId('wsc-art');
        if (!inner || !w) return;

        const theme = WSC_ART_MAP[themeKey] ? themeKey : 'lime';
        inner.setAttribute('data-wsc-theme', theme);
        if (art) art.innerHTML = WSC_ART_MAP[theme].svg;

        const meta = w.meta || {};
        const st = w.student || {};
        const v = w.voti || {};
        const m = w.materie || {};
        const a = w.assenze || {};
        const arch = w.archetype || {};

        const yearShort = meta.year_short || String(new Date().getFullYear());
        setTxt('wsc-year-pill', meta.school_year || `${Number(yearShort) - 1}/${yearShort}`);
        setTxt('wsc-arch-tag', (arch.kicker || `ARCHETIPO ${yearShort}`).toUpperCase());
        setTxt('wsc-name', st.name || 'Studente');
        setTxt('wsc-arch-name', arch.title || 'L\'Esploratore');

        setTxt('wsc-media', (Number(v.media_globale) || 0).toFixed(2));
        setTxt('wsc-voti', v.total || 0);
        setTxt('wsc-presenza', `${Math.round(Number(a.presenza_pct ?? 100))}%`);

        const topList = byId('wsc-top-list');
        if (topList) {
            const top3 = (Array.isArray(m.top_5) ? m.top_5 : []).slice(0, 3);
            if (!top3.length) {
                topList.innerHTML = `<div class="wsc-top-item"><span class="wsc-top-name" style="opacity:0.6">Nessuna materia registrata</span></div>`;
            } else {
                topList.innerHTML = top3.map((item, idx) => `
                    <div class="wsc-top-item">
                        <span class="wsc-top-num">0${idx + 1}</span>
                        <span class="wsc-top-name">${esc(item.name)}</span>
                        <span class="wsc-top-med">${Number(item.media).toFixed(2)}</span>
                    </div>
                `).join('');
            }
        }

        setTxt('wsc-best-month', v.best_month ? `${v.best_month.label} (${Number(v.best_month.avg).toFixed(2)})` : '—');
        setTxt('wsc-streak', v.longest_streak ? `${v.longest_streak} voti di fila` : '—');
        setTxt('wsc-footer-year', `WRAPPED ${yearShort}`);
    }

    async function renderShareCardPng(themeKey) {
        if (typeof window.html2canvas === 'undefined') {
            throw new Error('html2canvas non caricato');
        }
        const theme = WSC_ART_MAP[themeKey] ? themeKey : 'lime';
        populateShareCardDOM(state.payload, theme);

        const cardWrap = byId('wrapped-share-card');
        const inner = byId('wsc-inner');
        if (!cardWrap || !inner) throw new Error('Template share card mancante');

        cardWrap.style.left = '-9999px';
        cardWrap.style.visibility = 'visible';

        await new Promise(r => setTimeout(r, 80));

        const canvas = await window.html2canvas(inner, {
            scale: 3,
            useCORS: true,
            allowTaint: true,
            backgroundColor: WSC_ART_MAP[theme].bgColor,
            logging: false,
        });

        const dataUrl = canvas.toDataURL('image/png');
        const blob = await (await fetch(dataUrl)).blob();
        const nowY = new Date();
        const fallbackYr = String(nowY.getMonth() >= 8 ? nowY.getFullYear() + 1 : nowY.getFullYear());
        const yearShort = state.payload?.meta?.year_short || fallbackYr;
        const file = new File([blob], `edutrack-wrapped-${yearShort}.png`, { type: 'image/png' });
        return { dataUrl, file, filename: `edutrack-wrapped-${yearShort}.png` };
    }

    async function shareWrapped() {
        if (!state.payload) return;
        const btn = byId('recap-share-btn');
        if (btn) {
            btn.classList.add('loading');
            btn.innerHTML = '<i class="fa-solid fa-spinner fa-spin" aria-hidden="true"></i> Genero…';
        }
        try {
            state.activeShareTheme = 'lime';
            const result = await renderShareCardPng(state.activeShareTheme);
            showShareModal(result);
        } catch (err) {
            console.error('[Wrapped] Share error:', err);
            if (typeof window.showToast === 'function') {
                window.showToast('Errore nella generazione della card. Riprova!', 'error');
            }
        } finally {
            if (btn) {
                btn.classList.remove('loading');
                btn.innerHTML = '<i class="fa-solid fa-share-nodes" aria-hidden="true"></i> Condividi Card';
            }
        }
    }

    function showShareModal(initial) {
        byId('wsi-modal-overlay')?.remove();

        let currentAsset = initial;
        const canNativeShare = !!(navigator.share && navigator.canShare && navigator.canShare({ files: [initial.file] }));

        const overlay = document.createElement('div');
        overlay.className = 'wsi-modal-overlay';
        overlay.id = 'wsi-modal-overlay';
        overlay.setAttribute('role', 'dialog');
        overlay.setAttribute('aria-modal', 'true');
        overlay.setAttribute('aria-label', 'Condividi la tua card EduTrack Wrapped');

        overlay.innerHTML = `
            <div class="wsi-modal">
                <div class="wsi-modal-title">La tua Card Wrapped</div>
                <div class="wsi-theme-picker" role="group" aria-label="Stile card">
                    <button type="button" class="wsi-swatch is-active" data-wsc-pick="lime">
                        <span class="wsi-swatch-dot" style="background:#c8ff2e"></span> Midnight
                    </button>
                    <button type="button" class="wsi-swatch" data-wsc-pick="cobalt">
                        <span class="wsi-swatch-dot" style="background:#3b82f6"></span> Cobalt
                    </button>
                    <button type="button" class="wsi-swatch" data-wsc-pick="cream">
                        <span class="wsi-swatch-dot" style="background:#f6efe2;border:1px solid #a8a29e"></span> Cream
                    </button>
                </div>
                <div class="wsi-modal-img-wrap" id="wsi-img-wrap">
                    <img id="wsi-preview-img" src="${initial.dataUrl}" alt="EduTrack Wrapped Card" />
                </div>
                <div class="wsi-btn-row">
                    ${canNativeShare ? `<button type="button" class="wsi-btn wsi-btn-native" id="wsi-btn-share"><i class="fa-solid fa-share-nodes" aria-hidden="true"></i> Condividi</button>` : ''}
                    <button type="button" class="wsi-btn wsi-btn-download" id="wsi-btn-download"><i class="fa-solid fa-download" aria-hidden="true"></i> Salva PNG</button>
                    <button type="button" class="wsi-btn wsi-btn-close" id="wsi-btn-close"><i class="fa-solid fa-xmark" aria-hidden="true"></i> Chiudi</button>
                </div>
            </div>
        `;
        document.body.appendChild(overlay);

        overlay.querySelectorAll('[data-wsc-pick]').forEach(sw => {
            sw.addEventListener('click', async () => {
                const picked = sw.getAttribute('data-wsc-pick');
                if (!picked || picked === state.activeShareTheme) return;
                state.activeShareTheme = picked;
                overlay.querySelectorAll('[data-wsc-pick]').forEach(b => b.classList.toggle('is-active', b === sw));
                const wrap = byId('wsi-img-wrap');
                const img = byId('wsi-preview-img');
                if (wrap) wrap.classList.add('is-rendering');
                try {
                    const nextAsset = await renderShareCardPng(picked);
                    currentAsset = nextAsset;
                    if (img) img.src = nextAsset.dataUrl;
                } catch (e) {
                    console.warn('[Wrapped] Theme switch failed:', e);
                } finally {
                    if (wrap) wrap.classList.remove('is-rendering');
                }
            });
        });

        byId('wsi-btn-download')?.addEventListener('click', () => {
            const a = document.createElement('a');
            a.href = currentAsset.dataUrl;
            a.download = currentAsset.filename;
            document.body.appendChild(a);
            a.click();
            document.body.removeChild(a);
        });

        byId('wsi-btn-share')?.addEventListener('click', async () => {
            try {
                await navigator.share({
                    title: 'Il mio EduTrack Wrapped',
                    text: 'Ecco il mio Anno Wrapped su EduTrack!',
                    files: [currentAsset.file],
                });
            } catch (e) {
                if (e && e.name !== 'AbortError') console.error('[Wrapped] Native share error:', e);
            }
        });

        byId('wsi-btn-close')?.addEventListener('click', () => overlay.remove());
        overlay.addEventListener('click', e => { if (e.target === overlay) overlay.remove(); });
    }

    // ── Event Binding (Tap, Hold-to-Pause, Keyboard, Secret Preview) ────────
    function bindHoldZone(zoneEl, onTap) {
        if (!zoneEl) return;
        const stage = byId('wrp-stage');

        const startHold = (e) => {
            if (e.button && e.button !== 0) return;
            state.suppressNextClick = false;
            if (state.holdTimer) clearTimeout(state.holdTimer);
            state.holdTimer = setTimeout(() => {
                state.isHolding = true;
                state.suppressNextClick = true;
                if (stage) stage.classList.add('is-holding');
            }, 180);
        };

        const endHold = () => {
            if (state.holdTimer) {
                clearTimeout(state.holdTimer);
                state.holdTimer = null;
            }
            if (state.isHolding) {
                state.isHolding = false;
                state.lastFrameTs = 0;
                if (stage) stage.classList.remove('is-holding');
            }
        };

        zoneEl.addEventListener('pointerdown', startHold);
        zoneEl.addEventListener('pointerup', endHold);
        zoneEl.addEventListener('pointercancel', endHold);
        zoneEl.addEventListener('pointerleave', endHold);
        zoneEl.addEventListener('click', (e) => {
            e.stopPropagation();
            if (state.suppressNextClick) {
                state.suppressNextClick = false;
                return;
            }
            onTap();
        });
    }

    function bindWrappedListeners() {
        if (state.listenersBound) return;
        state.listenersBound = true;

        byId('recap-close')?.addEventListener('click', e => { e.stopPropagation(); closeRecap(); });
        byId('recap-pause-btn')?.addEventListener('click', e => { e.stopPropagation(); togglePause(); });
        byId('recap-restart')?.addEventListener('click', e => {
            e.stopPropagation();
            state.isPaused = false;
            updatePauseButtonUI();
            showRecapSlide(0);
        });
        byId('recap-share-btn')?.addEventListener('click', e => { e.stopPropagation(); shareWrapped(); });

        byId('wrp-desktop-prev')?.addEventListener('click', e => {
            e.stopPropagation();
            if (state.currentSlide > 0) showRecapSlide(state.currentSlide - 1);
        });
        byId('wrp-desktop-next')?.addEventListener('click', e => {
            e.stopPropagation();
            if (state.currentSlide < TOTAL_SLIDES - 1) showRecapSlide(state.currentSlide + 1);
        });

        bindHoldZone(byId('recap-nav-prev'), () => {
            if (state.currentSlide > 0) showRecapSlide(state.currentSlide - 1);
        });
        bindHoldZone(byId('recap-nav-next'), () => {
            if (state.currentSlide < TOTAL_SLIDES - 1) showRecapSlide(state.currentSlide + 1);
        });

        byId('recap-btn-mobile')?.addEventListener('click', () => initRecap());

        byId('wrapped-banner')?.addEventListener('keydown', (e) => {
            if ((e.key === 'Enter' || e.key === ' ') && getWrappedPhase() === 'active') {
                e.preventDefault();
                initRecap();
            }
        });

        // Keyboard controls + sequenza segreta "wrapped" per anteprima rapida in qualsiasi mese
        let secretBuf = '';
        document.addEventListener('keydown', e => {
            const shareModal = byId('wsi-modal-overlay');
            if (shareModal && e.key === 'Escape') {
                e.preventDefault();
                shareModal.remove();
                return;
            }

            if (state.isOpen) {
                if (e.key === 'ArrowRight') {
                    e.preventDefault();
                    if (state.currentSlide < TOTAL_SLIDES - 1) showRecapSlide(state.currentSlide + 1);
                } else if (e.key === 'ArrowLeft') {
                    e.preventDefault();
                    if (state.currentSlide > 0) showRecapSlide(state.currentSlide - 1);
                } else if (e.key === ' ') {
                    e.preventDefault();
                    togglePause();
                } else if (e.key === 'Escape') {
                    e.preventDefault();
                    closeRecap();
                }
                return;
            }

            // Sequenza segreta fuori da input/textarea per aprire Wrapped in anteprima tutto l'anno
            const tag = (e.target && e.target.tagName) ? e.target.tagName.toLowerCase() : '';
            if (tag === 'input' || tag === 'textarea' || tag === 'select' || e.target?.isContentEditable) return;
            if (e.key && e.key.length === 1 && !e.ctrlKey && !e.metaKey && !e.altKey) {
                secretBuf = (secretBuf + e.key.toLowerCase()).slice(-7);
                if (secretBuf === 'wrapped') {
                    secretBuf = '';
                    initRecap();
                }
            }
        });
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', () => {
            bindWrappedListeners();
            initWrappedVisibility();
        });
    } else {
        bindWrappedListeners();
        initWrappedVisibility();
    }

    // Esposizione globale compatibile con script.js e onclick inline
    window.getWrappedPhase = getWrappedPhase;
    window._daysUntilWrapped = _daysUntilWrapped;
    window.initWrappedVisibility = initWrappedVisibility;
    window.updateWrappedBannerPreview = updateWrappedBannerPreview;
    window.initRecap = initRecap;
    window.closeRecap = closeRecap;
    window.shareWrapped = shareWrapped;
})();
