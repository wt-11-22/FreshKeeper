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
from freshkeeper.models import CATEGORIES, LOCATIONS  # noqa: E402
from freshkeeper.presets import CATEGORY_DEFAULTS, DATA as PRESET_DATA  # noqa: E402
from freshkeeper.recipes import RECIPES  # noqa: E402


def payload() -> dict:
    return {
        "version": __version__,
        "categories": list(CATEGORIES),
        "locations": list(LOCATIONS),
        "presetData": {k: list(v) for k, v in PRESET_DATA.items()},
        "categoryDefaults": {k: list(v) for k, v in CATEGORY_DEFAULTS.items()},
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


def main() -> int:
    target = ROOT / "freshkeeper" / "webui" / "data.js"
    text = render()
    if "--check" in sys.argv:
        ok = target.is_file() and target.read_text(encoding="utf-8") == text
        print("data.js in sync:" , ok)
        return 0 if ok else 1
    target.write_text(text, encoding="utf-8")
    print("wrote", target, len(text), "bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
