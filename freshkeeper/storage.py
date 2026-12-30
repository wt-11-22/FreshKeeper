"""SQLite 本地存储：食材库存、常备清单与操作流水。"""

from __future__ import annotations

import csv
import json
import os
import sqlite3
from datetime import date, datetime
from pathlib import Path
from typing import Dict, List, Optional

from .models import Item, Staple

DEFAULT_DB = Path.home() / ".freshkeeper" / "freshkeeper.db"
CSV_FIELDS = (
    "name", "category", "quantity", "unit", "purchased_at",
    "expires_at", "shelf_life_days", "opened_at", "opened_shelf_life_days",
    "opened_expires_at", "location", "price", "note",
)

SCHEMA = """
CREATE TABLE IF NOT EXISTS items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    category TEXT NOT NULL,
    quantity REAL NOT NULL,
    unit TEXT NOT NULL,
    purchased_at TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    shelf_life_days INTEGER,
    opened_at TEXT,
    opened_shelf_life_days INTEGER,
    opened_expires_at TEXT,
    location TEXT NOT NULL,
    price REAL NOT NULL,
    note TEXT NOT NULL DEFAULT '',
    consumed_at TEXT,
    waste_reason TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS staples (
    name TEXT PRIMARY KEY,
    category TEXT NOT NULL,
    min_quantity REAL NOT NULL,
    unit TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    item_name TEXT NOT NULL,
    category TEXT NOT NULL,
    action TEXT NOT NULL,
    quantity REAL NOT NULL,
    unit TEXT NOT NULL,
    amount REAL NOT NULL,
    happened_at TEXT NOT NULL,
    reason TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_items_expires ON items(expires_at);
CREATE INDEX IF NOT EXISTS idx_events_happened ON events(happened_at);
"""


def resolve_db_path(path: Optional[str | Path] = None) -> str:
    """决定数据库路径：显式参数 > 环境变量 > 用户主目录。"""
    if path is not None:
        return str(path)
    env = os.environ.get("FRESHKEEPER_DB")
    if env:
        return env
    return str(DEFAULT_DB)


def _row_to_item(row: sqlite3.Row) -> Item:
    return Item(
        id=row["id"],
        name=row["name"],
        category=row["category"],
        quantity=row["quantity"],
        unit=row["unit"],
        purchased_at=date.fromisoformat(row["purchased_at"]),
        expires_at=date.fromisoformat(row["expires_at"]) if row["expires_at"] else None,
        shelf_life_days=row["shelf_life_days"] if "shelf_life_days" in row.keys() else None,
        opened_at=date.fromisoformat(row["opened_at"]) if row["opened_at"] else None,
        opened_shelf_life_days=row["opened_shelf_life_days"] if "opened_shelf_life_days" in row.keys() else None,
        opened_expires_at=date.fromisoformat(row["opened_expires_at"]) if row["opened_expires_at"] else None,
        location=row["location"],
        price=row["price"],
        note=row["note"],
        consumed_at=date.fromisoformat(row["consumed_at"]) if row["consumed_at"] else None,
        waste_reason=row["waste_reason"] or "",
    )


class Storage:
    """管理一个 SQLite 数据库文件（也支持 ':memory:'）。"""

    def __init__(
        self,
        db_path: Optional[str | Path] = None,
        check_same_thread: bool = True,
    ):
        self.db_path = resolve_db_path(db_path)
        if self.db_path != ":memory:":
            parent = Path(self.db_path).parent
            parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(self.db_path, check_same_thread=check_same_thread)
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SCHEMA)
        self._migrate()
        self.conn.commit()

    def _migrate(self):
        """为旧版数据库补齐开封后保质期相关列（幂等，不破坏已有数据）。"""
        cols = {row["name"] for row in self.conn.execute("PRAGMA table_info(items)")}
        for col, ddl in (
            ("shelf_life_days", "INTEGER"),
            ("opened_at", "TEXT"),
            ("opened_shelf_life_days", "INTEGER"),
            ("opened_expires_at", "TEXT"),
        ):
            if col not in cols:
                self.conn.execute(f"ALTER TABLE items ADD COLUMN {col} {ddl}")

    def close(self):
        self.conn.close()

    def __enter__(self) -> "Storage":
        return self

    def __exit__(self, exc_type, exc, tb):
        self.close()

    # ---------- 食材 ----------

    def add(self, item: Item) -> Item:
        item.normalize()
        with self.conn:
            cur = self.conn.execute(
                """INSERT INTO items
                   (name, category, quantity, unit, purchased_at, expires_at,
                    shelf_life_days, opened_at, opened_shelf_life_days, opened_expires_at,
                    location, price, note, consumed_at, waste_reason)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    item.name, item.category, item.quantity, item.unit,
                    item.purchased_at.isoformat(),
                    item.expires_at.isoformat() if item.expires_at else "",
                    item.shelf_life_days,
                    item.opened_at.isoformat() if item.opened_at else None,
                    item.opened_shelf_life_days,
                    item.opened_expires_at.isoformat() if item.opened_expires_at else None,
                    item.location, item.price, item.note,
                    item.consumed_at.isoformat() if item.consumed_at else None,
                    item.waste_reason,
                ),
            )
            item.id = cur.lastrowid
        return item

    def get(self, item_id: int) -> Optional[Item]:
        row = self.conn.execute("SELECT * FROM items WHERE id = ?", (item_id,)).fetchone()
        return _row_to_item(row) if row else None

    def list_items(
        self,
        include_consumed: bool = False,
        category: Optional[str] = None,
        location: Optional[str] = None,
        status: Optional[str] = None,
        today: Optional[date] = None,
    ) -> List[Item]:
        sql = "SELECT * FROM items WHERE 1=1"
        params: list = []
        if not include_consumed:
            sql += " AND consumed_at IS NULL"
        if category:
            sql += " AND category = ?"
            params.append(category)
        if location:
            sql += " AND location = ?"
            params.append(location)
        sql += " ORDER BY expires_at ASC, id ASC"
        rows = self.conn.execute(sql, params).fetchall()
        items = [_row_to_item(row) for row in rows]
        if status:
            from .expiry import status_of
            items = [item for item in items if status_of(item, today) == status]
        return items

    def update(self, item_id: int, **fields) -> Optional[Item]:
        existing = self.get(item_id)
        if existing is None:
            return None
        data = existing.to_dict()
        unknown = set(fields) - set(data)
        if unknown:
            raise ValueError("未知字段: " + ", ".join(sorted(unknown)))
        data.update(fields)
        updated = Item.from_dict(data)
        updated.id = item_id
        with self.conn:
            self.conn.execute(
                """UPDATE items SET name=?, category=?, quantity=?, unit=?,
                   purchased_at=?, expires_at=?, shelf_life_days=?, opened_at=?,
                   opened_shelf_life_days=?, opened_expires_at=?,
                   location=?, price=?, note=?, consumed_at=?, waste_reason=? WHERE id=?""",
                (
                    updated.name, updated.category, updated.quantity, updated.unit,
                    updated.purchased_at.isoformat(),
                    updated.expires_at.isoformat() if updated.expires_at else "",
                    updated.shelf_life_days,
                    updated.opened_at.isoformat() if updated.opened_at else None,
                    updated.opened_shelf_life_days,
                    updated.opened_expires_at.isoformat() if updated.opened_expires_at else None,
                    updated.location, updated.price, updated.note,
                    updated.consumed_at.isoformat() if updated.consumed_at else None,
                    updated.waste_reason, item_id,
                ),
            )
        return updated

    def consume(
        self,
        item_id: int,
        quantity: Optional[float] = None,
        today: Optional[date] = None,
        wasted: bool = False,
        reason: str = "",
    ) -> Optional[Item]:
        """标记消耗或浪费；支持部分消耗，金额按数量比例折算。"""
        item = self.get(item_id)
        if item is None or item.consumed_at is not None:
            return None
        today = today or date.today()
        used = item.quantity if quantity is None else float(quantity)
        if used <= 0:
            raise ValueError("消耗数量必须大于 0")
        if used > item.quantity + 1e-9:
            raise ValueError(f"消耗数量超过库存（当前 {item.quantity:g}{item.unit}）")

        amount = round(item.unit_price() * used, 4)
        finished = used >= item.quantity - 1e-9
        remaining_qty = 0.0 if finished else round(item.quantity - used, 6)
        remaining_price = 0.0 if finished else round(item.price - amount, 4)
        waste_reason = reason.strip() if wasted else ""

        with self.conn:
            self.conn.execute(
                """UPDATE items SET quantity=?, price=?, consumed_at=?, waste_reason=?
                   WHERE id=?""",
                (
                    remaining_qty,
                    remaining_price,
                    today.isoformat() if finished else None,
                    waste_reason,
                    item_id,
                ),
            )
            self.conn.execute(
                """INSERT INTO events
                   (item_name, category, action, quantity, unit, amount, happened_at, reason)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    item.name, item.category, "waste" if wasted else "consume",
                    used, item.unit, amount, today.isoformat(), waste_reason,
                ),
            )
        return self.get(item_id)

    def delete(self, item_id: int) -> bool:
        with self.conn:
            cur = self.conn.execute("DELETE FROM items WHERE id = ?", (item_id,))
        return cur.rowcount > 0

    def events(
        self,
        since: Optional[date] = None,
        until: Optional[date] = None,
        action: Optional[str] = None,
    ) -> List[Dict]:
        sql = "SELECT * FROM events WHERE 1=1"
        params: list = []
        if since:
            sql += " AND happened_at >= ?"
            params.append(since.isoformat())
        if until:
            sql += " AND happened_at <= ?"
            params.append(until.isoformat())
        if action:
            sql += " AND action = ?"
            params.append(action)
        sql += " ORDER BY happened_at DESC, id DESC"
        return [dict(row) for row in self.conn.execute(sql, params).fetchall()]

    def log_add_event(self, item: Item, today: Optional[date] = None):
        """记录入库事件，供统计使用。"""
        today = today or date.today()
        with self.conn:
            self.conn.execute(
                """INSERT INTO events
                   (item_name, category, action, quantity, unit, amount, happened_at, reason)
                   VALUES (?, ?, 'add', ?, ?, ?, ?, '')""",
                (
                    item.name, item.category, item.quantity, item.unit,
                    item.price, today.isoformat(),
                ),
            )

    # ---------- 常备清单 ----------

    def add_staple(self, staple: Staple) -> Staple:
        staple = staple.normalize()
        with self.conn:
            self.conn.execute(
                """INSERT INTO staples (name, category, min_quantity, unit)
                   VALUES (?, ?, ?, ?)
                   ON CONFLICT(name) DO UPDATE SET
                     category=excluded.category,
                     min_quantity=excluded.min_quantity,
                     unit=excluded.unit""",
                (staple.name, staple.category, staple.min_quantity, staple.unit),
            )
        return staple

    def remove_staple(self, name: str) -> bool:
        with self.conn:
            cur = self.conn.execute("DELETE FROM staples WHERE name = ?", (name.strip(),))
        return cur.rowcount > 0

    def list_staples(self) -> List[Staple]:
        rows = self.conn.execute(
            "SELECT * FROM staples ORDER BY category, name"
        ).fetchall()
        return [
            Staple(
                name=row["name"], category=row["category"],
                min_quantity=row["min_quantity"], unit=row["unit"],
            )
            for row in rows
        ]

    # ---------- 备份与恢复 ----------

    def export_json(self, path: str | Path) -> Path:
        payload = {
            "format": "freshkeeper-backup",
            "version": 1,
            "exported_at": datetime.now().isoformat(timespec="seconds"),
            "items": [item.to_dict() for item in self.list_items(include_consumed=True)],
            "staples": [s.__dict__ for s in self.list_staples()],
            "events": self.events(),
        }
        out = Path(path)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        return out

    def import_json(self, path: str | Path, merge: bool = True) -> Dict[str, int]:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        if not isinstance(data, dict) or data.get("format") != "freshkeeper-backup":
            raise ValueError("不是有效的 FreshKeeper 备份文件")
        if not merge:
            with self.conn:
                self.conn.execute("DELETE FROM items")
                self.conn.execute("DELETE FROM staples")
                self.conn.execute("DELETE FROM events")

        counts = {"items": 0, "staples": 0, "events": 0}
        for raw in data.get("items", []):
            item = Item.from_dict(raw)
            item.id = None
            self.add(item)
            counts["items"] += 1
        for raw in data.get("staples", []):
            self.add_staple(Staple(
                name=raw.get("name", ""),
                category=raw.get("category", "其他"),
                min_quantity=raw.get("min_quantity", 1),
                unit=raw.get("unit", "份"),
            ))
            counts["staples"] += 1
        with self.conn:
            for raw in data.get("events", []):
                self.conn.execute(
                    """INSERT INTO events
                       (item_name, category, action, quantity, unit, amount, happened_at, reason)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        raw.get("item_name", ""), raw.get("category", "其他"),
                        raw.get("action", "consume"), float(raw.get("quantity", 0)),
                        raw.get("unit", "份"), float(raw.get("amount", 0)),
                        raw.get("happened_at", date.today().isoformat()),
                        raw.get("reason", ""),
                    ),
                )
                counts["events"] += 1
        return counts

    def export_csv(self, path: str | Path) -> Path:
        out = Path(path)
        out.parent.mkdir(parents=True, exist_ok=True)
        with out.open("w", encoding="utf-8-sig", newline="") as fh:
            writer = csv.DictWriter(fh, fieldnames=CSV_FIELDS)
            writer.writeheader()
            for item in self.list_items(include_consumed=True):
                row = item.to_dict()
                writer.writerow({key: row.get(key, "") for key in CSV_FIELDS})
        return out

    def import_csv(self, path: str | Path) -> int:
        """从 CSV 导入库存条目，返回成功导入的条数。"""
        count = 0
        with Path(path).open("r", encoding="utf-8-sig", newline="") as fh:
            for row in csv.DictReader(fh):
                if not row or not (row.get("name") or "").strip():
                    continue
                self.add(Item.from_dict(row))
                count += 1
        return count
