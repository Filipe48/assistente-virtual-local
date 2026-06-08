const SHELL_CACHE = "assistant-orchestrator-shell-v12";
const SHELL_FILES = [
  "/",
  "/manifest.webmanifest",
  "/static/styles.css",
  "/static/app.js",
  "/static/icon.svg",
  "/static/icon-maskable.svg",
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(SHELL_CACHE).then((cache) => cache.addAll(SHELL_FILES)),
  );
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(
        keys
          .filter((key) => key !== SHELL_CACHE)
          .map((key) => caches.delete(key)),
      ),
    ),
  );
  self.clients.claim();
});

self.addEventListener("fetch", (event) => {
  const request = event.request;
  const url = new URL(request.url);

  if (url.origin !== self.location.origin) {
    return;
  }

  if (
    url.pathname.startsWith("/chat/") ||
    url.pathname.startsWith("/session/") ||
    url.pathname.startsWith("/plugins/") ||
    url.pathname.startsWith("/model/") ||
    url.pathname.startsWith("/music/") ||
    url.pathname.startsWith("/documents/") ||
    url.pathname.startsWith("/knowledge/") ||
    url.pathname.startsWith("/performance/") ||
    url.pathname.startsWith("/personality") ||
    url.pathname.startsWith("/diagnostics/") ||
    url.pathname.startsWith("/training/") ||
    url.pathname.startsWith("/orchestrator/") ||
    url.pathname.startsWith("/status")
  ) {
    event.respondWith(fetch(request));
    return;
  }

  event.respondWith(
    caches.match(request).then((cached) => {
      if (cached) {
        return cached;
      }
      return fetch(request).then((response) => {
        const clone = response.clone();
        caches.open(SHELL_CACHE).then((cache) => cache.put(request, clone));
        return response;
      });
    }),
  );
});
