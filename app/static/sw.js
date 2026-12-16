const CACHE_NAME = "inspireminds-shell-v4";
const SHELL_URLS = [
  "/",
  "/about",
  "/static/app.css",
  "/static/app.js",
  "/static/icon.svg",
  "/static/fonts/poppins-300.woff2",
  "/static/fonts/poppins-700.woff2",
  "/static/fonts/jakarta.woff2",
  "/manifest.webmanifest"
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(SHELL_URLS)).catch(() => {})
  );
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k)))
    )
  );
  self.clients.claim();
});

self.addEventListener("fetch", (event) => {
  if (event.request.method !== "GET") return;
  const url = new URL(event.request.url);
  if (url.origin !== self.location.origin) return;

  event.respondWith(
    fetch(event.request)
      .then((res) => {
        if (res.ok && (url.pathname.startsWith("/static/") || url.pathname === "/manifest.webmanifest" || url.pathname === "/" || url.pathname === "/about")) {
          const copy = res.clone();
          caches.open(CACHE_NAME).then((cache) => cache.put(event.request, copy));
        }
        return res;
      })
      .catch(() => caches.match(event.request).then((cached) => cached || caches.match("/about")))
  );
});
