"""依据常备清单与现有库存生成采购清单。"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Iterable, List, Optional, Sequence

from .expiry import active_items, alert_items
from .models import Item, Staple
from .recipes import _find_matching


@dataclass
class ShoppingEntry:
    name: str
    category: str
    needed: float
    unit: str
    reason: str = "低于常备量"


def build_shopping_list(
    items: Sequence[Item],
    staples: Iterable[Staple],
    today: Optional[date] = None,
    extra: Optional[Sequence[str]] = None,
) -> List[ShoppingEntry]:
    """计算每个常备食材的缺口，并合并手动添加的采购项。"""
    today = today or date.today()
    usable = [
        item for item in active_items(items)
        if item.days_left(today) >= 0
    ]
    entries: List[ShoppingEntry] = []

    for staple in staples:
        have = sum(
            item.quantity for item in usable
            if _find_matching(item, staple.name)
        )
        if have + 1e-9 < staple.min_quantity:
            needed = round(staple.min_quantity - have, 2)
            entries.append(ShoppingEntry(
                name=staple.name,
                category=staple.category,
                needed=needed,
                unit=staple.unit,
                reason=f"现有 {have:g}{staple.unit}，常备 {staple.min_quantity:g}{staple.unit}",
            ))

    for raw in extra or ():
        name = str(raw).strip()
        if name:
            entries.append(ShoppingEntry(
                name=name, category="其他", needed=1, unit="份", reason="手动添加",
            ))

    entries.sort(key=lambda e: (e.category, e.name))
    return entries


def format_shopping_list(
    entries: Sequence[ShoppingEntry],
    items: Optional[Sequence[Item]] = None,
    today: Optional[date] = None,
) -> str:
    lines = ["采购清单"]
    if not entries:
        lines.append("  常备食材库存充足，暂时不用采购。")
    else:
        groups: dict = {}
        for entry in entries:
            groups.setdefault(entry.category, []).append(entry)
        for category, group in groups.items():
            lines.append(f"  [{category}]")
            for entry in group:
                lines.append(
                    f"    - {entry.name} × {entry.needed:g}{entry.unit}"
                    f"（{entry.reason}）"
                )

    if items:
        expiring = alert_items(items, today, within_days=2)
        if expiring:
            lines.append("  提醒：先吃完这些临期食材，别急着囤同类：")
            lines.append("    " + "、".join(item.name for item, _ in expiring))
    return "\n".join(lines)
