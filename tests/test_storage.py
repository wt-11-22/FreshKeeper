"""SQLite 存储、消耗折算与备份恢复测试。"""

import csv
import json
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

from freshkeeper.models import Item, Staple
from freshkeeper.storage import Storage
from tests.helpers import make_item, make_staple

TODAY = date(2026, 12, 29)


class StorageTests(unittest.TestCase):
    def setUp(self):
        self.store = Storage(":memory:")
        self.addCleanup(self.store.close)

    def test_add_get_list_delete(self):
        item = self.store.add(make_item(name="牛奶", days_left=3))
        self.assertIsNotNone(item.id)
        self.assertEqual(self.store.get(item.id).name, "牛奶")
        self.assertEqual(len(self.store.list_items()), 1)
        self.assertTrue(self.store.delete(item.id))
        self.assertIsNone(self.store.get(item.id))
        self.assertFalse(self.store.delete(item.id))

    def test_filters(self):
        self.store.add(make_item(name="牛奶", category="乳品", location="冷藏", days_left=3))
        self.store.add(make_item(name="苹果", category="水果", location="常温", days_left=20))
        self.assertEqual(len(self.store.list_items(category="乳品")), 1)
        self.assertEqual(len(self.store.list_items(location="常温")), 1)
        self.assertEqual(len(self.store.list_items(status="临期(3-7天)", today=TODAY)), 1)

    def test_update(self):
        item = self.store.add(make_item(name="牛奶"))
        updated = self.store.update(item.id, quantity=5, note="全家喝")
        self.assertEqual(updated.quantity, 5)
        self.assertEqual(updated.note, "全家喝")
        self.assertEqual(self.store.get(item.id).quantity, 5)
        with self.assertRaises(ValueError):
            self.store.update(item.id, nonexistent=1)
        self.assertIsNone(self.store.update(9999, quantity=1))

    def test_full_consume_records_waste_event(self):
        item = self.store.add(make_item(name="青菜", quantity=2, unit="把", price=8, days_left=-1))
        result = self.store.consume(item.id, today=TODAY, wasted=True, reason="腐烂")
        self.assertIsNotNone(result.consumed_at)
        self.assertEqual(result.waste_reason, "腐烂")
        self.assertEqual(self.store.list_items(), [])
        events = self.store.events(action="waste")
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["amount"], 8)
        self.assertEqual(events[0]["reason"], "腐烂")

    def test_partial_consume_prorates_price(self):
        item = self.store.add(make_item(name="鸡蛋", quantity=10, unit="个", price=12, days_left=5))
        remaining = self.store.consume(item.id, quantity=3, today=TODAY)
        self.assertEqual(remaining.quantity, 7)
        self.assertAlmostEqual(remaining.price, 8.4, places=4)
        self.assertIsNone(remaining.consumed_at)
        events = self.store.events(action="consume")
        self.assertEqual(len(events), 1)
        self.assertAlmostEqual(events[0]["amount"], 3.6, places=4)

    def test_consume_invalid_quantity(self):
        item = self.store.add(make_item(quantity=2))
        with self.assertRaises(ValueError):
            self.store.consume(item.id, quantity=0)
        with self.assertRaises(ValueError):
            self.store.consume(item.id, quantity=5)
        self.store.consume(item.id)
        self.assertIsNone(self.store.consume(item.id))

    def test_staples_crud(self):
        self.store.add_staple(make_staple(name="鸡蛋", min_quantity=6, unit="个"))
        self.store.add_staple(make_staple(name="鸡蛋", min_quantity=10, unit="个"))
        self.assertEqual(len(self.store.list_staples()), 1)
        self.assertEqual(self.store.list_staples()[0].min_quantity, 10)
        self.assertTrue(self.store.remove_staple("鸡蛋"))
        self.assertFalse(self.store.remove_staple("鸡蛋"))

    def test_json_backup_roundtrip(self):
        self.store.add(make_item(name="牛奶"))
        self.store.add_staple(make_staple(name="牛奶"))
        self.store.log_add_event(self.store.list_items()[0], TODAY)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "backup.json"
            self.store.export_json(path)
            payload = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(payload["format"], "freshkeeper-backup")

            fresh = Storage(":memory:")
            self.addCleanup(fresh.close)
            counts = fresh.import_json(path)
            self.assertEqual(counts, {"items": 1, "staples": 1, "events": 1})
            self.assertEqual(fresh.list_items()[0].name, "牛奶")
            self.assertEqual(len(fresh.events()), 1)

    def test_json_replace_clears_existing(self):
        self.store.add(make_item(name="旧食材"))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "backup.json"
            other = Storage(":memory:")
            self.addCleanup(other.close)
            other.add(make_item(name="新食材"))
            other.export_json(path)
            self.store.import_json(path, merge=False)
            self.assertEqual([i.name for i in self.store.list_items()], ["新食材"])

    def test_invalid_json_backup(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad.json"
            path.write_text('{"format": "unknown"}', encoding="utf-8")
            with self.assertRaises(ValueError):
                self.store.import_json(path)

    def test_csv_export_import(self):
        self.store.add(make_item(name="土豆", quantity=3, unit="个", price=6))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "items.csv"
            self.store.export_csv(path)
            with path.open("r", encoding="utf-8-sig", newline="") as fh:
                rows = list(csv.DictReader(fh))
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["name"], "土豆")

            fresh = Storage(":memory:")
            self.addCleanup(fresh.close)
            self.assertEqual(fresh.import_csv(path), 1)
            self.assertEqual(fresh.list_items()[0].name, "土豆")

    def test_file_backup_creates_parent_dir(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "nested" / "fk.db"
            with Storage(db) as store:
                store.add(make_item(name="番茄"))
            self.assertTrue(db.exists())
            with Storage(db) as reopened:
                self.assertEqual(len(reopened.list_items()), 1)

    def test_env_var_db_path(self):
        import os
        with tempfile.TemporaryDirectory() as tmp:
            os.environ["FRESHKEEPER_DB"] = str(Path(tmp) / "env.db")
            try:
                with Storage() as store:
                    self.assertIn("env.db", store.db_path)
            finally:
                os.environ.pop("FRESHKEEPER_DB", None)


if __name__ == "__main__":
    unittest.main()
