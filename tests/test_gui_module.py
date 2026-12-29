"""GUI 模块可导入性与编码安全测试（不打开真实窗口）。"""

import io
import unittest
from contextlib import redirect_stdout

from freshkeeper import __version__, configure_stdio
from freshkeeper.gui import COLUMNS, FreshKeeperApp, run_gui


class GuiModuleTests(unittest.TestCase):
    def test_version_is_semver(self):
        self.assertEqual(len(__version__.split(".")), 3)

    def test_columns_defined(self):
        keys = [col[0] for col in COLUMNS]
        self.assertIn("name", keys)
        self.assertIn("status", keys)
        self.assertEqual(len(keys), len(set(keys)))

    def test_app_class_available(self):
        self.assertTrue(callable(FreshKeeperApp))
        self.assertTrue(callable(run_gui))

    def test_configure_stdio_is_safe_on_stringio(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            configure_stdio()
            print("中文输出正常")
        self.assertIn("中文输出正常", buf.getvalue())


if __name__ == "__main__":
    unittest.main()
