"""保质期状态分级与今日提醒。"""

from __future__ import annotations

from datetime import date
from typing import List, Optional, Tuple

from .models import Item

EXPIRED = "已过期"
TODAY = "今天到期"
URGENT = "紧急(1-2天)"
SOON = "临期(3-7天)"
FRESH = "新鲜"

STATUS_ORDER = {EXPIRED: 0, TODAY: 1, URGENT: 2, SOON: 3, FRESH: 4}

# 各状态用于"优先吃掉"打分的分值
STATUS_WEIGHT = {EXPIRED: 0, TODAY: 10, URGENT: 8, SOON: 5, FRESH: 1}


def status_of(item: Item, today: Optional[date] = None) -> str:
    """根据剩余天数给出状态标签。"""
    days = item.days_left(today)
    if days < 0:
        return EXPIRED
    if days == 0:
        return TODAY
    if days <= 2:
        return URGENT
    if days <= 7:
        return SOON
    return FRESH


def status_rank(status: str) -> int:
    return STATUS_ORDER.get(status, 99)


def active_items(items: List[Item]) -> List[Item]:
    """过滤掉已处理完的食材。"""
    return [item for item in items if item.consumed_at is None]


def alert_items(
    items: List[Item],
    today: Optional[date] = None,
    within_days: int = 7,
) -> List[Tuple[Item, str]]:
    """返回需要尽快处理的食材（含已过期），按紧急程度排序。"""
    result: List[Tuple[Item, str]] = []
    for item in active_items(items):
        status = status_of(item, today)
        if item.days_left(today) <= within_days:
            result.append((item, status))
    result.sort(key=lambda pair: (
        status_rank(pair[1]),
        pair[0].days_left(today),
        pair[0].name,
    ))
    return result


def format_alerts(
    items: List[Item],
    today: Optional[date] = None,
    within_days: int = 7,
) -> str:
    """生成适合终端显示的中文提醒文本。"""
    today = today or date.today()
    alerts = alert_items(items, today, within_days)
    lines = [f"今日提醒（{today.isoformat()}，未来 {within_days} 天内到期）"]
    if not alerts:
        lines.append("  太棒了，目前没有临期或过期的食材。")
        return "\n".join(lines)

    expired = [(i, s) for i, s in alerts if s == EXPIRED]
    upcoming = [(i, s) for i, s in alerts if s != EXPIRED]
    if expired:
        lines.append(f"  已过期 {len(expired)} 项，建议尽快清理：")
        for item, _ in expired:
            lines.append(
                f"    - {item.name} {_qty(item)}（过期 {-item.days_left(today)} 天，"
                f"{item.location}，约 {item.price:.2f} 元）"
            )
    if upcoming:
        lines.append(f"  即将到期 {len(upcoming)} 项，优先吃掉：")
        for item, status in upcoming:
            left = item.days_left(today)
            when = "就在今天" if left == 0 else f"还剩 {left} 天"
            lines.append(
                f"    - [{status}] {item.name} {_qty(item)}（{when}，"
                f"{item.location}，约 {item.price:.2f} 元）"
            )
    return "\n".join(lines)


def _qty(item: Item) -> str:
    qty = f"{item.quantity:g}"
    return f"{qty}{item.unit}"
