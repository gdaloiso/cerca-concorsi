// Service worker: app utilizzabile offline. Interfaccia da cache, dati "prima la rete, poi la cache".
const VERSIONE = "v2";
const CACHE = "cerca-concorsi-" + VERSIONE;
const SHELL = ["./", "index.html", "app.js", "manifest.webmanifest", "data/classi.json",
               "icons/icon-192.png", "icons/icon-512.png", "icons/apple-touch-icon.png"];

self.addEventListener("install", e => {
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(SHELL)).then(() => self.skipWaiting()));
});
self.addEventListener("activate", e => {
  e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== CACHE).map(k => caches.delete(k))))
    .then(() => self.clients.claim()));
});
self.addEventListener("fetch", e => {
  const req = e.request;
  if (req.method !== "GET" || new URL(req.url).origin !== location.origin) return;
  const isData = req.url.includes("/data/bandi.json");
  e.respondWith(isData
    ? fetch(req).then(r => { const c = r.clone(); caches.open(CACHE).then(x => x.put(req, c)); return r; })
        .catch(() => caches.match(req))
    : caches.match(req, {ignoreSearch: true}).then(hit => {
        const rete = fetch(req).then(r => { const c = r.clone(); caches.open(CACHE).then(x => x.put(req, c)); return r; }).catch(() => hit);
        return hit || rete;   // risposta immediata dalla cache, aggiornata in background
      }));
});
