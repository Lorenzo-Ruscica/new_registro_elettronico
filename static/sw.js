// ─── EduTrack Service Worker ───────────────────────────────────────────────
// Si aggiorna automaticamente ad ogni git push su Vercel:
// il server inietta il commit SHA in CACHE_NAME tramite /api/version.
// ────────────────────────────────────────────────────────────────────────────

const CACHE_PREFIX = 'edutrack-';
const VERSION_URL  = '/api/version';

// Asset statici da pre-caricare (aggiorna qui se aggiungi file)
const STATIC_ASSETS = [
  '/static/css/base.css',
  '/static/css/layout.css',
  '/static/css/components.css',
  '/static/css/views.css',
  '/static/css/wrapped.css',
  '/static/script.js',
  '/static/manifest.json',
  '/static/icons/icon-192.png',
  '/static/icons/icon-512.png',
  '/static/icons/apple-touch-icon.png',
  '/static/icons/favicon-32x32.png',
  'https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap',
  'https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.5.0/css/all.min.css'
];

// ── Recupera la versione corrente dal server ─────────────────────────────────
async function fetchCurrentVersion() {
  try {
    const res = await fetch(VERSION_URL, { cache: 'no-store' });
    const data = await res.json();
    return data.version || 'dev';
  } catch {
    return null; // rete assente — non aggiornare
  }
}

// ── Ottieni la cache attiva (se esiste) ─────────────────────────────────────
async function getActiveCacheName() {
  const keys = await caches.keys();
  return keys.find(k => k.startsWith(CACHE_PREFIX)) || null;
}

// ── INSTALL: apri cache con versione corrente e pre-carica gli asset ─────────
self.addEventListener('install', event => {
  event.waitUntil(
    fetchCurrentVersion().then(async version => {
      const cacheName = CACHE_PREFIX + (version || 'dev');
      const cache = await caches.open(cacheName);
      // addAll non blocca l'install se un asset esterno fallisce
      try {
        await cache.addAll(STATIC_ASSETS);
      } catch (e) {
        console.warn('[SW] Alcuni asset non pre-caricati:', e);
      }
      return self.skipWaiting();
    })
  );
});

// ── ACTIVATE: elimina tutte le cache vecchie ─────────────────────────────────
self.addEventListener('activate', event => {
  event.waitUntil(
    (async () => {
      const version   = await fetchCurrentVersion();
      const cacheName = CACHE_PREFIX + (version || 'dev');

      const keys = await caches.keys();
      await Promise.all(
        keys
          .filter(k => k !== cacheName)
          .map(k => {
            console.log('[SW] Eliminazione cache vecchia:', k);
            return caches.delete(k);
          })
      );

      return self.clients.claim();
    })()
  );
});

// ── FETCH: strategia ibrida ──────────────────────────────────────────────────
self.addEventListener('fetch', event => {
  const req = event.request;

  // Solo GET
  if (req.method !== 'GET') return;

  const url = new URL(req.url);

  // 1. API e version endpoint → sempre rete (no cache)
  if (url.pathname.startsWith('/api/') || url.pathname === '/sw.js') {
    return;
  }

  // 2. Pagina HTML principale → Network-first con fallback cache
  //    Così l'utente vede sempre l'HTML aggiornato dopo un push
  if (url.pathname === '/' || url.pathname === '/index.html') {
    event.respondWith(
      fetch(req)
        .then(async networkRes => {
          // Salva nella cache corretta
          const version   = await fetchCurrentVersion();
          const cacheName = CACHE_PREFIX + (version || 'dev');
          const cache     = await caches.open(cacheName);
          cache.put(req, networkRes.clone());
          return networkRes;
        })
        .catch(() => caches.match(req))
    );
    return;
  }

  // 3. Asset statici (CSS, JS, font, icone) → Stale-while-revalidate
  //    Risposta immediata dalla cache + aggiornamento in background
  event.respondWith(
    (async () => {
      const version   = await fetchCurrentVersion();
      const cacheName = CACHE_PREFIX + (version || 'dev');
      const cache     = await caches.open(cacheName);

      const cached = await cache.match(req);

      const networkFetch = fetch(req)
        .then(networkRes => {
          if (networkRes && networkRes.status === 200) {
            cache.put(req, networkRes.clone());
          }
          return networkRes;
        })
        .catch(() => cached);

      // Usa la cache subito se disponibile, aggiorna in background
      return cached || networkFetch;
    })()
  );
});

// ── Messaggi dal client (es. "forza aggiornamento") ─────────────────────────
self.addEventListener('message', event => {
  if (event.data === 'SKIP_WAITING') {
    self.skipWaiting();
  }
  if (event.data === 'CHECK_UPDATE') {
    // Il client può chiedere esplicitamente di controllare gli aggiornamenti
    fetchCurrentVersion().then(version => {
      event.source?.postMessage({ type: 'VERSION', version });
    });
  }
});
