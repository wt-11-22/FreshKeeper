"""食物分类图鉴与图片一一对应测试。"""

from __future__ import annotations

import json
import subprocess
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from freshkeeper.categories import (
    CATEGORY_GROUPS,
    CATEGORY_IMAGES,
    CATEGORY_SLUGS,
    IMAGE_SOURCES,
    all_categories,
    category_image,
    validate_catalog,
)
from freshkeeper.models import CATEGORIES, LOCATIONS
from freshkeeper.presets import CATEGORY_DEFAULTS, DATA as PRESET_DATA
from freshkeeper.web import WEBUI_DIR

ROOT = Path(__file__).resolve().parent.parent
IMG_DIR = WEBUI_DIR / "categories"


class CategoryCatalogTest(unittest.TestCase):
    def test_catalog_valid_and_extensive(self):
        validate_catalog()
        cats = all_categories()
        self.assertEqual(cats, CATEGORIES)
        self.assertGreaterEqual(len(cats), 50)
        self.assertEqual(len(set(cats)), len(cats))
        self.assertEqual(len(CATEGORY_GROUPS), 8)
        self.assertEqual(sum(len(v) for _, v in CATEGORY_GROUPS), len(cats))
        self.assertEqual(len(CATEGORY_SLUGS), len(cats))
        self.assertEqual(len(IMAGE_SOURCES), len(cats))

    def test_one_image_per_category_and_files_intact(self):
        self.assertEqual(set(CATEGORY_IMAGES.values()), set(category_image(c) for c in CATEGORIES))
        self.assertEqual(len(set(CATEGORY_IMAGES.values())), len(CATEGORIES))
        actual = {p.name for p in IMG_DIR.iterdir() if p.suffix in (".png", ".svg")}
        self.assertEqual(actual, set(CATEGORY_IMAGES.values()), "图片目录与分类映射必须严格一一对应")
        for cat, filename in CATEGORY_IMAGES.items():
            with self.subTest(category=cat):
                path = IMG_DIR / filename
                raw = path.read_bytes()
                self.assertGreater(len(raw), 500, filename)
                if path.suffix == ".png":
                    self.assertTrue(raw.startswith(b"\x89PNG\r\n\x1a\n"), filename)
                else:
                    ET.fromstring(raw.decode("utf-8"))
                    self.assertIn("svg", filename)

    def test_presets_and_defaults_cover_all_categories(self):
        for cat in CATEGORIES:
            self.assertIn(cat, CATEGORY_DEFAULTS, cat)
            days, loc = CATEGORY_DEFAULTS[cat]
            self.assertGreaterEqual(days, 1)
            self.assertIn(loc, LOCATIONS)
        self.assertGreaterEqual(len(PRESET_DATA), 250)
        for days, loc, cat in PRESET_DATA.values():
            self.assertIn(cat, CATEGORIES)
            self.assertIn(loc, LOCATIONS)
            self.assertGreaterEqual(days, 1)

    def test_webui_uses_images_and_export_matches(self):
        app = (WEBUI_DIR / "app.js").read_text(encoding="utf-8")
        self.assertNotIn("CAT_EMOJI", app, "前端应使用分类实拍图而非文字 emoji")
        self.assertIn("categoryImages", app)
        sw = (WEBUI_DIR / "sw.js").read_text(encoding="utf-8")
        for filename in CATEGORY_IMAGES.values():
            self.assertIn("/categories/" + filename, sw)
        html = (WEBUI_DIR / "index.html").read_text(encoding="utf-8")
        self.assertNotIn("/assets/", html, "静态资源路径应同时兼容本地服务与静态托管")

        proc = subprocess.run(
            ["node", "-e", "process.stdout.write(JSON.stringify(require('./freshkeeper/webui/data.js').categoryImages))"],
            cwd=str(ROOT), capture_output=True, text=True, check=True,
        )
        self.assertEqual(json.loads(proc.stdout), CATEGORY_IMAGES)


if __name__ == "__main__":
    unittest.main()
