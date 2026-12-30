"""食材数据模型与校验。"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any, Optional

from .categories import all_categories

# 57 个食物分类（含原有 10 个大类，向后兼容旧数据），图鉴与图片一一对应
CATEGORIES = all_categories()
LOCATIONS = ("冷藏", "冷冻", "常温", "保鲜抽屉", "干货柜")


def parse_date(value: Any) -> date:
    """将 date 或 YYYY-MM-DD 字符串转换为 date。"""
    if isinstance(value, date):
        return value
    if value is None or value == "":
        raise ValueError("日期不能为空")
    return date.fromisoformat(str(value).strip()[:10])


def normalize_text(value: Any, default: str = "") -> str:
    return str(value if value is not None else default).strip()


@dataclass
class Item:
    """一条食材库存记录。

    price 表示该次购买的总价（元），部分消耗时按数量比例折算。
    consumed_at 不为空代表已处理完；waste_reason 不为空代表被浪费。
    """

    name: str
    category: str = "其他"
    quantity: float = 1.0
    unit: str = "份"
    purchased_at: date = field(default_factory=date.today)
    expires_at: Optional[date] = None
    shelf_life_days: Optional[int] = None
    opened_at: Optional[date] = None
    opened_shelf_life_days: Optional[int] = None
    opened_expires_at: Optional[date] = None
    location: str = "冷藏"
    price: float = 0.0
    note: str = ""
    id: Optional[int] = None
    consumed_at: Optional[date] = None
    waste_reason: str = ""

    def normalize(self) -> "Item":
        """清洗字段并推导 expires_at，返回自身以便链式调用。"""
        self.name = normalize_text(self.name)
        if not self.name:
            raise ValueError("食材名称不能为空")
        if len(self.name) > 60:
            raise ValueError("食材名称不能超过 60 个字符")

        self.category = normalize_text(self.category, "其他") or "其他"
        self.unit = normalize_text(self.unit, "份") or "份"
        self.location = normalize_text(self.location, "冷藏") or "冷藏"
        self.note = normalize_text(self.note)
        self.waste_reason = normalize_text(self.waste_reason)

        try:
            self.quantity = float(self.quantity)
            self.price = float(self.price)
        except (TypeError, ValueError) as exc:
            raise ValueError("数量与价格必须是数字") from exc
        if self.quantity < 0:
            raise ValueError("数量不能为负数")
        if self.price < 0:
            raise ValueError("价格不能为负数")

        self.purchased_at = parse_date(self.purchased_at)
        if self.expires_at is not None and self.expires_at != "":
            self.expires_at = parse_date(self.expires_at)
        elif self.shelf_life_days is not None and self.shelf_life_days != "":
            days = int(self.shelf_life_days)
            if days < 0:
                raise ValueError("保质期天数不能为负数")
            self.expires_at = self.purchased_at + timedelta(days=days)
        else:
            raise ValueError("请提供到期日或保质期天数")

        if self.consumed_at is not None and self.consumed_at != "":
            self.consumed_at = parse_date(self.consumed_at)

        if self.opened_at is not None and self.opened_at != "":
            self.opened_at = parse_date(self.opened_at)
            if self.opened_shelf_life_days not in (None, ""):
                opened_days = int(self.opened_shelf_life_days)
                if opened_days < 0:
                    raise ValueError("开封后保质期天数不能为负数")
                self.opened_shelf_life_days = opened_days
                self.opened_expires_at = self.opened_at + timedelta(days=opened_days)
            elif self.opened_expires_at not in (None, ""):
                self.opened_expires_at = parse_date(self.opened_expires_at)
            else:
                self.opened_expires_at = None
        else:
            self.opened_at = None
            self.opened_shelf_life_days = None
            self.opened_expires_at = None
        return self

    def effective_expires_at(self) -> date:
        """当前实际生效的到期日：已开封且有开封后期限时取开封后到期日。"""
        assert self.expires_at is not None
        return self.opened_expires_at or self.expires_at

    def days_left(self, today: Optional[date] = None) -> int:
        """距到期的天数：0 为今天到期，负数表示已过期。"""
        today = today or date.today()
        return (self.effective_expires_at() - today).days

    def unit_price(self) -> float:
        """单位价格（元）；数量为 0 时返回 0。"""
        if self.quantity <= 0 or self.price <= 0:
            return 0.0
        return self.price / self.quantity

    def to_dict(self) -> dict:
        data = {
            "name": self.name,
            "category": self.category,
            "quantity": self.quantity,
            "unit": self.unit,
            "purchased_at": self.purchased_at.isoformat(),
            "expires_at": self.expires_at.isoformat() if self.expires_at else "",
            "shelf_life_days": self.shelf_life_days,
            "opened_at": self.opened_at.isoformat() if self.opened_at else None,
            "opened_shelf_life_days": self.opened_shelf_life_days,
            "opened_expires_at": self.opened_expires_at.isoformat() if self.opened_expires_at else None,
            "location": self.location,
            "price": self.price,
            "note": self.note,
            "id": self.id,
            "consumed_at": self.consumed_at.isoformat() if self.consumed_at else None,
            "waste_reason": self.waste_reason,
        }
        return data

    @classmethod
    def from_dict(cls, data: dict) -> "Item":
        return cls(
            name=data.get("name", ""),
            category=data.get("category", "其他"),
            quantity=data.get("quantity", 1),
            unit=data.get("unit", "份"),
            purchased_at=parse_date(data.get("purchased_at") or date.today()),
            expires_at=data.get("expires_at") or None,
            shelf_life_days=data.get("shelf_life_days") or None,
            opened_at=data.get("opened_at") or None,
            opened_shelf_life_days=data.get("opened_shelf_life_days") or None,
            opened_expires_at=data.get("opened_expires_at") or None,
            location=data.get("location", "冷藏"),
            price=data.get("price", 0),
            note=data.get("note", ""),
            id=data.get("id") or None,
            consumed_at=data.get("consumed_at") or None,
            waste_reason=data.get("waste_reason", ""),
        ).normalize()


@dataclass(frozen=True)
class Staple:
    """常备清单中的一项，用于自动生成采购清单。"""

    name: str
    category: str = "其他"
    min_quantity: float = 1.0
    unit: str = "份"

    def normalize(self) -> "Staple":
        name = normalize_text(self.name)
        if not name:
            raise ValueError("常备食材名称不能为空")
        if self.min_quantity < 0:
            raise ValueError("最低库存不能为负数")
        return Staple(
            name=name,
            category=normalize_text(self.category, "其他") or "其他",
            min_quantity=float(self.min_quantity),
            unit=normalize_text(self.unit, "份") or "份",
        )
