/* FreshKeeper Service Worker：缓存应用外壳，保证手机离线可打开 */
const CACHE = "freshkeeper-shell-v3";
const ASSETS = [
  "/", "/index.html", "/assets/style.css", "/assets/data.js",
  "/assets/local-engine.js", "/assets/app.js", "/assets/manifest.webmanifest",
  "/assets/icon-180.png", "/assets/icon-192.png", "/assets/icon-512.png",
];

self.addEventListener("install", (event) => {
  event.waitUntil((async () => {
    const cache = await caches.open(CACHE);
    await Promise.allSettled(ASSETS.map((url) => cache.add(url)));
    await self.skipWaiting();
  })());
});

self.addEventListener("activate", (event) => {
  event.waitUntil((async () => {
    const keys = await caches.keys();
    await Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k)));
    await self.clients.claim();
  })());
});

self.addEventListener("fetch", (event) => {
  const req = event.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;
  // 服务端 API 始终直连，保证电脑模式下的数据实时性
  if (url.pathname.startsWith("/api/")) return;

  event.respondWith((async () => {
    const cache = await caches.open(CACHE);
    const hit = await cache.match(req, { ignoreSearch: true });
    const network = fetch(req).then((resp) => {
      if (resp.ok) cache.put(req, resp.clone());
      return resp;
    }).catch(() => null);
    if (hit) {
      // 缓存优先，后台静默更新
      event.waitUntil(network);
      return hit;
    }
    const resp = await network;
    if (resp) return resp;
    if (req.mode === "navigate") return cache.match("/index.html");
    return new Response("离线资源不可用", { status: 503 });
  })());
});
