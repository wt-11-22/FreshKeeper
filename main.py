#!/usr/bin/env python3
"""鲜存管家 FreshKeeper 主入口。

用法：
    python main.py               启动桌面界面
    python main.py --db x.db     使用指定数据库启动桌面界面
    python main.py --cli today   命令行查看临期提醒
    python main.py --cli --help  查看全部命令
"""

from __future__ import annotations

import sys

from freshkeeper import __version__, configure_stdio


def main(argv=None) -> int:
    configure_stdio()
    args = list(sys.argv[1:] if argv is None else argv)
    if args and args[0] == "--cli":
        from freshkeeper.cli import main as cli_main
        return cli_main(args[1:])
    if args and args[0] in ("-h", "--help"):
        print(__doc__.strip())
        return 0
    if args and args[0] in ("-V", "--version"):
        print(f"FreshKeeper {__version__}")
        return 0
    db_path = None
    if "--db" in args:
        idx = args.index("--db")
        if idx + 1 >= len(args):
            print("--db 需要指定数据库路径", file=sys.stderr)
            return 1
        db_path = args[idx + 1]
    from freshkeeper.gui import run_gui
    return run_gui(db_path)


if __name__ == "__main__":
    raise SystemExit(main())
