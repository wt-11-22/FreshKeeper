"""用 Python 标准库生成 PWA 图标（绿色圆角底 + 白色叶形），无外部依赖。

运行：python tools/make_icons.py
"""

from __future__ import annotations

import math
import struct
import zlib
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "freshkeeper" / "webui"


def chunk(tag: bytes, data: bytes) -> bytes:
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)


def inside_round_rect(px: float, py: float, s: int) -> bool:
    h = s * 0.48
    r = s * 0.22
    cx = min(max(px, s / 2 - h + r), s / 2 + h - r)
    cy = min(max(py, s / 2 - h + r), s / 2 + h - r)
    return (px - cx) ** 2 + (py - cy) ** 2 <= r * r + 1e-6


def inside_leaf(px: float, py: float, s: int) -> bool:
    """旋转后的对称叶形：两条圆弧围成的尖头叶。"""
    x = (px - s / 2) / s
    y = (py - s / 2) / s
    ang = math.radians(38)
    u = x * math.cos(ang) + y * math.sin(ang)
    v = -x * math.sin(ang) + y * math.cos(ang)
    # 叶长 0.30，最宽处约 0.12
    if abs(v) > 0.30:
        return False
    width = 0.135 * (1 - (v / 0.30) ** 2) ** 0.85
    return abs(u) <= width


def inside_vein(px: float, py: float, s: int) -> bool:
    x = (px - s / 2) / s
    y = (py - s / 2) / s
    ang = math.radians(38)
    u = x * math.cos(ang) + y * math.sin(ang)
    v = -x * math.sin(ang) + y * math.cos(ang)
    return abs(u) < 0.009 and -0.25 < v < 0.33


def render(size: int) -> bytes:
    rows = []
    for py in range(size):
        row = bytearray([0])  # PNG filter type 0
        for px in range(size):
            # 2x2 超采样抗锯齿
            hits = 0
            leaf_hits = 0
            vein_hits = 0
            for dy in (0.25, 0.75):
                for dx in (0.25, 0.75):
                    sx, sy = px + dx, py + dy
                    if inside_round_rect(sx, sy, size):
                        hits += 1
                        if inside_leaf(sx, sy, size):
                            leaf_hits += 1
                            if inside_vein(sx, sy, size):
                                vein_hits += 1
            if not hits:
                row.extend((0, 0, 0, 0))
                continue
            t = (px + py) / (2 * size)
            bg = (int(47 + (31 - 47) * t), int(156 + (122 - 156) * t), int(116 + (90 - 116) * t))
            a = round(255 * hits / 4)
            if leaf_hits:
                f = leaf_hits / 4
                leaf = (255, 255, 255) if not vein_hits else bg
                color = tuple(round(bg[i] * (1 - f) + leaf[i] * f) for i in range(3))
            else:
                color = bg
            row.extend((*color, a))
        rows.append(bytes(row))
    raw = b"".join(rows)
    ihdr = struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b"")


def main() -> int:
    for size in (180, 192, 512):
        path = OUT / f"icon-{size}.png"
        path.write_bytes(render(size))
        print("wrote", path.name, path.stat().st_size, "bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
