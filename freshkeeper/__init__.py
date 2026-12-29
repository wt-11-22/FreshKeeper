"""鲜存管家 FreshKeeper - 零依赖的本地食材与保质期管理工具。"""

import sys

__version__ = "0.4.0"


def configure_stdio():
    """在非 UTF-8 的 Windows 控制台上安全输出中文，避免 UnicodeEncodeError。"""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is None:
            continue
        try:
            encoding = (getattr(stream, "encoding", "") or "").lower().replace("-", "")
            if "utf8" not in encoding:
                reconfigure(encoding="utf-8", errors="replace")
        except (ValueError, OSError):
            pass
