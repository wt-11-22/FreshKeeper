"""本地 Web 服务与 REST API 的端到端测试（仅标准库）。"""

import http.client
import json
import sys
import tempfile
import threading
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from freshkeeper.web import create_server  # noqa: E402


class WebApiTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = str(Path(self.tmp.name) / "web.db")
        self.server, self.service = create_server(self.db, host="127.0.0.1", port=0)
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.service.close()
        self.tmp.cleanup()

    def req(self, method, path, body=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        headers = {}
        raw = None
        if body is not None:
            raw = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json"
        conn.request(method, path, body=raw, headers=headers)
        resp = conn.getresponse()
        ctype = resp.getheader("Content-Type", "")
        content = resp.read()
        status = resp.status
        conn.close()
        if "application/json" in ctype:
            return status, json.loads(content.decode("utf-8"))
        return status, content

    def test_static_assets_and_state(self):
        for path in ("/", "/assets/style.css", "/assets/app.js"):
            code, data = self.req("GET", path)
            self.assertEqual(code, 200, path)
            self.assertTrue(len(data) > 100)
        code, payload = self.req("GET", "/api/state")
        self.assertEqual(code, 200)
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["data"]["items"], [])
        self.assertIn("stats", payload["data"])
        self.assertIn("suggestions", payload["data"])

    def test_add_auto_preset_update_and_consume(self):
        code, res = self.req("POST", "/api/items", {"name": "牛奶", "quantity": 2, "unit": "盒", "price": 16})
        self.assertEqual(code, 201)
        item = res["data"]
        self.assertEqual(item["category"], "乳品")
        self.assertEqual(item["location"], "冷藏")
        self.assertEqual(item["days_left"], 7)
        self.assertEqual(item["status_key"], "soon")
        iid = item["id"]

        code, res = self.req("PUT", f"/api/items/{iid}", {"days": 1})
        self.assertEqual(code, 200)
        self.assertEqual(res["data"]["days_left"], 1)
        self.assertEqual(res["data"]["status_key"], "urgent")

        code, res = self.req("POST", f"/api/items/{iid}/consume", {"quantity": 1})
        self.assertEqual(code, 200)
        self.assertEqual(res["data"]["quantity"], 1)
        self.assertEqual(res["data"]["price"], 8.0)
        self.assertIsNone(res["data"]["consumed_at"])

        code, res = self.req("POST", f"/api/items/{iid}/consume", {"wasted": True, "reason": "忘了"})
        self.assertEqual(code, 200)
        self.assertIsNotNone(res["data"]["consumed_at"])
        self.assertEqual(res["data"]["waste_reason"], "忘了")

        code, _ = self.req("GET", "/api/items")
        self.assertEqual(code, 200)

    def test_presets_and_staples_shopping(self):
        from urllib.parse import quote
        code, res = self.req("GET", "/api/presets?q=" + quote("西红柿"))
        self.assertEqual(code, 200)
        self.assertEqual(res["data"]["preset"]["shelf_life_days"], 5)
        self.assertGreaterEqual(len(self.req("GET", "/api/presets")[1]["data"]["presets"]), 80)

        code, res = self.req("POST", "/api/staples", {"name": "鸡蛋", "min_quantity": 6, "unit": "个"})
        self.assertEqual(code, 201)
        code, res = self.req("GET", "/api/shopping")
        self.assertEqual(code, 200)
        self.assertEqual(res["data"][0]["name"], "鸡蛋")
        self.assertEqual(res["data"][0]["needed"], 6)

        code, res = self.req("POST", "/api/shopping/purchase", {"name": "鸡蛋", "quantity": 6, "unit": "个"})
        self.assertEqual(code, 201)
        self.assertEqual(res["data"]["days_left"], 30)
        self.assertEqual(self.req("GET", "/api/shopping")[1]["data"], [])
        from urllib.parse import quote
        code, _ = self.req("DELETE", "/api/staples/" + quote("鸡蛋"))
        self.assertEqual(code, 200)

    def test_cook_and_recipes(self):
        for name, days in (("西红柿", 2), ("鸡蛋", 20)):
            self.req("POST", "/api/items", {"name": name, "days": days, "quantity": 3})
        code, res = self.req("GET", "/api/state")
        self.assertEqual(code, 200)
        names = [s["name"] for s in res["data"]["suggestions"]]
        self.assertIn("西红柿炒蛋", names)

        code, res = self.req("POST", "/api/cook", {"name": "西红柿炒蛋"})
        self.assertEqual(code, 200)
        used = {u["name"] for u in res["data"]["used"]}
        self.assertEqual(used, {"西红柿", "鸡蛋"})
        items = {i["name"]: i for i in self.req("GET", "/api/items")[1]["data"]}
        self.assertEqual(items["西红柿"]["quantity"], 2)
        self.assertEqual(items["鸡蛋"]["quantity"], 2)

    def test_backup_demo_reset_and_errors(self):
        self.req("POST", "/api/demo", {})
        self.assertGreaterEqual(len(self.req("GET", "/api/items")[1]["data"]), 10)
        backup = self.req("GET", "/api/backup")[1]["data"]
        self.assertEqual(backup["format"], "freshkeeper-backup")

        code, res = self.req("POST", "/api/reset", {})
        self.assertEqual(code, 200)
        self.assertEqual(self.req("GET", "/api/items")[1]["data"], [])

        code, res = self.req("POST", "/api/backup", {"payload": backup, "merge": True})
        self.assertEqual(code, 200)
        self.assertGreaterEqual(res["data"]["items"], 10)

        for method, path, body in (
            ("POST", "/api/items", {"name": ""}),
            ("POST", "/api/items", {"name": "番茄", "quantity": -1, "days": 3}),
            ("POST", "/api/items/99999/consume", {}),
            ("DELETE", "/api/items/99999", None),
            ("POST", "/api/cook", {"name": "不存在的菜"}),
            ("GET", "/api/unknown", None),
            ("POST", "/api/backup", {"format": "wrong"}),
        ):
            code, payload = self.req(method, path, body)
            self.assertIn(code, (400, 404), (method, path))
            self.assertFalse(payload["ok"])

    def test_invalid_json_and_path_traversal(self):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        conn.request("POST", "/api/items", body=b"not json")
        resp = conn.getresponse()
        self.assertEqual(resp.status, 400)
        resp.read(); conn.close()
        code, _ = self.req("GET", "/assets/../web.py")
        self.assertIn(code, (403, 404))


class PairingTest(unittest.TestCase):
    """局域网配对与 CSRF 防护测试。"""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = str(Path(self.tmp.name) / "pair.db")
        self.server, self.service = create_server(
            self.db, host="127.0.0.1", port=0, pair_pin="654321"
        )
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.service.close()
        self.tmp.cleanup()

    def req(self, method, path, body=None, headers=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        hdrs = dict(headers or {})
        raw = None
        if body is not None:
            raw = json.dumps(body).encode("utf-8")
            hdrs["Content-Type"] = "application/json"
        conn.request(method, path, body=raw, headers=hdrs)
        resp = conn.getresponse()
        ctype = resp.getheader("Content-Type", "")
        content = resp.read()
        cookies = resp.getheader("Set-Cookie") or ""
        status = resp.status
        conn.close()
        return status, (json.loads(content.decode("utf-8")) if "application/json" in ctype else content), cookies

    def test_pair_flow_and_csrf(self):
        code, data, _ = self.req("GET", "/api/state")
        self.assertEqual(code, 401)
        self.assertTrue(data["pair_required"])
        code, _, _ = self.req("POST", "/api/pair", {"pin": "000000"})
        self.assertEqual(code, 401)
        code, data, cookie = self.req("POST", "/api/pair", {"pin": "654321"})
        self.assertEqual(code, 200)
        self.assertTrue(data["ok"])
        self.assertIn("fk_pair=", cookie)
        self.assertIn("SameSite=Strict", cookie)
        token = cookie.split("fk_pair=", 1)[1].split(";", 1)[0]
        hdrs = {"Cookie": "fk_pair=" + token}
        code, data, _ = self.req("GET", "/api/state", headers=hdrs)
        self.assertEqual(code, 200)
        self.assertTrue(data["ok"])
        # 跨站 Origin 的写请求被拒绝
        code, data, _ = self.req(
            "POST", "/api/items", {"name": "牛奶"},
            headers={**hdrs, "Origin": "http://evil.example"},
        )
        self.assertEqual(code, 403)
        code, data, _ = self.req("POST", "/api/items", {"name": "牛奶"}, headers=hdrs)
        self.assertEqual(code, 201)
        self.assertEqual(data["data"]["name"], "牛奶")


if __name__ == "__main__":
    unittest.main()
