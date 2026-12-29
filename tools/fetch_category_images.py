"""生成食物分类的一一对应图片资源（开发时运行，CI 不需要联网）。

运行：python tools/fetch_category_images.py

来源：
- TheMealDB 食材实拍图 https://www.themealdb.com/images/ingredients/
- Twemoji 开源矢量图 https://github.com/jdecked/twemoji (CC-BY-4.0)

生成结果写入 freshkeeper/webui/categories/，随 PWA 离线分发（HTTP 路径 /assets/categories/）。
"""

from __future__ import annotations

import base64
import concurrent.futures
import subprocess
import sys
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from freshkeeper.categories import (  # noqa: E402
    CATEGORY_GROUPS,
    CATEGORY_IMAGES,
    IMAGE_SOURCES,
    category_group,
    validate_catalog,
)

ASSETS = ROOT / "freshkeeper" / "webui" / "categories"
CACHE = Path(__file__).resolve().parent / ".image_cache"
MEALDB = "https://www.themealdb.com/images/ingredients/{}-small.png"
TWEMOJI = "https://raw.githubusercontent.com/jdecked/twemoji/main/assets/svg/{}.svg"

ATTRIBUTION = """食物分类图片来源与署名
========================

1. 大部分分类图片来自 TheMealDB 的公开食材图库：
   https://www.themealdb.com/
   依据 TheMealDB Terms of Use（https://www.themealdb.com/terms_of_use.php），
   保留来源署名，不做二次售卖；组合图仅将多张食材图排版拼合。

2. 少数无对应实拍的分类（西瓜、购物篮）使用 Twemoji 开源矢量图：
   https://github.com/jdecked/twemoji （CC-BY-4.0，Twemoji Contributors）

3. 每个分类在 freshkeeper/categories.py 中登记唯一图片文件，
   由 tools/fetch_category_images.py 生成；请勿手工替换或错配。
"""


def fetch_bytes(url: str) -> bytes:
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "FreshKeeper/1.0"})
        with urllib.request.urlopen(req, timeout=25) as resp:
            data = resp.read()
    except Exception:
        # 某些网络环境下 Python SSL 握手失败，回退到系统 curl
        proc = subprocess.run(
            ["curl", "-fsSL", "--max-time", "25", url],
            capture_output=True, check=True,
        )
        data = proc.stdout
    if len(data) < 500:
        raise RuntimeError(f"图片过小或异常: {url} ({len(data)} bytes)")
    return data


def needed_ingredients() -> set[str]:
    out: set[str] = set()
    for kind, value in IMAGE_SOURCES.values():
        if kind == "mealdb":
            out.add(str(value))
        elif kind == "collage":
            out.update(value)  # type: ignore[arg-type]
    return out


def download_all() -> dict[str, bytes]:
    CACHE.mkdir(parents=True, exist_ok=True)
    names = sorted(needed_ingredients())

    def one(name: str) -> tuple[str, bytes]:
        target = CACHE / f"{name}.png"
        if target.is_file() and target.stat().st_size > 500:
            return name, target.read_bytes()
        url = MEALDB.format(urllib.parse.quote(name))
        data = fetch_bytes(url)
        if not data.startswith(b"\x89PNG"):
            raise RuntimeError(f"不是合法 PNG: {name}")
        target.write_bytes(data)
        return name, data

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        return dict(pool.map(one, names))


def b64_png(data: bytes) -> str:
    return "data:image/png;base64," + base64.b64encode(data).decode("ascii")


def collage_svg(items: list[bytes], group: str) -> str:
    """把 2-3 张食材实拍图拼成一张专属分类图（柔和圆角卡片风格）。"""
    n = len(items)
    if n == 2:
        boxes = [(24, 34, 118, 118), (98, 88, 118, 118)]
    else:
        boxes = [(18, 40, 104, 104), (68, 24, 112, 112), (118, 86, 104, 104)]
    images = "".join(
        f'<g transform="translate({x},{y})">'
        f'<rect width="{s}" height="{s}" rx="26" fill="#fff" stroke="#e3ece6" stroke-width="2"/>'
        f'<image x="6" y="6" width="{s-12}" height="{s-12}" '
        f'href="{b64_png(data)}" preserveAspectRatio="xMidYMid meet"/>'
        f"</g>"
        for data, (x, y, s, _) in zip(items, boxes)
    )
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
        'viewBox="0 0 240 240" width="240" height="240" role="img" '
        f'aria-label="{group}">'
        '<defs><linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">'
        '<stop offset="0" stop-color="#eef7f1"/><stop offset="1" stop-color="#f8f3e8"/>'
        "</linearGradient></defs>"
        '<rect width="240" height="240" rx="44" fill="url(#bg)"/>'
        + images + "</svg>"
    )


def twemoji_svg(codepoint: str, label: str) -> str:
    raw = fetch_bytes(TWEMOJI.format(codepoint))
    ET.fromstring(raw)  # 确认是合法 SVG
    inner = "data:image/svg+xml;base64," + base64.b64encode(raw).decode("ascii")
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 240 240" width="240" height="240" '
        f'role="img" aria-label="{label}">'
        '<defs><linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">'
        '<stop offset="0" stop-color="#eef7f1"/><stop offset="1" stop-color="#f8f3e8"/>'
        "</linearGradient></defs>"
        '<rect width="240" height="240" rx="44" fill="url(#bg)"/>'
        f'<image x="28" y="28" width="184" height="184" '
        f'preserveAspectRatio="xMidYMid meet" href="{inner}"/>'
        "</svg>"
    )


def main() -> int:
    validate_catalog()
    ASSETS.mkdir(parents=True, exist_ok=True)
    photos = download_all()
    print(f"cached {len(photos)} ingredient photos")

    twemoji_cache: dict[str, str] = {}
    for category, filename in CATEGORY_IMAGES.items():
        kind, value = IMAGE_SOURCES[category]
        target = ASSETS / filename
        group = category_group(category)
        if kind == "mealdb":
            target.write_bytes(photos[str(value)])
        elif kind == "collage":
            target.write_text(
                collage_svg([photos[n] for n in value], group),  # type: ignore[union-attr]
                encoding="utf-8",
            )
        elif kind == "twemoji":
            key = str(value)
            if key not in twemoji_cache:
                twemoji_cache[key] = twemoji_svg(key, group)
            target.write_text(twemoji_cache[key], encoding="utf-8")

    (ASSETS / "ATTRIBUTION.txt").write_text(ATTRIBUTION, encoding="utf-8")

    # 校验目录内图片与分类严格一一对应，无遗漏、无多余、无损坏
    expected = set(CATEGORY_IMAGES.values())
    actual = {p.name for p in ASSETS.iterdir() if p.suffix in (".png", ".svg")}
    if actual != expected:
        raise RuntimeError(f"图片集合不一致: 缺少={expected-actual}, 多余={actual-expected}")
    for name in expected:
        path = ASSETS / name
        if path.stat().st_size < 500:
            raise RuntimeError(f"图片过小: {name}")
        if path.suffix == ".png" and not path.read_bytes().startswith(b"\x89PNG"):
            raise RuntimeError(f"PNG 文件头非法: {name}")
        if path.suffix == ".svg":
            ET.fromstring(path.read_text(encoding="utf-8"))
    print(f"verified {len(expected)} category images in {ASSETS}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
