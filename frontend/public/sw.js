// Self-uninstalling service worker.
// A previous version of this app (or another app on http://localhost:3000)
// registered a service worker that no longer exists. Browsers cache the
// registration until the SW URL returns a valid response. This file responds
// successfully and immediately tears the registration down so the SW stops
// intercepting fetch events.

self.addEventListener("install", () => {
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    (async () => {
      try {
        const cacheNames = await caches.keys();
        await Promise.all(cacheNames.map((n) => caches.delete(n)));
      } catch (_) {}
      try {
        await self.registration.unregister();
      } catch (_) {}
      const clients = await self.clients.matchAll({ type: "window" });
      clients.forEach((c) => c.navigate(c.url));
    })()
  );
});
