"""PWA 资源与前后端数据同步测试。"""

from __future__ import annotations

import http.client
import json
import subprocess
import sys
import threading
import unittest
from pathlib import Path

from freshkeeper.categories import CATEGORY_IMAGES
from freshkeeper.web import WEBUI_DIR, create_server

ROOT = Path(__file__).resolve().parent.parent


class PwaAssetsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server, cls.service = create_server(":memory:", port=0)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.port = cls.server.server_address[1]

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.service.close()

    def get(self, path: str):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        try:
            conn.request("GET", path)
            resp = conn.getresponse()
            return resp.status, resp.getheader("Content-Type") or "", resp.read()
        finally:
            conn.close()

    def test_html_declares_pwa_install(self):
        code, _, body = self.get("/")
        self.assertEqual(code, 200)
        html = body.decode("utf-8")
        for token in (
            "manifest.webmanifest", "apple-touch-icon", "apple-mobile-web-app-capable",
            "/local-engine.js", "/data.js", "bottom-nav", "mode-switch",
        ):
            self.assertIn(token, html)
        self.assertNotIn("/assets/", html, "静态资源路径应同时兼容本地服务与静态托管")

    def test_root_and_legacy_asset_paths_both_work(self):
        sample = next(iter(CATEGORY_IMAGES.values()))
        for path in ("/style.css", "/assets/style.css", "/categories/" + sample):
            code, _, _ = self.get(path)
            self.assertEqual(code, 200, path)

    def test_manifest_is_valid(self):
        code, ctype, body = self.get("/manifest.webmanifest")
        self.assertEqual(code, 200)
        self.assertIn("application/manifest+json", ctype)
        manifest = json.loads(body.decode("utf-8"))
        self.assertEqual(manifest["display"], "standalone")
        self.assertEqual(manifest["short_name"], "鲜存管家")
        self.assertEqual(len(manifest["icons"]), 2)
        self.assertTrue(manifest["shortcuts"])

    def test_service_worker_served_with_scope_header(self):
        code, ctype, body = self.get("/sw.js")
        self.assertEqual(code, 200)
        self.assertIn("javascript", ctype)
        text = body.decode("utf-8")
        self.assertIn("freshkeeper-shell", text)
        self.assertIn("/api/", text)

    def test_icons_are_png(self):
        for name in ("icon-180.png", "icon-192.png", "icon-512.png"):
            code, _, body = self.get("/assets/" + name)
            self.assertEqual(code, 200)
            self.assertTrue(body.startswith(b"\x89PNG\r\n\x1a\n"))

    def test_python_data_in_sync_with_webui(self):
        result = subprocess.run(
            [sys.executable, str(ROOT / "tools" / "export_web_data.py"), "--check"],
            capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_webui_files_exist(self):
        for rel in (
            "index.html", "style.css", "app.js", "data.js", "local-engine.js",
            "manifest.webmanifest", "sw.js", "icon-180.png", "icon-192.png", "icon-512.png",
        ):
            self.assertTrue((WEBUI_DIR / rel).is_file(), rel)


if __name__ == "__main__":
    unittest.main()
