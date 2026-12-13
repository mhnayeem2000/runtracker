const CACHE_NAME = "speedx-shell-v2";
const PRECACHE_URLS = [
  "/static/css/app.css",
  "/static/js/app.js",
  "/static/js/dashboard.js",
  "/static/images/speedx-wordmark.webp",
  "/static/images/speedx-mark.webp",
  "/manifest.webmanifest",
  "/static/icons/pwa-icon-192.png",
  "/static/icons/pwa-icon-512.png",
  "/static/icons/pwa-icon-maskable-512.png",
  "/static/pwa/offline.html",
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME)
      .then((cache) => cache.addAll(PRECACHE_URLS))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((key) => key.startsWith("speedx-shell-") && key !== CACHE_NAME)
        .map((key) => caches.delete(key))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (event) => {
  const request = event.request;
  const url = new URL(request.url);
  if (request.method !== "GET" || url.origin !== self.location.origin) return;

  if (url.pathname.startsWith("/static/")) {
    event.respondWith(
      caches.open(CACHE_NAME).then(async (cache) => {
        const cached = await cache.match(request);
        if (cached) return cached;
        const response = await fetch(request);
        if (response.ok) await cache.put(request, response.clone());
        return response;
      })
    );
    return;
  }

  if (request.mode === "navigate") {
    event.respondWith(
      fetch(request).catch(async () => (await caches.match("/static/pwa/offline.html"))
        || new Response("You are offline. Reconnect to load SpeedX.", {
          status: 503,
          headers: { "Content-Type": "text/plain; charset=utf-8" },
        }))
    );
  }
});
