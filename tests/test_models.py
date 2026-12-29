"""模型与日期解析测试。"""

import unittest
from datetime import date, timedelta

from freshkeeper.models import Item, Staple, parse_date
from tests.helpers import make_item


class ParseDateTests(unittest.TestCase):
    def test_accepts_date(self):
        self.assertEqual(parse_date(date(2026, 1, 2)), date(2026, 1, 2))

    def test_accepts_iso_string(self):
        self.assertEqual(parse_date("2026-01-02"), date(2026, 1, 2))
        self.assertEqual(parse_date("2026-01-02T10:00:00"), date(2026, 1, 2))

    def test_rejects_empty_or_invalid(self):
        for value in (None, "", "not-a-date"):
            with self.assertRaises(ValueError):
                parse_date(value)


class ItemTests(unittest.TestCase):
    def test_normalize_derives_expiry_from_shelf_life(self):
        item = Item(
            name="  苹果 ", purchased_at=date(2026, 12, 1), shelf_life_days=10,
            quantity="3", price="12.5",
        ).normalize()
        self.assertEqual(item.name, "苹果")
        self.assertEqual(item.expires_at, date(2026, 12, 11))
        self.assertEqual(item.quantity, 3.0)
        self.assertEqual(item.price, 12.5)

    def test_explicit_expiry_takes_precedence(self):
        item = Item(
            name="苹果", purchased_at=date(2026, 12, 1),
            expires_at=date(2026, 12, 20), shelf_life_days=10,
        ).normalize()
        self.assertEqual(item.expires_at, date(2026, 12, 20))

    def test_missing_expiry_raises(self):
        with self.assertRaises(ValueError):
            Item(name="苹果", purchased_at=date(2026, 12, 1)).normalize()

    def test_blank_name_raises(self):
        with self.assertRaises(ValueError):
            Item(name="  ", shelf_life_days=3).normalize()

    def test_negative_numbers_raise(self):
        for kwargs in ({"quantity": -1, "shelf_life_days": 3}, {"price": -2, "shelf_life_days": 3}):
            with self.assertRaises(ValueError):
                Item(name="苹果", **kwargs).normalize()

    def test_negative_shelf_life_raises(self):
        with self.assertRaises(ValueError):
            Item(name="苹果", shelf_life_days=-2).normalize()

    def test_days_left(self):
        item = make_item(days_left=4)
        self.assertEqual(item.days_left(date(2026, 12, 29)), 4)
        self.assertEqual(item.days_left(date(2027, 1, 5)), -3)

    def test_unit_price(self):
        item = make_item(quantity=4, price=20)
        self.assertEqual(item.unit_price(), 5.0)
        item.quantity = 0
        self.assertEqual(item.unit_price(), 0.0)

    def test_roundtrip_dict(self):
        item = make_item(name="西红柿", consumed_at=date(2026, 12, 28), waste_reason="发霉")
        item.id = 7
        restored = Item.from_dict(item.to_dict())
        self.assertEqual(restored.name, "西红柿")
        self.assertEqual(restored.id, 7)
        self.assertEqual(restored.consumed_at, date(2026, 12, 28))
        self.assertEqual(restored.waste_reason, "发霉")
        self.assertEqual(restored.expires_at, item.expires_at)


class StapleTests(unittest.TestCase):
    def test_normalize(self):
        s = Staple(name=" 鸡蛋 ", min_quantity=6, unit="个").normalize()
        self.assertEqual(s.name, "鸡蛋")
        self.assertEqual(s.min_quantity, 6.0)

    def test_invalid_name_or_quantity(self):
        with self.assertRaises(ValueError):
            Staple(name=" ", min_quantity=1).normalize()
        with self.assertRaises(ValueError):
            Staple(name="鸡蛋", min_quantity=-1).normalize()


if __name__ == "__main__":
    unittest.main()
