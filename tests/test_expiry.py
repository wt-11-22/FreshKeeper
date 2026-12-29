"""保质期分级与提醒测试。"""

import unittest
from datetime import date

from freshkeeper import expiry
from tests.helpers import make_item

TODAY = date(2026, 12, 29)


class StatusTests(unittest.TestCase):
    def test_boundaries(self):
        cases = {
            -3: expiry.EXPIRED,
            -1: expiry.EXPIRED,
            0: expiry.TODAY,
            1: expiry.URGENT,
            2: expiry.URGENT,
            3: expiry.SOON,
            7: expiry.SOON,
            8: expiry.FRESH,
        }
        for days, expected in cases.items():
            with self.subTest(days=days):
                self.assertEqual(expiry.status_of(make_item(days_left=days), TODAY), expected)

    def test_rank_order(self):
        self.assertLess(expiry.status_rank(expiry.EXPIRED), expiry.status_rank(expiry.TODAY))
        self.assertLess(expiry.status_rank(expiry.URGENT), expiry.status_rank(expiry.SOON))
        self.assertLess(expiry.status_rank(expiry.SOON), expiry.status_rank(expiry.FRESH))


class AlertTests(unittest.TestCase):
    def test_sort_by_urgency(self):
        items = [
            make_item(name="新鲜牛奶", days_left=20),
            make_item(name="临期酸奶", days_left=5),
            make_item(name="今天青菜", days_left=0),
            make_item(name="过期面包", days_left=-2),
            make_item(name="明天鸡蛋", days_left=1),
        ]
        alerts = expiry.alert_items(items, TODAY, within_days=7)
        self.assertEqual(
            [i.name for i, _ in alerts],
            ["过期面包", "今天青菜", "明天鸡蛋", "临期酸奶"],
        )

    def test_excludes_consumed_and_fresh(self):
        items = [
            make_item(name="已吃", days_left=1, consumed_at=TODAY),
            make_item(name="新鲜", days_left=30),
        ]
        self.assertEqual(expiry.alert_items(items, TODAY, within_days=7), [])

    def test_format_alerts_empty_and_nonempty(self):
        self.assertIn("没有临期", expiry.format_alerts([], TODAY))
        items = [make_item(name="过期奶", days_left=-1), make_item(name="青菜", days_left=1)]
        text = expiry.format_alerts(items, TODAY)
        self.assertIn("已过期 1 项", text)
        self.assertIn("青菜", text)
        self.assertIn("还剩 1 天", text)


if __name__ == "__main__":
    unittest.main()
