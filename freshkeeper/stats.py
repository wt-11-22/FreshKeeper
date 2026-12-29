"""库存价值与浪费情况统计。"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Dict, List, Sequence

from .expiry import EXPIRED, SOON, TODAY, URGENT, active_items, status_of
from .models import Item


@dataclass
class Stats:
    today: date
    days: int
    item_count: int
    total_value: float
    expiring_count: int
    expired_count: int
    add_count: int
    consume_count: int
    waste_count: int
    consumed_amount: float
    waste_amount: float
    waste_rate: float
    top_waste_categories: Dict[str, float] = field(default_factory=dict)


def compute_stats(
    items: Sequence[Item],
    events: Sequence[dict],
    today: Optional[date] = None,
    days: int = 30,
) -> Stats:
    """统计当前库存与最近 N 天内的入库/消耗/浪费情况。"""
    today = today or date.today()
    since = today - timedelta(days=max(1, days) - 1)
    since_str = since.isoformat()

    usable = active_items(items)
    expiring_count = sum(
        1 for item in usable
        if status_of(item, today) in (TODAY, URGENT, SOON)
    )
    expired_count = sum(1 for item in usable if status_of(item, today) == EXPIRED)

    period = [e for e in events if str(e.get("happened_at", "")) >= since_str]
    consumed_amount = sum(float(e.get("amount", 0)) for e in period if e.get("action") == "consume")
    waste_amount = sum(float(e.get("amount", 0)) for e in period if e.get("action") == "waste")
    denominator = consumed_amount + waste_amount
    waste_rate = (waste_amount / denominator) if denominator > 0 else 0.0

    by_category: Dict[str, float] = {}
    for event in period:
        if event.get("action") == "waste":
            cat = str(event.get("category") or "其他")
            by_category[cat] = by_category.get(cat, 0.0) + float(event.get("amount", 0))
    top = dict(sorted(by_category.items(), key=lambda kv: (-kv[1], kv[0]))[:3])

    return Stats(
        today=today,
        days=max(1, days),
        item_count=len(usable),
        total_value=round(sum(item.price for item in usable), 2),
        expiring_count=expiring_count,
        expired_count=expired_count,
        add_count=sum(1 for e in period if e.get("action") == "add"),
        consume_count=sum(1 for e in period if e.get("action") == "consume"),
        waste_count=sum(1 for e in period if e.get("action") == "waste"),
        consumed_amount=round(consumed_amount, 2),
        waste_amount=round(waste_amount, 2),
        waste_rate=round(waste_rate, 4),
        top_waste_categories={k: round(v, 2) for k, v in top.items()},
    )


def format_stats(stats: Stats) -> str:
    rate = stats.waste_rate * 100
    bars = "#" * min(20, int(round(rate / 5)))
    lines = [
        f"家庭食材统计（近 {stats.days} 天，截至 {stats.today.isoformat()}）",
        f"  当前库存：{stats.item_count} 项，估值约 {stats.total_value:.2f} 元",
        f"  临期提醒：{stats.expiring_count} 项；已过期：{stats.expired_count} 项",
        f"  入库 {stats.add_count} 次 / 正常消耗 {stats.consume_count} 次 / 浪费 {stats.waste_count} 次",
        f"  消耗金额 {stats.consumed_amount:.2f} 元，浪费金额 {stats.waste_amount:.2f} 元",
        f"  浪费占比 {rate:.1f}%  [{bars:<20}]",
    ]
    if stats.top_waste_categories:
        lines.append("  浪费最多的分类：")
        for cat, amount in stats.top_waste_categories.items():
            lines.append(f"    - {cat}：{amount:.2f} 元")
    else:
        lines.append("  近期间没有浪费记录，继续保持！")
    return "\n".join(lines)
