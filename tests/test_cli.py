"""命令行端到端测试（使用内存数据库，不污染用户数据）。"""

import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import date
from pathlib import Path

import main as app_main
from freshkeeper import cli
from freshkeeper.storage import Storage


class CliTests(unittest.TestCase):
    def setUp(self):
        self.store = Storage(":memory:")
        self.addCleanup(self.store.close)

    def run_cli(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = cli.main(argv, storage=self.store)
        return code, out.getvalue(), err.getvalue()

    def test_add_list_and_use(self):
        code, out, _ = self.run_cli([
            "add", "--name", "西红柿", "--category", "蔬菜",
            "--qty", "4", "--unit", "个", "--days", "3", "--price", "10",
        ])
        self.assertEqual(code, 0)
        self.assertIn("已添加", out)

        code, out, _ = self.run_cli(["list"])
        self.assertEqual(code, 0)
        self.assertIn("西红柿", out)

        code, out, _ = self.run_cli(["use", "1", "--qty", "2"])
        self.assertEqual(code, 0)
        self.assertIn("剩余 2个", out)

        code, out, _ = self.run_cli(["use", "1", "--wasted", "--reason", "发霉"])
        self.assertEqual(code, 0)
        self.assertIn("已吃完（浪费）", out)

        code, _, err = self.run_cli(["use", "999"])
        self.assertEqual(code, 1)
        self.assertIn("找不到", err)

    def test_add_auto_applies_preset_and_explicit_override(self):
        code, out, _ = self.run_cli(["add", "--name", "有机牛奶", "--qty", "2", "--unit", "盒"])
        self.assertEqual(code, 0)
        self.assertIn("按「牛奶」建议", out)
        item = self.store.list_items()[0]
        self.assertEqual(item.category, "乳品")
        self.assertEqual(item.location, "冷藏")
        self.assertEqual(item.days_left(date.today()), 7)

        code, out, _ = self.run_cli([
            "add", "--name", "牛奶", "--days", "3", "--location", "常温", "--category", "其他",
        ])
        self.assertEqual(code, 0)
        self.assertNotIn("建议", out)
        second = [i for i in self.store.list_items() if i.name == "牛奶"][-1]
        self.assertEqual(second.days_left(date.today()), 3)
        self.assertEqual(second.location, "常温")
        self.assertEqual(second.category, "其他")

    def test_today_suggest_shopping_stats(self):
        self.run_cli(["demo"])
        for cmd, keyword in (
            (["today"], "今日提醒"),
            (["suggest"], "今天吃什么"),
            (["shopping"], "采购清单"),
            (["stats"], "浪费占比"),
            (["staples", "list"], "常备清单"),
        ):
            code, out, _ = self.run_cli(cmd)
            self.assertEqual(code, 0, cmd)
            self.assertIn(keyword, out, cmd)

    def test_staples_add_remove(self):
        code, out, _ = self.run_cli([
            "staples", "add", "--name", "牛奶", "--min-qty", "4", "--unit", "盒",
        ])
        self.assertEqual(code, 0)
        self.assertIn("已设置常备", out)
        code, out, _ = self.run_cli(["staples", "remove", "牛奶"])
        self.assertEqual(code, 0)
        self.assertIn("已移除", out)

    def test_export_and_import(self):
        self.run_cli(["demo"])
        with tempfile.TemporaryDirectory() as tmp:
            backup = str(Path(tmp) / "fk.json")
            code, out, _ = self.run_cli(["export", "--format", "json", "--output", backup])
            self.assertEqual(code, 0)
            self.assertTrue(Path(backup).exists())
            data = json.loads(Path(backup).read_text(encoding="utf-8"))
            self.assertEqual(len(data["items"]), 10)

            csv_path = str(Path(tmp) / "fk.csv")
            code, _, _ = self.run_cli(["export", "--format", "csv", "--output", csv_path])
            self.assertEqual(code, 0)
            self.assertTrue(Path(csv_path).exists())

            fresh = Storage(":memory:")
            self.addCleanup(fresh.close)
            out_buf = io.StringIO()
            with redirect_stdout(out_buf):
                code = cli.main(["import", "--file", backup], storage=fresh)
            self.assertEqual(code, 0)
            self.assertEqual(len(fresh.list_items()), 10)
            self.assertIn("导入完成", out_buf.getvalue())

    def test_invalid_arguments_return_error(self):
        err = io.StringIO()
        with redirect_stderr(err):
            with self.assertRaises(SystemExit) as ctx:
                cli.main(["add", "--name", "牛奶", "--days", "not-a-number"], storage=self.store)
        self.assertEqual(ctx.exception.code, 2)
        self.assertIn("invalid int", err.getvalue().lower())

    def test_no_command_prints_help(self):
        code, out, _ = self.run_cli([])
        self.assertEqual(code, 0)
        self.assertIn("usage", out.lower())

    def test_main_entry_version_and_help(self):
        out = io.StringIO()
        with redirect_stdout(out):
            code = app_main.main(["--version"])
        self.assertEqual(code, 0)
        self.assertIn("FreshKeeper", out.getvalue())

        out2 = io.StringIO()
        with redirect_stdout(out2):
            with self.assertRaises(SystemExit) as ctx:
                app_main.main(["--cli", "--help"])
        self.assertEqual(ctx.exception.code, 0)
        self.assertIn("freshkeeper", out2.getvalue().lower())


if __name__ == "__main__":
    unittest.main()
