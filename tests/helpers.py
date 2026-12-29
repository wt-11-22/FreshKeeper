"""构造测试数据的辅助函数。"""

from datetime import date, timedelta

from freshkeeper.models import Item, Staple


def make_item(
    name="牛奶",
    quantity=2,
    unit="盒",
    days_left=5,
    price=10.0,
    category="乳品",
    location="冷藏",
    purchased_at=None,
    today=None,
    consumed_at=None,
    waste_reason="",
    note="",
) -> Item:
    today = today or date(2026, 12, 29)
    purchased = purchased_at or today - timedelta(days=3)
    return Item(
        name=name,
        category=category,
        quantity=quantity,
        unit=unit,
        purchased_at=purchased,
        expires_at=today + timedelta(days=days_left),
        location=location,
        price=price,
        note=note,
        consumed_at=consumed_at,
        waste_reason=waste_reason,
    ).normalize()


def make_staple(name="牛奶", min_quantity=2, unit="盒", category="乳品") -> Staple:
    return Staple(name=name, category=category, min_quantity=min_quantity, unit=unit).normalize()
