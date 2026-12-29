"""食材保质期预设与建议测试。"""

import unittest

from freshkeeper import presets
from freshkeeper.models import CATEGORIES, LOCATIONS


class PresetTests(unittest.TestCase):
    def test_exact_match(self):
        p = presets.suggest("牛奶")
        self.assertEqual((p.shelf_life_days, p.location, p.category), (7, "冷藏", "乳品"))
        self.assertEqual(p.matched_key, "牛奶")
        self.assertIn("牛奶", presets.describe(p))

    def test_substring_match_prefers_longest_key(self):
        p = presets.suggest("有机纯牛奶")
        self.assertEqual(p.matched_key, "牛奶")
        self.assertEqual(p.shelf_life_days, 7)

    def test_single_char_key_does_not_overmatch(self):
        p = presets.suggest("新鲜大葱")
        self.assertEqual(p.matched_key, "葱")
        self.assertEqual(p.shelf_life_days, 7)

    def test_explicit_category_respected(self):
        p = presets.suggest("张三的私房菜", category="冷冻")
        self.assertEqual(p.category, "冷冻")
        self.assertEqual(p.shelf_life_days, 90)
        self.assertEqual(p.location, "冷冻")
        self.assertEqual(p.matched_key, "")

    def test_unknown_falls_back_to_general(self):
        p = presets.suggest("自制酱料")
        self.assertEqual(p.category, "其他")
        self.assertEqual(p.shelf_life_days, 7)
        self.assertIn("默认建议", presets.describe(p))

    def test_all_presets_valid(self):
        self.assertGreaterEqual(len(presets.DATA), 60)
        for key, (days, location, category) in presets.DATA.items():
            with self.subTest(key=key):
                self.assertTrue(key.strip())
                self.assertGreaterEqual(days, 1)
                self.assertIn(location, LOCATIONS)
                self.assertIn(category, CATEGORIES)
        for category, (days, location) in presets.CATEGORY_DEFAULTS.items():
            self.assertIn(category, CATEGORIES)
            self.assertGreaterEqual(days, 1)
            self.assertIn(location, LOCATIONS)


if __name__ == "__main__":
    unittest.main()
