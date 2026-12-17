/* PepScout wrapper service worker: keeps the shell, the offline page and the static example report available offline.
   The live app itself (on Hugging Face) needs a connection; when it is missing, offline.html explains and links the example. */
const CACHE = "pepscout-shell-v1";
const SHELL = ["./", "./index.html", "./offline.html", "./manifest.webmanifest", "./example/report.html",
               "./icons/icon-192.png", "./icons/icon-512.png", "./icons/icon-maskable-512.png", "./icons/apple-touch-icon.png"];
self.addEventListener("install", e => { e.waitUntil(caches.open(CACHE).then(c => c.addAll(SHELL)).then(() => self.skipWaiting())); });
self.addEventListener("activate", e => {
  e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== CACHE).map(k => caches.delete(k)))).then(() => self.clients.claim()));
});
self.addEventListener("fetch", e => {
  const req = e.request;
  if (req.method !== "GET" || new URL(req.url).origin !== location.origin) return;
  e.respondWith(
    fetch(req).then(res => { const copy = res.clone(); caches.open(CACHE).then(c => c.put(req, copy)); return res; })
      .catch(() => caches.match(req).then(hit => hit || (req.mode === "navigate" ? caches.match("./offline.html") : Response.error())))
  );
});
