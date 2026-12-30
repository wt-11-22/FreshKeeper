"""把 Python 核心静态数据同步为浏览器可用的 data.js，避免双端数据漂移。

运行：python tools/export_web_data.py
CI 会校验生成结果是否与仓库中的 data.js 一致。
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from freshkeeper import __version__  # noqa: E402
from freshkeeper.aliases import ALIASES, ALT_INITIALS, CHAR_INITIALS  # noqa: E402
from freshkeeper.categories import (  # noqa: E402
    CATEGORY_GROUPS,
    CATEGORY_IMAGES,
    CATEGORY_SLUGS,
    category_group,
    validate_catalog,
)
from freshkeeper.models import CATEGORIES, LOCATIONS  # noqa: E402
from freshkeeper.presets import (  # noqa: E402
    CATEGORY_DEFAULTS, DATA as PRESET_DATA,
    OPENED_CATEGORY_DEFAULTS, OPENED_DATA,
)
from freshkeeper.recipes import RECIPES  # noqa: E402


def payload() -> dict:
    validate_catalog()
    return {
        "version": __version__,
        "categories": list(CATEGORIES),
        "locations": list(LOCATIONS),
        "categoryGroups": {g: list(cats) for g, cats in CATEGORY_GROUPS},
        "categoryGroup": {c: category_group(c) for c in CATEGORIES},
        "categoryImages": dict(CATEGORY_IMAGES),
        "categorySlugs": dict(CATEGORY_SLUGS),
        "imageCredit": "分类图片来源：TheMealDB · Twemoji（CC-BY-4.0）",
        "presetData": {k: list(v) for k, v in PRESET_DATA.items()},
        "categoryDefaults": {k: list(v) for k, v in CATEGORY_DEFAULTS.items()},
        "openedData": {k: v for k, v in OPENED_DATA.items()},
        "openedCategoryDefaults": {k: v for k, v in OPENED_CATEGORY_DEFAULTS.items()},
        "aliases": {k: list(v) for k, v in ALIASES.items()},
        "charInitials": dict(CHAR_INITIALS),
        "altInitials": dict(ALT_INITIALS),
        "recipes": [
            {
                "name": r.name,
                "ingredients": list(r.ingredients),
                "steps": r.steps,
                "minutes": r.minutes,
                "tags": list(r.tags),
            }
            for r in RECIPES
        ],
        "demoSamples": [
            ["西红柿", "蔬菜", 3, "个", 2, "保鲜抽屉", 8.5],
            ["青菜", "蔬菜", 1, "把", 1, "保鲜抽屉", 4.0],
            ["鸡蛋", "肉蛋", 10, "个", 12, "冷藏", 12.0],
            ["牛奶", "乳品", 2, "盒", 3, "冷藏", 16.0],
            ["酸奶", "乳品", 4, "杯", 9, "冷藏", 20.0],
            ["米饭", "主食", 2, "份", 1, "冷藏", 6.0],
            ["青椒", "蔬菜", 2, "个", 4, "保鲜抽屉", 4.5],
            ["土豆", "蔬菜", 4, "个", 20, "常温", 7.0],
            ["蒜", "调味", 1, "头", 60, "常温", 3.0],
            ["面条", "主食", 1, "把", 180, "干货柜", 5.0],
            ["豆腐", "豆制品", 1, "盒", 2, "冷藏", 3.5],
            ["苹果", "水果", 5, "个", 14, "冷藏", 15.0],
        ],
        "demoHistory": [
            ["西红柿炒蛋", "蔬菜", 2, "个", 6.0],
            ["青菜", "蔬菜", 1, "把", 4.0],
            ["牛奶", "乳品", 1, "盒", 8.0],
            ["鸡蛋", "肉蛋", 2, "个", 2.4],
            ["米饭", "主食", 1, "份", 3.0],
            ["酸奶", "乳品", 2, "杯", 10.0],
            ["苹果", "水果", 1, "个", 3.0],
        ],
        "demoStaples": [
            ["鸡蛋", "肉蛋", 6, "个"],
            ["牛奶", "乳品", 2, "盒"],
            ["青菜", "蔬菜", 1, "把"],
            ["西红柿", "蔬菜", 2, "个"],
            ["豆腐", "豆制品", 1, "盒"],
            ["蒜", "调味", 1, "头"],
        ],
    }


def render() -> str:
    body = json.dumps(payload(), ensure_ascii=False, separators=(",", ":"))
    return (
        "/* 由 tools/export_web_data.py 自动生成，请勿手工修改；"
        "与 Python 核心数据保持一致 */\n"
        "(function (root, factory) {\n"
        "  const value = factory();\n"
        "  if (typeof module === \"object\" && module.exports) module.exports = value;\n"
        "  else root.FK_DATA = value;\n"
        "})(typeof globalThis !== \"undefined\" ? globalThis : this, () => (" + body + "));\n"
    )


def render_sw() -> str:
    """生成 Service Worker，预缓存所有分类图片以保证离线图鉴可用。"""
    images = "\n".join(
        f'  "/categories/{name}",' for name in CATEGORY_IMAGES.values()
    )
    return f'''/* FreshKeeper Service Worker：由 tools/export_web_data.py 生成，缓存应用外壳与分类图片 */
const CACHE = "freshkeeper-shell-v6-{__version__}";
const ASSETS = [
  "/", "/index.html", "/style.css", "/data.js",
  "/local-engine.js", "/app.js", "/manifest.webmanifest",
  "/icon-180.png", "/icon-192.png", "/icon-512.png",
{images}
];

self.addEventListener("install", (event) => {{
  event.waitUntil((async () => {{
    const cache = await caches.open(CACHE);
    await Promise.allSettled(ASSETS.map((url) => cache.add(url)));
    await self.skipWaiting();
  }})());
}});

self.addEventListener("activate", (event) => {{
  event.waitUntil((async () => {{
    const keys = await caches.keys();
    await Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k)));
    await self.clients.claim();
  }})());
}});

self.addEventListener("fetch", (event) => {{
  const req = event.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;
  // 服务端 API 始终直连，保证电脑模式下的数据实时性
  if (url.pathname.startsWith("/api/")) return;

  event.respondWith((async () => {{
    const cache = await caches.open(CACHE);
    const hit = await cache.match(req, {{ ignoreSearch: true }});
    const network = fetch(req).then((resp) => {{
      if (resp.ok) cache.put(req, resp.clone());
      return resp;
    }}).catch(() => null);
    if (hit) {{
      // 缓存优先，后台静默更新
      event.waitUntil(network);
      return hit;
    }}
    const resp = await network;
    if (resp) return resp;
    if (req.mode === "navigate") return cache.match("/index.html");
    return new Response("离线资源不可用", {{ status: 503 }});
  }})());
}});
'''


def main() -> int:
    target = ROOT / "freshkeeper" / "webui" / "data.js"
    sw_target = ROOT / "freshkeeper" / "webui" / "sw.js"
    text = render()
    sw_text = render_sw()
    if "--check" in sys.argv:
        ok = (target.is_file() and target.read_text(encoding="utf-8") == text
              and sw_target.is_file() and sw_target.read_text(encoding="utf-8") == sw_text)
        print("data.js & sw.js in sync:", ok)
        return 0 if ok else 1
    target.write_text(text, encoding="utf-8")
    sw_target.write_text(sw_text, encoding="utf-8")
    print("wrote", target, len(text), "bytes;", sw_target, len(sw_text), "bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
