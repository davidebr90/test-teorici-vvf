/* Service worker: precache dell'app shell; runtime network-first per i file
   dell'app (aggiornamenti immediati, cache come fallback offline) e
   cache-first per i font esterni. */
const CACHE = "vvf-quiz-v2";
const CORE = [
  "./",
  "index.html",
  "css/style.css",
  "js/app.js",
  "data/banks.js",
  "manifest.webmanifest",
  "img/icon-192.png",
  "img/icon-512.png",
];

self.addEventListener("install", e => {
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(CORE)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", e => {
  e.waitUntil(
    caches.keys()
      .then(keys => Promise.all(keys.filter(k => k !== CACHE).map(k => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

function fetchAndCache(req) {
  return fetch(req).then(res => {
    if (res.ok) {
      const copy = res.clone();
      caches.open(CACHE).then(c => c.put(req, copy));
    }
    return res;
  });
}

self.addEventListener("fetch", e => {
  if (e.request.method !== "GET") return;
  const url = new URL(e.request.url);
  if (url.origin === location.origin) {
    // network-first: aggiornamenti subito, cache se offline
    e.respondWith(fetchAndCache(e.request).catch(() => caches.match(e.request)));
  } else if (url.hostname.endsWith("gstatic.com") || url.hostname.endsWith("googleapis.com")) {
    // font: cache-first
    e.respondWith(caches.match(e.request).then(hit => hit || fetchAndCache(e.request)));
  }
});
