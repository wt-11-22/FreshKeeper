"""别名、拼音首字母检索与开封后保质期测试。"""

import unittest
from datetime import date, timedelta
from urllib.parse import parse_qs

from freshkeeper import aliases, presets, storage
from freshkeeper.models import Item
from freshkeeper.web import WebService


class AliasTests(unittest.TestCase):
    def test_canonical_and_alias_matching(self):
        self.assertEqual(aliases.canonical_name("马铃薯"), "土豆")
        self.assertEqual(aliases.canonical_name("洋芋"), "土豆")
        self.assertEqual(aliases.canonical_name("番茄"), "西红柿")
        self.assertTrue(aliases.matches("洋芋", "土豆"))
        self.assertTrue(aliases.matches("番茄", "西红柿"))
        self.assertTrue(aliases.matches("西红柿", "番茄"))
        self.assertFalse(aliases.matches("马铃薯", "西红柿"))

    def test_pinyin_initials(self):
        self.assertEqual(aliases.initials("土豆"), "td")
        self.assertEqual(aliases.initials("牛奶"), "nn")
        self.assertIn("xhs", aliases.initial_variants("西红柿"))
        self.assertTrue(aliases.matches("td", "土豆"))
        self.assertTrue(aliases.matches("xhs", "西红柿"))
        self.assertTrue(aliases.matches("nn", "牛奶"))

    def test_full_char_coverage(self):
        report = aliases.coverage_report()
        self.assertEqual(report["missing"], [], f"缺少首字母的汉字：{''.join(report['missing'])}")

    def test_preset_suggests_via_alias(self):
        self.assertEqual(presets.suggest("洋芋").matched_key, "土豆")
        self.assertEqual(presets.suggest("番茄").matched_key, "西红柿")
        self.assertEqual(presets.suggest("td").matched_key, "土豆")


class OpenedShelfLifeTests(unittest.TestCase):
    def test_item_effective_expiry(self):
        today = date(2026, 1, 1)
        item = Item(
            name="牛奶", purchased_at=today, shelf_life_days=7,
            opened_at=today + timedelta(days=3), opened_shelf_life_days=2,
        ).normalize()
        self.assertEqual(item.expires_at, today + timedelta(days=7))
        self.assertEqual(item.opened_expires_at, today + timedelta(days=5))
        self.assertEqual(item.effective_expires_at(), today + timedelta(days=5))
        self.assertEqual(item.days_left(today + timedelta(days=4)), 1)
        data = item.to_dict()
        self.assertEqual(data["opened_shelf_life_days"], 2)
        self.assertEqual(Item.from_dict(data).effective_expires_at(), today + timedelta(days=5))

    def test_storage_roundtrip_and_migration(self):
        with storage.Storage(":memory:") as store:
            today = date(2026, 1, 1)
            item = Item(
                name="番茄", purchased_at=today, shelf_life_days=7,
                opened_at=today, opened_shelf_life_days=2,
            ).normalize()
            saved = store.add(item)
            loaded = store.get(saved.id)
            self.assertEqual(loaded.opened_shelf_life_days, 2)
            self.assertEqual(loaded.effective_expires_at(), today + timedelta(days=2))
            updated = store.update(saved.id, opened_shelf_life_days=3)
            self.assertEqual(updated.effective_expires_at(), today + timedelta(days=3))
            self.assertIn("opened_shelf_life_days", storage.CSV_FIELDS)
            backup = store.export_json("C:/Users/王涛/AppData/Local/Temp/fk_alias_test_backup.json")
            with storage.Storage(":memory:") as other:
                counts = other.import_json(backup, merge=False)
                self.assertEqual(counts["items"], 1)
                self.assertEqual(other.list_items()[0].opened_shelf_life_days, 3)

    def test_web_api_opened_and_alias_search(self):
        with WebService(":memory:") as svc:
            code, data = svc.handle("GET", "/api/presets?q=洋芋&mode=search",
                                    parse_qs("q=洋芋&mode=search"), {})
            self.assertEqual(code, 200)
            self.assertTrue(any(e["name"] == "土豆" for e in data["items"]))
            code, data = svc.handle("GET", "/api/presets?q=xhs", parse_qs("q=xhs"), {})
            self.assertEqual(code, 200)
            self.assertEqual(data["preset"]["matched_key"], "西红柿")
            code, data = svc.handle("GET", "/api/presets?q=nn", parse_qs("q=nn"), {})
            self.assertEqual(code, 200)
            self.assertEqual(data["preset"]["matched_key"], "牛奶")
            self.assertEqual(data["preset"]["opened_shelf_life_days"], 3)
            code, item = svc.handle("POST", "/api/items", {}, {
                "name": "鲜奶", "opened_at": date.today().isoformat(),
            })
            self.assertEqual(code, 201)
            self.assertEqual(item["opened_shelf_life_days"], presets.opened_days_for("牛奶"))
            self.assertNotEqual(item["effective_expires_at"], item["expires_at"])
            code, item = svc.handle("PUT", f"/api/items/{item['id']}", {}, {"opened": True})
            self.assertEqual(code, 200)
            self.assertTrue(item["opened_at"])


if __name__ == "__main__":
    unittest.main()
