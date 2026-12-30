#!/usr/bin/env python3
"""鲜存管家 FreshKeeper 主入口。

用法：
    python main.py                      启动本地 Web 应用并自动打开浏览器（推荐）
    python main.py --port 9000          指定端口
    python main.py --no-browser         只启动服务，不自动打开浏览器
    python main.py --host 0.0.0.0       允许同一局域网的手机访问（自动生成配对码）
    python main.py --pin 123456         手动指定局域网配对码
    python main.py --db x.db            使用指定数据库
    python main.py --gui                启动 Tkinter 桌面窗口（需 Python 带 Tkinter）
    python main.py --cli today          命令行查看临期提醒
    python main.py --cli --help         查看全部命令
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
    if "-h" in args or "--help" in args:
        print(__doc__.strip())
        return 0
    if "-V" in args or "--version" in args:
        print(f"FreshKeeper {__version__}")
        return 0

    db_path = None
    host = "127.0.0.1"
    port = 8765
    no_browser = False
    gui_mode = False
    pair_pin = None
    i = 0
    while i < len(args):
        arg = args[i]
        if arg == "--db" and i + 1 < len(args):
            db_path = args[i + 1]; i += 2
        elif arg == "--host" and i + 1 < len(args):
            host = args[i + 1]; i += 2
        elif arg == "--port" and i + 1 < len(args):
            try:
                port = int(args[i + 1])
            except ValueError:
                print("--port 需要整数端口", file=sys.stderr)
                return 1
            i += 2
        elif arg in ("--no-browser", "--web"):
            no_browser = no_browser or arg == "--no-browser"; i += 1
        elif arg == "--pin" and i + 1 < len(args):
            pair_pin = args[i + 1]; i += 2
        elif arg == "--gui":
            gui_mode = True; i += 1
        else:
            print(f"未知参数：{arg}，用 --help 查看用法", file=sys.stderr)
            return 1

    if gui_mode:
        from freshkeeper.gui import run_gui
        return run_gui(db_path)
    from freshkeeper.web import run_web
    return run_web(db_path, host=host, port=port, open_browser=not no_browser, pair_pin=pair_pin)


if __name__ == "__main__":
    raise SystemExit(main())
