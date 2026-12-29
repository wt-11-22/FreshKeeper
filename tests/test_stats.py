"""统计模块测试。"""

import unittest
from datetime import date

from freshkeeper import stats
from tests.helpers import make_item

TODAY = date(2026, 12, 29)


def event(action, amount, happened_at="2026-12-28", category="蔬菜"):
    return {
        "action": action, "amount": amount,
        "happened_at": happened_at, "category": category,
    }


class StatsTests(unittest.TestCase):
    def test_empty_stats(self):
        s = stats.compute_stats([], [], TODAY)
        self.assertEqual(s.item_count, 0)
        self.assertEqual(s.total_value, 0)
        self.assertEqual(s.waste_rate, 0)
        self.assertIn("没有浪费记录", stats.format_stats(s))

    def test_inventory_counts(self):
        items = [
            make_item(name="青菜", days_left=1, price=5),
            make_item(name="牛奶", days_left=3, price=12),
            make_item(name="苹果", days_left=-2, price=8),
            make_item(name="大米", days_left=100, price=40),
            make_item(name="已吃", days_left=1, consumed_at=TODAY),
        ]
        s = stats.compute_stats(items, [], TODAY)
        self.assertEqual(s.item_count, 4)
        self.assertEqual(s.total_value, 65)
        self.assertEqual(s.expiring_count, 2)
        self.assertEqual(s.expired_count, 1)

    def test_waste_rate_and_categories(self):
        events = [
            event("add", 20, category="乳品"),
            event("consume", 30, category="蔬菜"),
            event("waste", 10, category="蔬菜"),
            event("waste", 10, category="水果"),
            event("waste", 100, happened_at="2026-01-01", category="肉蛋"),
        ]
        s = stats.compute_stats([], events, TODAY, days=30)
        self.assertEqual(s.add_count, 1)
        self.assertEqual(s.consume_count, 1)
        self.assertEqual(s.waste_count, 2)
        self.assertEqual(s.waste_amount, 20)
        self.assertEqual(s.consumed_amount, 30)
        self.assertAlmostEqual(s.waste_rate, 20 / 50, places=4)
        self.assertEqual(s.top_waste_categories, {"蔬菜": 10, "水果": 10})

    def test_format_stats_includes_bar_and_categories(self):
        s = stats.compute_stats(
            [make_item(name="青菜", days_left=2, price=6)],
            [event("waste", 10, category="乳品")],
            TODAY,
        )
        text = stats.format_stats(s)
        self.assertIn("浪费占比 100.0%", text)
        self.assertIn("乳品：10.00 元", text)
        self.assertIn("#", text)


if __name__ == "__main__":
    unittest.main()
