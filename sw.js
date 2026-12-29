// Finance App Service Worker
const CACHE_NAME = 'finance-20261229g';
const STATIC_ASSETS = [
  './manifest.json'
];

// Install: cache static assets
self.addEventListener('install', e => {
  e.waitUntil(
    caches.open(CACHE_NAME).then(cache => cache.addAll(STATIC_ASSETS))
  );
  self.skipWaiting();
});

// Activate: clean old caches
self.addEventListener('activate', e => {
  e.waitUntil(
    caches.keys().then(keys =>
      Promise.all(keys.filter(k => k !== CACHE_NAME).map(k => caches.delete(k)))
    )
  );
  self.clients.claim();
});

// Fetch strategy:
// - For the app HTML → Cache first, then network (offline support)
// - For Supabase API → Network only (always fresh data)
// - For exchange rate APIs → Network with cache fallback
self.addEventListener('fetch', e => {
  const url = new URL(e.request.url);

  // Supabase API — network only
  if (url.hostname.includes('supabase.co')) {
    e.respondWith(fetch(e.request).catch(() => new Response('{"error":"offline"}', {status: 503, headers: {'Content-Type': 'application/json'}})));
    return;
  }

  // External APIs (CBR, CoinGecko) — network with cache fallback
  if (url.hostname.includes('cbr-xml-daily') || url.hostname.includes('coingecko')) {
    e.respondWith(
      fetch(e.request).then(r => {
        const clone = r.clone();
        caches.open(CACHE_NAME).then(c => c.put(e.request, clone));
        return r;
      }).catch(() => caches.match(e.request))
    );
    return;
  }

  // index.html — network first (всегда свежая версия), кэш только при офлайн
  if (url.pathname.endsWith('/') || url.pathname.endsWith('/index.html') || url.pathname.endsWith('finance-app/')) {
    e.respondWith(
      fetch(e.request).then(r => {
        if (r && r.status === 200) {
          const clone = r.clone();
          caches.open(CACHE_NAME).then(c => c.put(e.request, clone));
        }
        return r;
      }).catch(() => caches.match(e.request))
    );
    return;
  }

  // Остальные файлы — cache first, network fallback
  e.respondWith(
    caches.match(e.request).then(cached => {
      if (cached) return cached;
      return fetch(e.request).then(r => {
        if (r && r.status === 200) {
          const clone = r.clone();
          caches.open(CACHE_NAME).then(c => c.put(e.request, clone));
        }
        return r;
      }).catch(() => caches.match('./index.html'));
    })
  );
});

// Обработка команды обновления от баннера
self.addEventListener('message', e => {
  if(e.data && e.data.type === 'SKIP_WAITING') self.skipWaiting();
});

// Background sync — flush pending writes when connection restored
self.addEventListener('sync', e => {
  if (e.tag === 'finance-sync') {
    // The app handles sync itself when it comes online
    // This is just a fallback trigger
    e.waitUntil(Promise.resolve());
  }
});
