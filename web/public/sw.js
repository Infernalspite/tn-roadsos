/* Keeps the citizen screens and emergency information usable with no network (https or localhost only).
   Network first, so a running server is never shadowed by an old copy. Reports are never cached. */
const CACHE = "roadsos-web-v1";
const DATA = ["/api/strings", "/api/places", "/api/map", "/api/checked", "/api/districts"];

self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", event => {
  event.waitUntil(caches.keys()
    .then(names => Promise.all(names.filter(n => n !== CACHE).map(n => caches.delete(n))))
    .then(() => self.clients.claim()));
});

self.addEventListener("fetch", event => {
  const request = event.request;
  const url = new URL(request.url);
  if (request.method !== "GET" || url.origin !== location.origin) return;
  const page = request.mode === "navigate";
  const asset = url.pathname.startsWith("/assets/") || url.pathname === "/icon.svg" || url.pathname === "/manifest.webmanifest";
  if (!page && !asset && !DATA.includes(url.pathname)) return;
  const key = page ? "/" : url.pathname;
  event.respondWith(fetch(request).then(response => {
    if (response.ok) {
      const copy = response.clone();
      caches.open(CACHE).then(cache => cache.put(key, copy));
    }
    return response;
  }).catch(() => caches.match(key)));
});
