"""采购清单生成测试。"""

import unittest
from datetime import date

from freshkeeper import shopping
from tests.helpers import make_item, make_staple

TODAY = date(2026, 12, 29)


class ShoppingTests(unittest.TestCase):
    def test_shortage_calculation(self):
        items = [make_item(name="牛奶", quantity=1, unit="盒", days_left=5)]
        staples = [make_staple(name="牛奶", min_quantity=3, unit="盒")]
        entries = shopping.build_shopping_list(items, staples, TODAY)
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0].needed, 2)
        self.assertIn("现有 1盒", entries[0].reason)

    def test_sufficient_stock_omitted(self):
        items = [make_item(name="牛奶", quantity=3, unit="盒", days_left=5)]
        staples = [make_staple(name="牛奶", min_quantity=2, unit="盒")]
        self.assertEqual(shopping.build_shopping_list(items, staples, TODAY), [])

    def test_expired_stock_does_not_count(self):
        items = [make_item(name="牛奶", quantity=5, unit="盒", days_left=-2)]
        staples = [make_staple(name="牛奶", min_quantity=2, unit="盒")]
        entries = shopping.build_shopping_list(items, staples, TODAY)
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0].needed, 2)

    def test_extra_items_and_sorting(self):
        items = []
        staples = [make_staple(name="鸡蛋", category="肉蛋", min_quantity=6, unit="个")]
        entries = shopping.build_shopping_list(items, staples, TODAY, extra=["纸巾"])
        self.assertEqual([e.name for e in entries], ["纸巾", "鸡蛋"])

    def test_format_output(self):
        items = [make_item(name="青菜", category="蔬菜", quantity=1, unit="把", days_left=1)]
        staples = [make_staple(name="青菜", min_quantity=3, unit="把")]
        entries = shopping.build_shopping_list(items, staples, TODAY)
        text = shopping.format_shopping_list(entries, items, TODAY)
        self.assertIn("采购清单", text)
        self.assertIn("青菜 × 2把", text)
        self.assertIn("先吃完这些临期食材", text)
        self.assertIn("常备食材库存充足", shopping.format_shopping_list([], [], TODAY))


if __name__ == "__main__":
    unittest.main()
