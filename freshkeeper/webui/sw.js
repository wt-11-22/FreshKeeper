/* FreshKeeper Service Worker：由 tools/export_web_data.py 生成，缓存应用外壳与分类图片 */
const CACHE = "freshkeeper-shell-v5-0.4.0";
const ASSETS = [
  "/", "/index.html", "/style.css", "/data.js",
  "/local-engine.js", "/app.js", "/manifest.webmanifest",
  "/icon-180.png", "/icon-192.png", "/icon-512.png",
  "/categories/01-vegetables.svg",
  "/categories/02-leafy-greens.png",
  "/categories/03-brassicas.png",
  "/categories/04-root-vegetables.png",
  "/categories/05-fruiting-vegetables.png",
  "/categories/06-fresh-beans.png",
  "/categories/07-mushrooms.png",
  "/categories/08-alliums.png",
  "/categories/09-sprouts.png",
  "/categories/10-cabbages.png",
  "/categories/11-tubers.png",
  "/categories/12-squash.png",
  "/categories/13-fruits.svg",
  "/categories/14-pome-fruits.png",
  "/categories/15-stone-fruits.png",
  "/categories/16-berries.png",
  "/categories/17-citrus.png",
  "/categories/18-tropical-fruits.png",
  "/categories/19-melons.svg",
  "/categories/20-dried-fruits.png",
  "/categories/21-meat-and-eggs.svg",
  "/categories/22-pork.png",
  "/categories/23-beef.png",
  "/categories/24-lamb.png",
  "/categories/25-poultry.png",
  "/categories/26-eggs.png",
  "/categories/27-processed-meat.png",
  "/categories/28-seafood.svg",
  "/categories/29-fish.png",
  "/categories/30-shrimp-and-crab.png",
  "/categories/31-shellfish.png",
  "/categories/32-mollusks.png",
  "/categories/33-dairy.svg",
  "/categories/34-milk.png",
  "/categories/35-yogurt.png",
  "/categories/36-cheese.png",
  "/categories/37-soy-products.png",
  "/categories/38-legumes.png",
  "/categories/39-nuts-and-seeds.png",
  "/categories/40-staples.svg",
  "/categories/41-grains.png",
  "/categories/42-whole-grains.png",
  "/categories/43-noodles-and-pasta.png",
  "/categories/44-bread-and-bakery.png",
  "/categories/45-seasonings.svg",
  "/categories/46-sauces.png",
  "/categories/47-spices.png",
  "/categories/48-cooking-oil.png",
  "/categories/49-sugar-and-honey.png",
  "/categories/50-pickles.png",
  "/categories/51-frozen.svg",
  "/categories/52-frozen-desserts.png",
  "/categories/53-frozen-vegetables.png",
  "/categories/54-beverages.png",
  "/categories/55-alcohol.png",
  "/categories/56-snacks.png",
  "/categories/57-other.svg",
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
