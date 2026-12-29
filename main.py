#!/usr/bin/env python3
"""鲜存管家 FreshKeeper 主入口。

用法：
    python main.py               启动桌面界面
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
    from freshkeeper.gui import run_gui
    return run_gui()


if __name__ == "__main__":
    raise SystemExit(main())
