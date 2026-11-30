"""
Modulo Console Admin generato e servito ESCLUSIVAMENTE lato server dopo verifica
crittografica della sessione di Lorenzo Ruscica (_is_authenticated_admin_owner).

Nessun altro utente riceve mai questo JS, questo HTML o questo CSS:
nel DOM pubblico di index.html e in static/script.js non esiste alcun elemento
nascosto né alcuna regola CSS attivabile da DevTools.
"""

ADMIN_CONSOLE_JS = r"""
(() => {
    if (window.__edutrackAdminMounted) return;
    window.__edutrackAdminMounted = true;

    const $ = id => document.getElementById(id);

    // 1. Inietta lo stile scoped SOLO nella sessione autorizzata
    const styleEl = document.createElement('style');
    styleEl.id = 'adm-console-styles';
    styleEl.textContent = `
        #view-admin-db h2, #view-admin-db h3 { text-wrap: balance; }
        #view-admin-db p { text-wrap: pretty; }
        .adm-mode-bar {
            display: flex;
            flex-wrap: wrap;
            gap: 10px;
            margin-bottom: 16px;
        }
        .adm-mode-btn {
            min-block-size: 44px;
            padding: 10px 18px;
            border-radius: 12px;
            border: 1px solid var(--c-border);
            background: var(--c-surface);
            color: var(--c-muted);
            font-family: inherit;
            font-size: 0.9rem;
            font-weight: 800;
            cursor: pointer;
            display: inline-flex;
            align-items: center;
            gap: 9px;
            transition: background 0.15s, color 0.15s, border-color 0.15s;
        }
        .adm-mode-btn.is-active {
            background: var(--c-primary);
            border-color: var(--c-primary);
            color: #fff;
            box-shadow: 0 6px 18px rgba(37, 99, 235, 0.28);
        }
        .adb-kpi-strip {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(175px, 1fr));
            gap: 12px;
            margin-bottom: 16px;
        }
        .adb-kpi {
            background: var(--c-surface);
            border: 1px solid var(--c-border);
            border-radius: 14px;
            padding: 14px 16px;
        }
        .adb-kpi-lbl {
            font-size: 0.73rem;
            font-weight: 800;
            text-transform: uppercase;
            letter-spacing: 0.04em;
            color: var(--c-muted);
        }
        .adb-kpi-val {
            font-size: 1.4rem;
            font-weight: 900;
            color: var(--c-text);
            margin-top: 4px;
        }
        .adb-kpi-sub {
            font-size: 0.76rem;
            color: var(--c-muted);
            margin-top: 2px;
        }
        .adb-split {
            display: grid;
            grid-template-columns: 350px minmax(0, 1fr);
            gap: 16px;
            align-items: start;
        }
        .adb-panel {
            background: var(--c-surface);
            border: 1px solid var(--c-border);
            border-radius: 16px;
            overflow: hidden;
        }
        .adb-toolbar {
            padding: 14px;
            border-bottom: 1px solid var(--c-border);
        }
        .adb-search-row {
            display: flex;
            gap: 8px;
        }
        .adb-search-input {
            flex: 1;
            min-inline-size: 0;
            min-block-size: 44px;
            background: var(--c-surface-2);
            border: 1px solid var(--c-border);
            border-radius: 10px;
            padding: 0 12px;
            color: var(--c-text);
            font-family: inherit;
            font-size: 0.9rem;
        }
        .adb-icon-btn {
            min-inline-size: 44px;
            min-block-size: 44px;
            border-radius: 10px;
            border: 1px solid var(--c-border);
            background: var(--c-surface-2);
            color: var(--c-text);
            cursor: pointer;
            display: inline-flex;
            align-items: center;
            justify-content: center;
            flex-shrink: 0;
        }
        .adb-list {
            max-height: 68vh;
            overflow-y: auto;
            padding: 8px;
        }
        .adb-stu-btn {
            width: 100%;
            min-block-size: 54px;
            background: transparent;
            border: 1px solid transparent;
            border-radius: 12px;
            padding: 10px 12px;
            color: var(--c-text);
            font-family: inherit;
            text-align: left;
            cursor: pointer;
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 10px;
            margin-bottom: 4px;
            transition: background 0.15s, border-color 0.15s;
        }
        .adb-stu-btn:hover { background: var(--c-surface-2); }
        .adb-stu-btn.is-selected {
            background: var(--c-primary-l);
            border-color: var(--c-primary);
        }
        .adb-stu-name {
            font-weight: 800;
            font-size: 0.9rem;
            display: block;
            overflow-wrap: break-word;
        }
        .adb-stu-sub {
            font-size: 0.74rem;
            color: var(--c-muted);
            display: block;
            margin-top: 2px;
        }
        .adb-badge-kb {
            font-size: 0.72rem;
            font-weight: 700;
            padding: 3px 8px;
            border-radius: 6px;
            background: var(--c-surface-2);
            border: 1px solid var(--c-border);
            color: var(--c-muted);
            white-space: nowrap;
            flex-shrink: 0;
        }
        .adb-mobile-back {
            display: none;
            width: 100%;
            min-block-size: 46px;
            border: none;
            border-bottom: 1px solid var(--c-border);
            background: var(--c-surface-2);
            color: var(--c-primary);
            font-family: inherit;
            font-size: 0.9rem;
            font-weight: 800;
            padding: 10px 16px;
            text-align: left;
            cursor: pointer;
            align-items: center;
            gap: 8px;
        }
        .adb-hero {
            padding: 18px;
            border-bottom: 1px solid var(--c-border);
            display: flex;
            flex-wrap: wrap;
            align-items: center;
            gap: 14px;
        }
        .adb-avatar {
            width: 54px;
            height: 54px;
            border-radius: 14px;
            background: var(--c-primary);
            color: #fff;
            font-weight: 800;
            font-size: 1.3rem;
            display: flex;
            align-items: center;
            justify-content: center;
            overflow: hidden;
            flex-shrink: 0;
        }
        .adb-avatar img { width: 100%; height: 100%; object-fit: cover; }
        .adb-tabs {
            display: flex;
            overflow-x: auto;
            scroll-snap-type: inline proximity;
            border-bottom: 1px solid var(--c-border);
            background: var(--c-surface-2);
            scrollbar-width: none;
        }
        .adb-tabs::-webkit-scrollbar { display: none; }
        .adb-tab {
            flex: none;
            scroll-snap-align: start;
            position: relative;
            min-block-size: 44px;
            padding: 10px 15px;
            border: none;
            background: transparent;
            color: var(--c-muted);
            font-family: inherit;
            font-size: 0.84rem;
            font-weight: 700;
            cursor: pointer;
            display: inline-flex;
            align-items: center;
            gap: 7px;
            white-space: nowrap;
        }
        .adb-tab[aria-selected="true"] { color: var(--c-primary); }
        .adb-tab[aria-selected="true"]::after {
            content: "";
            position: absolute;
            inset: auto 0 0;
            border-block-end: 3px solid var(--c-primary);
        }
        .adb-tab-cnt {
            font-size: 0.7rem;
            padding: 1px 6px;
            border-radius: 999px;
            background: rgba(128, 128, 160, 0.16);
            color: var(--c-text);
        }
        .adb-panel-body { padding: 16px; }
        .adb-note-card {
            background: rgba(239, 68, 68, 0.08);
            border: 1px solid rgba(239, 68, 68, 0.32);
            border-left: 4px solid #ef4444;
            border-radius: 12px;
            padding: 14px 16px;
            margin-bottom: 14px;
            line-height: 1.5;
            font-size: 0.9rem;
        }
        .adb-table-wrap {
            overflow: auto;
            max-inline-size: 100%;
            max-block-size: min(540px, 68vh);
            container-type: inline-size;
            border: 1px solid var(--c-border);
            border-radius: 12px;
        }
        .adb-table {
            width: 100%;
            border-collapse: separate;
            border-spacing: 0;
            font-size: 0.85rem;
        }
        .adb-table thead { position: sticky; inset-block-start: 0; z-index: 2; }
        .adb-table thead th {
            background: var(--c-surface-2);
            color: var(--c-muted);
            font-size: 0.73rem;
            font-weight: 800;
            text-transform: uppercase;
            padding: 10px 12px;
            text-align: left;
            border-bottom: 1px solid var(--c-border);
            white-space: nowrap;
        }
        .adb-table tbody th, .adb-table tbody td {
            padding: 10px 12px;
            border-bottom: 1px solid var(--c-border);
            text-align: left;
            vertical-align: top;
        }
        .adb-table tbody th {
            position: sticky;
            inset-inline-start: 0;
            z-index: 1;
            background: var(--c-surface);
            font-weight: 700;
        }
        @container (width < 560px) {
            .adb-table, .adb-table thead, .adb-table tbody, .adb-table tr, .adb-table th, .adb-table td { display: block; }
            .adb-table thead { display: none; }
            .adb-table tbody tr {
                margin: 8px;
                border: 1px solid var(--c-border);
                border-radius: 10px;
                overflow: hidden;
            }
            .adb-table tbody th { position: static; background: var(--c-surface-2); }
            .adb-table td:nth-child(2)::before { content: var(--label-2, "") ": "; font-weight: 700; color: var(--c-muted); }
            .adb-table td:nth-child(3)::before { content: var(--label-3, "") ": "; font-weight: 700; color: var(--c-muted); }
            .adb-table td:nth-child(4)::before { content: var(--label-4, "") ": "; font-weight: 700; color: var(--c-muted); }
            .adb-table td:nth-child(5)::before { content: var(--label-5, "") ": "; font-weight: 700; color: var(--c-muted); }
        }
        @media (max-width: 900px) {
            .adb-split { grid-template-columns: 1fr; }
            .adb-list { max-height: 62vh; }
            #adm-subview-db.is-mobile-detail #adb-master-pane { display: none; }
            #adm-subview-db:not(.is-mobile-detail) #adb-detail-pane { display: none; }
            .adb-mobile-back { display: flex; }
        }

        /* Modulo Push Broadcast integrato */
        .adm-push-card {
            max-width: 680px;
            background: var(--c-surface);
            border: 1px solid var(--c-border);
            border-radius: 18px;
            padding: 24px;
        }
        .adm-push-preview {
            background: var(--c-surface-2);
            border: 1px solid var(--c-border);
            border-radius: 14px;
            padding: 14px 16px;
            display: flex;
            gap: 12px;
            align-items: flex-start;
            margin-bottom: 20px;
        }
        .adm-push-preview img {
            width: 42px;
            height: 42px;
            border-radius: 10px;
            flex-shrink: 0;
        }
        .adm-field { margin-bottom: 16px; }
        .adm-label {
            display: block;
            font-size: 0.82rem;
            font-weight: 800;
            color: var(--c-text);
            margin-bottom: 6px;
        }
        .adm-input, .adm-textarea, .adm-select {
            width: 100%;
            min-block-size: 44px;
            background: var(--c-surface-2);
            border: 1px solid var(--c-border);
            border-radius: 10px;
            padding: 10px 13px;
            color: var(--c-text);
            font-family: inherit;
            font-size: 0.92rem;
        }
        .adm-textarea { min-block-size: 96px; resize: vertical; }
        .adm-grid-2 {
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 12px;
            margin-bottom: 18px;
        }
        @media (max-width: 640px) {
            .adm-grid-2 { grid-template-columns: 1fr; }
            .adm-push-card { padding: 18px; }
        }
        .adm-submit-btn {
            width: 100%;
            min-block-size: 48px;
            border: none;
            border-radius: 12px;
            background: linear-gradient(135deg, #2563eb, #1d4ed8);
            color: #fff;
            font-family: inherit;
            font-size: 0.96rem;
            font-weight: 800;
            cursor: pointer;
            display: inline-flex;
            align-items: center;
            justify-content: center;
            gap: 10px;
        }
        .adm-submit-btn.is-confirming {
            background: linear-gradient(135deg, #f59e0b, #d97706);
        }
        .adm-submit-btn:disabled { opacity: 0.6; cursor: not-allowed; }
        .adm-banner {
            padding: 12px 14px;
            border-radius: 10px;
            font-size: 0.86rem;
            font-weight: 700;
            margin-bottom: 16px;
            display: none;
        }
        .adm-banner.ok {
            background: rgba(16, 185, 129, 0.14);
            border: 1px solid rgba(16, 185, 129, 0.35);
            color: #10b981;
        }
        .adm-banner.err {
            background: rgba(239, 68, 68, 0.14);
            border: 1px solid rgba(239, 68, 68, 0.35);
            color: #ef4444;
        }
    `;
    document.head.appendChild(styleEl);

    // 2. Inietta la vista Admin nel contenitore delle viste SOLO per Lorenzo Ruscica
    const viewsContainer = $('views-container');
    if (!viewsContainer) return;

    const sectionEl = document.createElement('section');
    sectionEl.id = 'view-admin-db';
    sectionEl.className = 'view';
    sectionEl.innerHTML = `
        <div class="adm-mode-bar" role="group" aria-label="Strumenti Admin">
            <button type="button" class="adm-mode-btn is-active" id="adm-mode-db-btn">
                <i class="fa-solid fa-database" aria-hidden="true"></i> Database Studenti
            </button>
            <button type="button" class="adm-mode-btn" id="adm-mode-push-btn">
                <i class="fa-solid fa-bullhorn" aria-hidden="true"></i> Invia Notifica Push
            </button>
        </div>

        <!-- SUBVIEW 1: DATABASE STUDENTI -->
        <div id="adm-subview-db">
            <div class="adb-kpi-strip">
                <div class="adb-kpi">
                    <div class="adb-kpi-lbl">Studenti Registrati</div>
                    <div class="adb-kpi-val" id="adb-kpi-total">—</div>
                    <div class="adb-kpi-sub" id="adb-kpi-breakdown">Documenti in <code>student_cache</code></div>
                </div>
                <div class="adb-kpi">
                    <div class="adb-kpi-lbl">Spazio Occupato</div>
                    <div class="adb-kpi-val" id="adb-kpi-bytes">—</div>
                    <div class="adb-kpi-sub" id="adb-kpi-pct">Su 1,00 GB Cloud Firestore</div>
                </div>
                <div class="adb-kpi">
                    <div class="adb-kpi-lbl">Database</div>
                    <div class="adb-kpi-val" style="font-size:1.05rem;color:#10b981;"><i class="fa-solid fa-bolt"></i> Firestore europe-west8</div>
                    <div class="adb-kpi-sub">Sessione verificata • Sola lettura</div>
                </div>
            </div>

            <div class="adb-split">
                <div class="adb-panel" id="adb-master-pane">
                    <div class="adb-toolbar">
                        <div class="adb-search-row">
                            <input type="search" id="adb-search" class="adb-search-input" placeholder="Cerca studente..." aria-label="Cerca studente">
                            <button type="button" id="adb-refresh-btn" class="adb-icon-btn" aria-label="Aggiorna elenco studenti" title="Aggiorna elenco">
                                <i class="fa-solid fa-arrows-rotate" aria-hidden="true"></i>
                            </button>
                        </div>
                    </div>
                    <div class="adb-list" id="adb-student-list">
                        <div style="padding:32px 16px;text-align:center;color:var(--c-muted);">Caricamento studenti...</div>
                    </div>
                </div>

                <div class="adb-panel" id="adb-detail-pane">
                    <button type="button" class="adb-mobile-back" id="adb-mobile-back-btn">
                        <i class="fa-solid fa-arrow-left" aria-hidden="true"></i> Torna alla lista studenti
                    </button>
                    <div id="adb-detail-empty" style="padding:44px 20px;text-align:center;color:var(--c-muted);">
                        <i class="fa-solid fa-database" style="font-size:2rem;margin-bottom:10px;color:var(--c-primary);"></i>
                        <div style="font-weight:800;color:var(--c-text);">Seleziona uno studente</div>
                        <p style="margin:6px 0 0;font-size:0.85rem;">Tocca un profilo nell'elenco per consultare voti, note, assenze, compiti e agenda salvati.</p>
                    </div>
                    <div id="adb-detail-content" hidden>
                        <div class="adb-hero">
                            <div class="adb-avatar" id="adb-det-avatar">S</div>
                            <div style="flex:1;min-inline-size:180px;">
                                <h3 id="adb-det-name" style="margin:0;font-size:1.15rem;font-weight:900;">Studente</h3>
                                <div id="adb-det-meta" style="font-size:0.78rem;color:var(--c-muted);margin-top:3px;overflow-wrap:anywhere;"></div>
                            </div>
                        </div>

                        <div class="adb-tabs" id="adb-tablist" role="tablist" aria-label="Dati salvati studente">
                            <button type="button" role="tab" class="adb-tab" data-adb-tab="overview" aria-selected="true" tabindex="0">Riepilogo &amp; Note</button>
                            <button type="button" role="tab" class="adb-tab" data-adb-tab="voti" aria-selected="false" tabindex="-1">Voti <span class="adb-tab-cnt" id="adb-cnt-voti">0</span></button>
                            <button type="button" role="tab" class="adb-tab" data-adb-tab="assenze" aria-selected="false" tabindex="-1">Assenze <span class="adb-tab-cnt" id="adb-cnt-assenze">0</span></button>
                            <button type="button" role="tab" class="adb-tab" data-adb-tab="compiti" aria-selected="false" tabindex="-1">Compiti <span class="adb-tab-cnt" id="adb-cnt-compiti">0</span></button>
                            <button type="button" role="tab" class="adb-tab" data-adb-tab="agenda" aria-selected="false" tabindex="-1">Agenda <span class="adb-tab-cnt" id="adb-cnt-agenda">0</span></button>
                            <button type="button" role="tab" class="adb-tab" data-adb-tab="notizie" aria-selected="false" tabindex="-1">Circolari <span class="adb-tab-cnt" id="adb-cnt-notizie">0</span></button>
                            <button type="button" role="tab" class="adb-tab" data-adb-tab="json" aria-selected="false" tabindex="-1">JSON</button>
                        </div>

                        <div id="adb-tab-overview" role="tabpanel"><div class="adb-panel-body" id="adb-body-overview"></div></div>
                        <div id="adb-tab-voti" role="tabpanel" hidden="until-found"><div class="adb-panel-body" id="adb-body-voti"></div></div>
                        <div id="adb-tab-assenze" role="tabpanel" hidden="until-found"><div class="adb-panel-body" id="adb-body-assenze"></div></div>
                        <div id="adb-tab-compiti" role="tabpanel" hidden="until-found"><div class="adb-panel-body" id="adb-body-compiti"></div></div>
                        <div id="adb-tab-agenda" role="tabpanel" hidden="until-found"><div class="adb-panel-body" id="adb-body-agenda"></div></div>
                        <div id="adb-tab-notizie" role="tabpanel" hidden="until-found"><div class="adb-panel-body" id="adb-body-notizie"></div></div>
                        <div id="adb-tab-json" role="tabpanel" hidden="until-found"><div class="adb-panel-body"><pre id="adb-body-json" style="margin:0;padding:14px;border-radius:12px;background:#090d16;color:#cbd5e1;font-size:0.78rem;overflow:auto;max-height:60vh;"></pre></div></div>
                    </div>
                </div>
            </div>
        </div>

        <!-- SUBVIEW 2: INVIO NOTIFICHE PUSH BROADCAST -->
        <div id="adm-subview-push" hidden>
            <div class="adm-push-card">
                <div style="margin-bottom:18px;">
                    <h3 style="margin:0;font-size:1.2rem;font-weight:900;">
                        <i class="fa-solid fa-bullhorn" style="color:var(--c-primary);"></i> Invia Notifica Push a Tutti
                    </h3>
                    <p style="margin:4px 0 0;font-size:0.84rem;color:var(--c-muted);">
                        Invia un avviso istantaneo tramite OneSignal a tutti i dispositivi iscritti su EduTrack.
                    </p>
                </div>

                <div class="adm-label" style="text-transform:uppercase;font-size:0.72rem;letter-spacing:0.04em;color:var(--c-muted);">
                    Anteprima Live sullo Smartphone
                </div>
                <div class="adm-push-preview">
                    <img src="/static/icons/icon-192.png" alt="EduTrack">
                    <div style="flex:1;min-inline-size:0;">
                        <div style="font-size:0.72rem;font-weight:700;color:var(--c-muted);margin-bottom:2px;">EduTrack • adesso</div>
                        <strong id="adm-push-prev-title" style="display:block;font-size:0.92rem;color:var(--c-text);">Nuovo Aggiornamento</strong>
                        <p id="adm-push-prev-msg" style="margin:3px 0 0;font-size:0.84rem;color:var(--c-muted);line-height:1.35;">Scrivi il messaggio qui sotto per vedere l'anteprima...</p>
                    </div>
                </div>

                <div id="adm-push-ok" class="adm-banner ok"></div>
                <div id="adm-push-err" class="adm-banner err"></div>

                <form id="adm-push-form" autocomplete="off">
                    <div class="adm-field">
                        <label class="adm-label" for="adm-push-title">Titolo Notifica *</label>
                        <input type="text" id="adm-push-title" class="adm-input" placeholder="Es: Avviso Importante" required>
                    </div>
                    <div class="adm-field">
                        <label class="adm-label" for="adm-push-msg">Messaggio *</label>
                        <textarea id="adm-push-msg" class="adm-textarea" placeholder="Scrivi il contenuto della notifica da inviare a tutti..." required></textarea>
                    </div>
                    <div class="adm-grid-2">
                        <div>
                            <label class="adm-label" for="adm-push-view">Sezione Destinazione</label>
                            <select id="adm-push-view" class="adm-select">
                                <option value="">Nessuna (Default)</option>
                                <option value="dashboard">Dashboard</option>
                                <option value="voti">Voti</option>
                                <option value="compiti">Argomenti &amp; Compiti</option>
                                <option value="agenda">Agenda</option>
                                <option value="assenze">Assenze</option>
                                <option value="notizie">Notizie / Circolari</option>
                                <option value="changelog">Changelog</option>
                            </select>
                        </div>
                        <div>
                            <label class="adm-label" for="adm-push-url">URL Esterno (Opzionale)</label>
                            <input type="url" id="adm-push-url" class="adm-input" placeholder="https://...">
                        </div>
                    </div>
                    <div style="display:flex;gap:10px;flex-wrap:wrap;">
                        <button type="submit" id="adm-push-submit" class="adm-submit-btn" style="flex:1;">
                            <i class="fa-solid fa-paper-plane" aria-hidden="true"></i>
                            <span id="adm-push-submit-txt">Invia a Tutti i Dispositivi</span>
                        </button>
                        <button type="button" id="adm-push-cancel" class="adm-mode-btn" hidden>Annulla</button>
                    </div>
                </form>
            </div>
        </div>
    `;
    viewsContainer.appendChild(sectionEl);

    // 3. Inietta i pulsanti di navigazione (Sidebar Desktop + Menu Altro Mobile)
    const sbNav = document.querySelector('#sidebar .sb-nav');
    if (sbNav) {
        const lbl = document.createElement('span');
        lbl.className = 'sb-section-label';
        lbl.style.marginTop = '10px';
        lbl.textContent = 'Admin';

        const linkDb = document.createElement('a');
        linkDb.href = '#';
        linkDb.className = 'sb-link';
        linkDb.dataset.view = 'admin-db';
        linkDb.innerHTML = '<i class="fa-solid fa-database" style="color:#facc15;"></i><span>Database Studenti</span>';

        const linkPush = document.createElement('a');
        linkPush.href = '#';
        linkPush.className = 'sb-link';
        linkPush.dataset.view = 'admin-push-trigger';
        linkPush.innerHTML = '<i class="fa-solid fa-bullhorn" style="color:#60a5fa;"></i><span>Invia Notifica</span>';

        sbNav.append(lbl, linkDb, linkPush);

        linkDb.addEventListener('click', (e) => {
            e.preventDefault();
            openAdminConsole('db');
        });
        linkPush.addEventListener('click', (e) => {
            e.preventDefault();
            openAdminConsole('push');
        });
    }

    const mmGrid = document.querySelector('#more-menu .more-menu-grid');
    if (mmGrid) {
        const mmDb = document.createElement('a');
        mmDb.href = '#';
        mmDb.className = 'mm-item';
        mmDb.innerHTML = '<i class="fa-solid fa-database" style="color:#facc15;"></i><span>Database DB</span>';
        mmDb.addEventListener('click', (e) => {
            e.preventDefault();
            $('more-menu')?.classList.remove('is-active');
            openAdminConsole('db');
        });

        const mmPush = document.createElement('a');
        mmPush.href = '#';
        mmPush.className = 'mm-item';
        mmPush.innerHTML = '<i class="fa-solid fa-bullhorn" style="color:#60a5fa;"></i><span>Invia Push</span>';
        mmPush.addEventListener('click', (e) => {
            e.preventDefault();
            $('more-menu')?.classList.remove('is-active');
            openAdminConsole('push');
        });

        mmGrid.append(mmDb, mmPush);
    }

    if (typeof pageTitles === 'object' && pageTitles) {
        pageTitles['admin-db'] = 'Console Admin';
    }

    const AdminState = {
        loadedOnce: false,
        students: [],
        selectedHash: '',
        confirmArmed: false,
    };

    function switchAdminMode(mode) {
        const isPush = mode === 'push';
        $('adm-subview-db').hidden = isPush;
        $('adm-subview-push').hidden = !isPush;
        $('adm-mode-db-btn').classList.toggle('is-active', !isPush);
        $('adm-mode-push-btn').classList.toggle('is-active', isPush);
        const titleEl = $('tb-page-title');
        if (titleEl) titleEl.textContent = isPush ? 'Invia Notifica Push' : 'Database Studenti';
        if (!isPush && !AdminState.loadedOnce) {
            loadStudentList(false);
        }
    }

    function openAdminConsole(mode = 'db') {
        if (typeof navigateTo === 'function') {
            navigateTo('admin-db');
        }
        document.querySelectorAll('#sidebar .sb-link').forEach(l => {
            const match = (mode === 'push' && l.dataset.view === 'admin-push-trigger') ||
                          (mode === 'db' && l.dataset.view === 'admin-db');
            l.classList.toggle('is-active', match);
        });
        switchAdminMode(mode);
    }

    $('adm-mode-db-btn').addEventListener('click', () => switchAdminMode('db'));
    $('adm-mode-push-btn').addEventListener('click', () => switchAdminMode('push'));

    // 4. Helpers & Fetch Database
    const esc = (val) => {
        const d = document.createElement('div');
        d.textContent = val == null ? '' : String(val);
        return d.innerHTML;
    };

    const fmtBytes = (bytes) => {
        const b = Number(bytes || 0);
        if (b < 1024) return b + ' B';
        if (b < 1048576) return (b / 1024).toFixed(1) + ' KB';
        return (b / 1048576).toFixed(2) + ' MB';
    };

    const fmtTime = (sec) => {
        const n = Number(sec || 0);
        if (!n) return '—';
        const ms = n > 1e11 ? n : n * 1000;
        return new Date(ms).toLocaleString('it-IT', {
            day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit'
        });
    };

    async function loadStudentList(forceRefresh = false) {
        const listEl = $('adb-student-list');
        const refreshBtn = $('adb-refresh-btn');
        if (refreshBtn) refreshBtn.disabled = true;
        if (listEl && !AdminState.students.length) {
            listEl.innerHTML = '<div style="padding:28px 16px;text-align:center;color:var(--c-muted);"><i class="fa-solid fa-spinner fa-spin"></i> Caricamento database...</div>';
        }
        try {
            const res = await fetch('/api/admin/db/list', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ refresh: forceRefresh }),
            });
            const payload = await res.json();
            if (!res.ok || !payload.success) {
                throw new Error(payload.error || 'Errore lettura database');
            }
            AdminState.loadedOnce = true;
            AdminState.students = payload.students || [];
            const totalBytes = Number(payload.total_compressed_bytes || 0);
            const pct = ((totalBytes / (1024 * 1024 * 1024)) * 100).toFixed(3);

            $('adb-kpi-total').textContent = String(AdminState.students.length);
            $('adb-kpi-bytes').textContent = fmtBytes(totalBytes);
            $('adb-kpi-pct').textContent = `${pct}% di 1,00 GB Cloud Firestore`;

            renderStudentList();
            if (AdminState.students.length && !AdminState.selectedHash && window.innerWidth > 900) {
                selectStudent(AdminState.students[0].user_hash);
            }
        } catch (err) {
            listEl.innerHTML = `<div style="padding:24px 16px;text-align:center;color:var(--c-danger);font-weight:700;">❌ ${esc(err.message)}</div>`;
        } finally {
            if (refreshBtn) refreshBtn.disabled = false;
        }
    }

    function renderStudentList() {
        const listEl = $('adb-student-list');
        const q = ($('adb-search')?.value || '').trim().toLowerCase();
        const filtered = AdminState.students.filter(s =>
            !q || (s.student_name || '').toLowerCase().includes(q) || (s.user_hash || '').toLowerCase().includes(q)
        );
        if (!filtered.length) {
            listEl.innerHTML = '<div style="padding:28px 16px;text-align:center;color:var(--c-muted);">Nessuno studente trovato.</div>';
            return;
        }
        listEl.innerHTML = filtered.map(s => `
            <button type="button" class="adb-stu-btn ${s.user_hash === AdminState.selectedHash ? 'is-selected' : ''}" data-hash="${esc(s.user_hash)}">
                <div style="min-inline-size:0;">
                    <span class="adb-stu-name">${esc(s.student_name)}</span>
                    <span class="adb-stu-sub">${esc(fmtTime(s.last_sync))} • Firebase v${esc(s.schema_version || 3)}</span>
                </div>
                <span class="adb-badge-kb">${esc(fmtBytes(s.compressed_bytes))}</span>
            </button>
        `).join('');
    }

    async function selectStudent(userHash) {
        AdminState.selectedHash = userHash;
        renderStudentList();
        $('adm-subview-db').classList.add('is-mobile-detail');

        const emptyEl = $('adb-detail-empty');
        const contentEl = $('adb-detail-content');
        emptyEl.hidden = false;
        emptyEl.innerHTML = '<i class="fa-solid fa-spinner fa-spin" style="font-size:1.5rem;color:var(--c-primary);"></i><p style="margin-top:8px;">Apertura scheda studente...</p>';
        contentEl.hidden = true;

        const summaryMeta = AdminState.students.find(s => s.user_hash === userHash) || null;
        try {
            const res = await fetch('/api/admin/db/student', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ user_hash: userHash }),
            });
            const payload = await res.json();
            if (!res.ok || !payload.success) {
                throw new Error(payload.error || 'Impossibile leggere i dati');
            }
            renderStudentDetail(payload.data || {}, userHash, payload.last_sync, summaryMeta);
        } catch (err) {
            emptyEl.innerHTML = `<div style="color:var(--c-danger);font-weight:700;">❌ ${esc(err.message)}</div>`;
        }
    }

    function renderStudentDetail(d, userHash, lastSync, summaryMeta) {
        $('adb-detail-empty').hidden = true;
        $('adb-detail-content').hidden = false;

        const name = d.utente?.name || summaryMeta?.student_name || 'Studente';
        const foto = d.utente?.foto || d.badge?.foto || '';
        const av = $('adb-det-avatar');
        if (foto) {
            av.innerHTML = `<img src="${esc(foto)}" alt="${esc(name)}">`;
        } else {
            av.textContent = (name[0] || 'S').toUpperCase();
        }
        $('adb-det-name').textContent = name;
        $('adb-det-meta').innerHTML =
            `Firebase: <strong>${esc(fmtBytes(summaryMeta?.compressed_bytes || 0))}</strong>` +
            ` • Sync: ${esc(fmtTime(lastSync))} • <code>${esc(userHash)}</code>`;

        const voti = Array.isArray(d.voti) ? d.voti : [];
        const assenze = Array.isArray(d.assenze) ? d.assenze : [];
        const argomenti = Array.isArray(d.argomenti) ? d.argomenti : [];
        const agenda = Array.isArray(d.agenda) ? d.agenda : [];
        const notizie = Array.isArray(d.notizie) ? d.notizie : [];
        const note = Array.isArray(d.note) ? d.note : [];

        $('adb-cnt-voti').textContent = voti.length;
        $('adb-cnt-assenze').textContent = assenze.length;
        $('adb-cnt-compiti').textContent = argomenti.length;
        $('adb-cnt-agenda').textContent = agenda.length;
        $('adb-cnt-notizie').textContent = notizie.length;

        const media = typeof calculateAverage === 'function' ? calculateAverage(voti) : 0;
        const mediaTxt = media > 0 ? media.toFixed(2) : '—';
        const daGiust = assenze.filter(a => !a.giustificata).length;

        const notesHTML = note.length
            ? `<div style="margin-bottom:16px;">
                <div style="font-size:0.78rem;font-weight:800;text-transform:uppercase;color:#ef4444;margin-bottom:8px;">
                    <i class="fa-solid fa-triangle-exclamation"></i> Note Disciplinari (${note.length})
                </div>
                ${note.map(n => `<div class="adb-note-card">${esc(n.contenuto || n.testo)}</div>`).join('')}
               </div>`
            : `<div style="padding:12px 14px;border-radius:12px;background:rgba(16,185,129,0.1);border:1px solid rgba(16,185,129,0.28);color:#10b981;font-weight:700;font-size:0.86rem;margin-bottom:16px;">
                <i class="fa-solid fa-circle-check"></i> Nessuna nota disciplinare registrata
               </div>`;

        $('adb-body-overview').innerHTML = notesHTML + `
            <div class="adb-kpi-strip" style="margin-bottom:0;">
                <div class="adb-kpi"><div class="adb-kpi-lbl">Media Generale</div><div class="adb-kpi-val">${esc(mediaTxt)}</div><div class="adb-kpi-sub">${voti.length} voti salvati</div></div>
                <div class="adb-kpi"><div class="adb-kpi-lbl">Assenze</div><div class="adb-kpi-val">${assenze.length}</div><div class="adb-kpi-sub">${daGiust} da giustificare</div></div>
                <div class="adb-kpi"><div class="adb-kpi-lbl">Compiti &amp; Arg.</div><div class="adb-kpi-val">${argomenti.length}</div><div class="adb-kpi-sub">${agenda.length} impegni agenda</div></div>
                <div class="adb-kpi"><div class="adb-kpi-lbl">Badge Mensa</div><div class="adb-kpi-val" style="font-size:1.1rem;">${esc(d.badge?.codice || '—')}</div><div class="adb-kpi-sub">${notizie.length} circolari</div></div>
            </div>
        `;

        $('adb-body-voti').innerHTML = voti.length ? `
            <div tabindex="0" role="region" aria-label="Voti studente" class="adb-table-wrap">
                <table class="adb-table" style="--label-2:'Voto'; --label-3:'Data'; --label-4:'Tipo'; --label-5:'Descrizione';">
                    <thead><tr><th>Materia</th><th>Voto</th><th>Data</th><th>Tipo</th><th>Descrizione</th></tr></thead>
                    <tbody>
                        ${voti.map(v => `<tr>
                            <th>${esc(v.materia)}</th>
                            <td><strong>${esc(v.voto)}</strong></td>
                            <td>${esc(v.data)}</td>
                            <td>${esc(v.tipo || '—')}</td>
                            <td>${esc(v.descrizione || '—')}</td>
                        </tr>`).join('')}
                    </tbody>
                </table>
            </div>
        ` : '<p style="color:var(--c-muted);">Nessun voto presente.</p>';

        $('adb-body-assenze').innerHTML = assenze.length ? `
            <div tabindex="0" role="region" aria-label="Assenze studente" class="adb-table-wrap">
                <table class="adb-table" style="--label-2:'Tipo'; --label-3:'Stato'; --label-4:'Motivazione';">
                    <thead><tr><th>Data</th><th>Tipo</th><th>Stato</th><th>Motivazione</th></tr></thead>
                    <tbody>
                        ${assenze.map(a => `<tr>
                            <th>${esc(a.data)}</th>
                            <td>${esc(a.tipo)}</td>
                            <td style="color:${a.giustificata ? '#10b981' : '#ef4444'};font-weight:700;">${a.giustificata ? 'Giustificata' : 'Da giustificare'}</td>
                            <td>${esc(a.descrizione || a.dettaglio || '—')}</td>
                        </tr>`).join('')}
                    </tbody>
                </table>
            </div>
        ` : '<p style="color:var(--c-muted);">Nessuna assenza presente.</p>';

        $('adb-body-compiti').innerHTML = argomenti.length ? `
            <div tabindex="0" role="region" aria-label="Compiti e argomenti studente" class="adb-table-wrap">
                <table class="adb-table" style="--label-2:'Materia'; --label-3:'Tipo'; --label-4:'Contenuto';">
                    <thead><tr><th>Data</th><th>Materia</th><th>Tipo</th><th>Contenuto</th></tr></thead>
                    <tbody>
                        ${argomenti.map(c => `<tr>
                            <th>${esc(c.data)}</th>
                            <td>${esc(c.materia)}</td>
                            <td>${c.tipo === 'assegnazione' ? 'Compito' : 'Argomento'}</td>
                            <td>${esc(c.contenuto || c.compiti || c.argomento || '—')}</td>
                        </tr>`).join('')}
                    </tbody>
                </table>
            </div>
        ` : '<p style="color:var(--c-muted);">Nessun compito o argomento.</p>';

        $('adb-body-agenda').innerHTML = agenda.length ? `
            <div tabindex="0" role="region" aria-label="Agenda studente" class="adb-table-wrap">
                <table class="adb-table" style="--label-2:'Orario'; --label-3:'Titolo'; --label-4:'Docente';">
                    <thead><tr><th>Data</th><th>Orario</th><th>Titolo</th><th>Docente</th></tr></thead>
                    <tbody>
                        ${agenda.map(ag => `<tr>
                            <th>${esc(ag.data)}</th>
                            <td>${esc(ag.orario || '—')}</td>
                            <td>${esc(ag.titolo || ag.nota || '—')}</td>
                            <td>${esc(ag.docente || '—')}</td>
                        </tr>`).join('')}
                    </tbody>
                </table>
            </div>
        ` : '<p style="color:var(--c-muted);">Nessun evento in agenda.</p>';

        $('adb-body-notizie').innerHTML = notizie.length ? `
            <div tabindex="0" role="region" aria-label="Circolari studente" class="adb-table-wrap">
                <table class="adb-table" style="--label-2:'Mittente'; --label-3:'Oggetto';">
                    <thead><tr><th>Data</th><th>Mittente</th><th>Oggetto</th></tr></thead>
                    <tbody>
                        ${notizie.map(nz => `<tr>
                            <th>${esc(nz.data || '—')}</th>
                            <td>${esc(nz.mittente || '—')}</td>
                            <td>${esc(nz.oggetto || '—')}</td>
                        </tr>`).join('')}
                    </tbody>
                </table>
            </div>
        ` : '<p style="color:var(--c-muted);">Nessuna circolare salvata.</p>';

        const jsonCopy = JSON.parse(JSON.stringify(d));
        if (jsonCopy.utente?.foto && jsonCopy.utente.foto.length > 100) {
            jsonCopy.utente.foto = jsonCopy.utente.foto.slice(0, 70) + `... [${jsonCopy.utente.foto.length} chars]`;
        }
        if (jsonCopy.badge?.foto && jsonCopy.badge.foto.length > 100) {
            jsonCopy.badge.foto = jsonCopy.badge.foto.slice(0, 70) + `... [${jsonCopy.badge.foto.length} chars]`;
        }
        $('adb-body-json').textContent = JSON.stringify(jsonCopy, null, 2);
    }

    $('adb-search').addEventListener('input', renderStudentList);
    $('adb-refresh-btn').addEventListener('click', () => loadStudentList(true));
    $('adb-mobile-back-btn').addEventListener('click', () => {
        $('adm-subview-db').classList.remove('is-mobile-detail');
    });
    $('adb-student-list').addEventListener('click', (e) => {
        const btn = e.target.closest('.adb-stu-btn');
        if (btn?.dataset.hash) selectStudent(btn.dataset.hash);
    });

    const tablist = $('adb-tablist');
    const tabs = Array.from(tablist.querySelectorAll('[role="tab"]'));
    const panels = tabs.map(t => $('adb-tab-' + t.dataset.adbTab));
    const activateTab = (selTab) => {
        tabs.forEach((t, i) => {
            const isSel = t === selTab;
            t.setAttribute('aria-selected', String(isSel));
            t.tabIndex = isSel ? 0 : -1;
            const p = panels[i];
            if (isSel) p.hidden = false;
            else p.setAttribute('hidden', 'until-found');
        });
        try { selTab.scrollIntoView({ block: 'nearest', inline: 'nearest', container: 'nearest' }); }
        catch { selTab.scrollIntoView({ block: 'nearest', inline: 'nearest' }); }
    };
    tabs.forEach((t, idx) => {
        t.addEventListener('click', () => activateTab(t));
        t.addEventListener('keydown', (e) => {
            let n = -1;
            if (e.key === 'ArrowRight') n = (idx + 1) % tabs.length;
            else if (e.key === 'ArrowLeft') n = (idx - 1 + tabs.length) % tabs.length;
            if (n >= 0) { e.preventDefault(); tabs[n].focus(); activateTab(tabs[n]); }
        });
        panels[idx]?.addEventListener('beforematch', () => activateTab(t));
    });

    // 5. Modulo Invio Notifiche Push Broadcast (2-step safety confirm)
    const pTitle = $('adm-push-title');
    const pMsg = $('adm-push-msg');
    const pView = $('adm-push-view');
    const pUrl = $('adm-push-url');
    const pPrevT = $('adm-push-prev-title');
    const pPrevM = $('adm-push-prev-msg');
    const pSubmit = $('adm-push-submit');
    const pSubmitTxt = $('adm-push-submit-txt');
    const pCancel = $('adm-push-cancel');
    const pOk = $('adm-push-ok');
    const pErr = $('adm-push-err');

    function resetPushConfirm() {
        AdminState.confirmArmed = false;
        pSubmit.classList.remove('is-confirming');
        pSubmitTxt.textContent = 'Invia a Tutti i Dispositivi';
        pCancel.hidden = true;
    }

    pTitle.addEventListener('input', () => {
        pPrevT.textContent = pTitle.value.trim() || 'Nuovo Aggiornamento';
        resetPushConfirm();
    });
    pMsg.addEventListener('input', () => {
        pPrevM.textContent = pMsg.value.trim() || 'Scrivi il messaggio qui sotto per vedere l\'anteprima...';
        resetPushConfirm();
    });
    pCancel.addEventListener('click', resetPushConfirm);

    $('adm-push-form').addEventListener('submit', async (e) => {
        e.preventDefault();
        pOk.style.display = 'none';
        pErr.style.display = 'none';

        if (!AdminState.confirmArmed) {
            AdminState.confirmArmed = true;
            pSubmit.classList.add('is-confirming');
            pSubmitTxt.textContent = 'Confermi invio a TUTTI? Clicca di nuovo';
            pCancel.hidden = false;
            return;
        }

        pSubmit.disabled = true;
        pCancel.hidden = true;
        pSubmitTxt.textContent = 'Invio in corso...';

        try {
            const res = await fetch('/api/admin/broadcast', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    title: pTitle.value.trim(),
                    message: pMsg.value.trim(),
                    view: pView.value.trim(),
                    url: pUrl.value.trim(),
                }),
            });
            const data = await res.json();
            if (!res.ok || !data.success) {
                throw new Error(data.error || 'Errore durante l\'invio');
            }
            pOk.textContent = '🚀 ' + (data.message || 'Notifica inviata con successo!');
            pOk.style.display = 'block';
            pTitle.value = '';
            pMsg.value = '';
            pUrl.value = '';
            pPrevT.textContent = 'Nuovo Aggiornamento';
            pPrevM.textContent = 'Scrivi il messaggio qui sotto per vedere l\'anteprima...';
        } catch (err) {
            pErr.textContent = '❌ ' + err.message;
            pErr.style.display = 'block';
        } finally {
            pSubmit.disabled = false;
            resetPushConfirm();
        }
    });

    // Se era stato aperto via hash (#admin-db o #admin-push), apri subito
    if (location.hash === '#admin-push') {
        history.replaceState(null, '', location.pathname);
        openAdminConsole('push');
    } else if (location.hash === '#admin-db') {
        history.replaceState(null, '', location.pathname);
        openAdminConsole('db');
    }
})();
"""
