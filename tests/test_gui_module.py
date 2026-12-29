"""GUI 模块可导入性与编码安全测试（不打开真实窗口）。"""

import io
import unittest
from contextlib import redirect_stderr, redirect_stdout

import main as app_main
from freshkeeper import __version__, configure_stdio
from freshkeeper.gui import COLUMNS, FreshKeeperApp, filter_items, run_gui
from tests.helpers import make_item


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

    def test_filter_items_by_keyword_and_category(self):
        items = [
            make_item(name="牛奶", category="乳品", note="低脂"),
            make_item(name="青菜", category="蔬菜"),
            make_item(name="酸奶", category="乳品"),
        ]
        self.assertEqual(len(filter_items(items)), 3)
        self.assertEqual([i.name for i in filter_items(items, query="低脂")], ["牛奶"])
        self.assertEqual([i.name for i in filter_items(items, query="奶")], ["牛奶", "酸奶"])
        self.assertEqual([i.name for i in filter_items(items, category="蔬菜")], ["青菜"])
        self.assertEqual([i.name for i in filter_items(items, "奶", "乳品")], ["牛奶", "酸奶"])
        self.assertEqual(len(filter_items(items, category="全部分类")), 3)

    def test_main_rejects_db_without_path(self):
        err = io.StringIO()
        with redirect_stderr(err):
            code = app_main.main(["--db"])
        self.assertEqual(code, 1)
        self.assertIn("--db", err.getvalue())

    def test_main_help_version_and_bad_args(self):
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(app_main.main(["--help"]), 0)
            self.assertEqual(app_main.main(["--version"]), 0)
        self.assertIn("python main.py", out.getvalue())
        self.assertIn(__version__, out.getvalue())
        err = io.StringIO()
        with redirect_stderr(err):
            self.assertEqual(app_main.main(["--unknown-flag"]), 1)
            self.assertEqual(app_main.main(["--port", "not-a-number"]), 1)

    def test_configure_stdio_is_safe_on_stringio(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            configure_stdio()
            print("中文输出正常")
        self.assertIn("中文输出正常", buf.getvalue())


if __name__ == "__main__":
    unittest.main()
