/* Keeps the public report screen usable with no network. Secure pages only (https or localhost). */
const CACHE = "roadsos-v2";
const SHELL = ["/", "/app/common.js", "/app/common.css", "/app/map.js", "/app/icon.svg",
  "/manifest.webmanifest", "/api/strings", "/api/places", "/api/map", "/api/checked"];

self.addEventListener("install", event => {
  event.waitUntil(caches.open(CACHE).then(cache => cache.addAll(SHELL)).then(() => self.skipWaiting()));
});
self.addEventListener("activate", event => {
  event.waitUntil(caches.keys()
    .then(names => Promise.all(names.filter(n => n !== CACHE).map(n => caches.delete(n))))
    .then(() => self.clients.claim()));
});
// Network first, so a running server is never shadowed by an old copy. Reports are never cached.
self.addEventListener("fetch", event => {
  const url = new URL(event.request.url);
  if (event.request.method !== "GET" || url.origin !== location.origin || !SHELL.includes(url.pathname)) return;
  event.respondWith(fetch(event.request).then(response => {
    if (response.ok) {
      const copy = response.clone();
      caches.open(CACHE).then(cache => cache.put(url.pathname, copy));
    }
    return response;
  }).catch(() => caches.match(url.pathname)));
});
