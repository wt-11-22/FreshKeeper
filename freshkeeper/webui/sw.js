/* FreshKeeper Service Worker：由 tools/export_web_data.py 生成，缓存应用外壳与分类图片 */
const CACHE = "freshkeeper-shell-v4-0.4.0";
const ASSETS = [
  "/", "/index.html", "/assets/style.css", "/assets/data.js",
  "/assets/local-engine.js", "/assets/app.js", "/assets/manifest.webmanifest",
  "/assets/icon-180.png", "/assets/icon-192.png", "/assets/icon-512.png",
  "/assets/categories/01-vegetables.svg",
  "/assets/categories/02-leafy-greens.png",
  "/assets/categories/03-brassicas.png",
  "/assets/categories/04-root-vegetables.png",
  "/assets/categories/05-fruiting-vegetables.png",
  "/assets/categories/06-fresh-beans.png",
  "/assets/categories/07-mushrooms.png",
  "/assets/categories/08-alliums.png",
  "/assets/categories/09-sprouts.png",
  "/assets/categories/10-cabbages.png",
  "/assets/categories/11-tubers.png",
  "/assets/categories/12-squash.png",
  "/assets/categories/13-fruits.svg",
  "/assets/categories/14-pome-fruits.png",
  "/assets/categories/15-stone-fruits.png",
  "/assets/categories/16-berries.png",
  "/assets/categories/17-citrus.png",
  "/assets/categories/18-tropical-fruits.png",
  "/assets/categories/19-melons.svg",
  "/assets/categories/20-dried-fruits.png",
  "/assets/categories/21-meat-and-eggs.svg",
  "/assets/categories/22-pork.png",
  "/assets/categories/23-beef.png",
  "/assets/categories/24-lamb.png",
  "/assets/categories/25-poultry.png",
  "/assets/categories/26-eggs.png",
  "/assets/categories/27-processed-meat.png",
  "/assets/categories/28-seafood.svg",
  "/assets/categories/29-fish.png",
  "/assets/categories/30-shrimp-and-crab.png",
  "/assets/categories/31-shellfish.png",
  "/assets/categories/32-mollusks.png",
  "/assets/categories/33-dairy.svg",
  "/assets/categories/34-milk.png",
  "/assets/categories/35-yogurt.png",
  "/assets/categories/36-cheese.png",
  "/assets/categories/37-soy-products.png",
  "/assets/categories/38-legumes.png",
  "/assets/categories/39-nuts-and-seeds.png",
  "/assets/categories/40-staples.svg",
  "/assets/categories/41-grains.png",
  "/assets/categories/42-whole-grains.png",
  "/assets/categories/43-noodles-and-pasta.png",
  "/assets/categories/44-bread-and-bakery.png",
  "/assets/categories/45-seasonings.svg",
  "/assets/categories/46-sauces.png",
  "/assets/categories/47-spices.png",
  "/assets/categories/48-cooking-oil.png",
  "/assets/categories/49-sugar-and-honey.png",
  "/assets/categories/50-pickles.png",
  "/assets/categories/51-frozen.svg",
  "/assets/categories/52-frozen-desserts.png",
  "/assets/categories/53-frozen-vegetables.png",
  "/assets/categories/54-beverages.png",
  "/assets/categories/55-alcohol.png",
  "/assets/categories/56-snacks.png",
  "/assets/categories/57-other.svg",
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
