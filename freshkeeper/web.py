"""本地 Web 应用服务：零依赖、离线可用的家庭食材管家界面。

启动后仅在 127.0.0.1 监听（除非显式指定 --host），数据仍只存于本机 SQLite。
"""

from __future__ import annotations

import json
import mimetypes
import secrets
import threading
import webbrowser
from dataclasses import asdict
from datetime import date, datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, Optional, Tuple
from urllib.parse import parse_qs, urlparse

from . import __version__
from .aliases import canonical_name, matches as alias_matches
from .expiry import EXPIRED, active_items, alert_items, status_of
from .models import CATEGORIES, LOCATIONS, Item, Staple, parse_date
from .presets import DATA as PRESET_DATA, describe, opened_days_for, suggest as suggest_preset
from .recipes import RECIPES, _find_matching, suggest_recipes
from .shopping import build_shopping_list
from .stats import compute_stats
from .storage import Storage

WEBUI_DIR = Path(__file__).resolve().parent / "webui"

STATUS_KEYS = {
    EXPIRED: "expired",
    "今天到期": "today",
    "紧急(1-2天)": "urgent",
    "临期(3-7天)": "soon",
    "新鲜": "fresh",
}


class ApiError(Exception):
    """带 HTTP 状态码的业务异常。"""

    def __init__(self, code: int, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


def serialize_item(item: Item, today: Optional[date] = None) -> Dict[str, Any]:
    today = today or date.today()
    data = item.to_dict()
    data["status"] = status_of(item, today)
    data["status_key"] = STATUS_KEYS.get(data["status"], "fresh")
    data["days_left"] = item.days_left(today)
    data["effective_expires_at"] = item.effective_expires_at().isoformat()
    data["unit_price"] = round(item.unit_price(), 4)
    return data


class WebService:
    """封装 Web 端所有业务逻辑，便于单元测试与复用。"""

    def __init__(self, db_path: Optional[str] = None, pair_pin: Optional[str] = None):
        self.storage = Storage(db_path, check_same_thread=False)
        self.lock = threading.RLock()
        # 局域网模式：一次性配对 PIN + 会话令牌，防止同网段设备直接裸奔访问
        self.pair_pin = str(pair_pin).strip() if pair_pin else None
        self.pair_token = secrets.token_urlsafe(24) if self.pair_pin else None

    def close(self):
        self.storage.close()

    def __enter__(self) -> "WebService":
        return self

    def __exit__(self, exc_type, exc, tb):
        self.close()

    # ---------- 数据聚合 ----------

    def snapshot(self, days: int = 30) -> Dict[str, Any]:
        days = max(1, min(365, int(days)))
        today = date.today()
        with self.lock:
            items = self.storage.list_items(include_consumed=True)
            staples = self.storage.list_staples()
            events = self.storage.events()[:200]
            stats = compute_stats(items, events, today=today, days=days)
            stats_data = asdict(stats)
            stats_data["today"] = stats.today.isoformat()
            suggestions = suggest_recipes(items, today=today, limit=6)
            shopping = build_shopping_list(items, staples, today=today)
            alerts = alert_items(items, today=today, within_days=7)

        return {
            "version": __version__,
            "today": today.isoformat(),
            "days": days,
            "categories": list(CATEGORIES),
            "locations": list(LOCATIONS),
            "preset_count": len(PRESET_DATA),
            "items": [serialize_item(i, today) for i in items if i.consumed_at is None],
            "consumed_count": sum(1 for i in items if i.consumed_at is not None),
            "staples": [asdict(s) for s in staples],
            "stats": stats_data,
            "events": events,
            "alerts": [
                {"item": serialize_item(item, today), "status": status}
                for item, status in alerts[:12]
            ],
            "suggestions": [
                {
                    "name": s.recipe.name,
                    "ingredients": list(s.recipe.ingredients),
                    "steps": s.recipe.steps,
                    "minutes": s.recipe.minutes,
                    "tags": list(s.recipe.tags),
                    "matched": list(s.matched),
                    "missing": list(s.missing),
                    "urgent": [i.name for i in s.urgent_items],
                    "score": s.score,
                    "coverage": round(len(s.matched) / max(1, len(s.recipe.ingredients)), 2),
                }
                for s in suggestions
            ],
            "shopping": [asdict(e) for e in shopping],
            "shopping_alert_names": [i.name for i, _ in alert_items(items, today, within_days=2)],
        }

    # ---------- 库存操作 ----------

    @staticmethod
    def _item_from_payload(payload: Dict[str, Any]) -> Item:
        if not isinstance(payload, dict):
            raise ApiError(400, "请求体必须是 JSON 对象")
        name = str(payload.get("name") or "").strip()
        if not name:
            raise ApiError(400, "食材名称不能为空")
        preset = suggest_preset(name, payload.get("category") or None)
        days = payload.get("days")
        if days in (None, ""):
            days = None if payload.get("expires_at") else preset.shelf_life_days
        opened_at = payload.get("opened_at") or None
        opened_days = payload.get("opened_days")
        if opened_days in (None, ""):
            opened_days = payload.get("opened_shelf_life_days")
        if opened_at and opened_days in (None, ""):
            opened_days = preset.opened_shelf_life_days
        try:
            return Item(
                name=name,
                category=payload.get("category") or preset.category,
                quantity=float(payload.get("quantity") if payload.get("quantity") not in (None, "") else 1),
                unit=str(payload.get("unit") or "份"),
                purchased_at=parse_date(payload.get("purchased_at") or date.today()),
                expires_at=payload.get("expires_at") or None,
                shelf_life_days=days,
                opened_at=parse_date(opened_at) if opened_at else None,
                opened_shelf_life_days=opened_days,
                opened_expires_at=payload.get("opened_expires_at") or None,
                location=payload.get("location") or preset.location,
                price=float(payload.get("price") or 0),
                note=str(payload.get("note") or ""),
            ).normalize()
        except (ValueError, TypeError) as exc:
            raise ApiError(400, str(exc)) from exc

    def add_item(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        today = date.today()
        with self.lock:
            try:
                saved = self.storage.add(self._item_from_payload(payload))
                self.storage.log_add_event(saved, today)
            except ValueError as exc:
                raise ApiError(400, str(exc)) from exc
            return serialize_item(saved, today)

    def update_item(self, item_id: int, payload: Dict[str, Any]) -> Dict[str, Any]:
        today = date.today()
        with self.lock:
            existing = self.storage.get(item_id)
            if existing is None:
                raise ApiError(404, "食材不存在")
            merged = existing.to_dict()
            payload = dict(payload or {})
            if "days" in payload and payload["days"] not in (None, ""):
                purchased = parse_date(payload.get("purchased_at") or merged["purchased_at"])
                merged["expires_at"] = (purchased + timedelta(days=int(payload["days"]))).isoformat()
            payload.pop("days", None)
            if payload.get("opened") is True:
                today = date.today()
                merged["opened_at"] = today.isoformat()
                od = payload.get("opened_days") or opened_days_for(existing.name, existing.category)
                merged["opened_shelf_life_days"] = od
                merged["opened_expires_at"] = (today + timedelta(days=int(od))).isoformat() if od else None
            payload.pop("opened", None)
            if "opened_days" in payload and payload["opened_days"] not in (None, ""):
                opened_at = parse_date(payload.get("opened_at") or merged.get("opened_at") or date.today())
                merged["opened_at"] = opened_at.isoformat()
                merged["opened_shelf_life_days"] = int(payload["opened_days"])
                merged["opened_expires_at"] = (opened_at + timedelta(days=int(payload["opened_days"]))).isoformat()
            payload.pop("opened_days", None)
            merged.update(payload)
            merged.pop("id", None)
            merged.pop("consumed_at", None)
            merged.pop("waste_reason", None)
            try:
                updated = self.storage.update(item_id, **merged)
            except (ValueError, TypeError) as exc:
                raise ApiError(400, str(exc)) from exc
            return serialize_item(updated, today)

    def delete_item(self, item_id: int) -> bool:
        with self.lock:
            if self.storage.get(item_id) is None:
                raise ApiError(404, "食材不存在")
            return self.storage.delete(item_id)

    def consume_item(self, item_id: int, payload: Dict[str, Any]) -> Dict[str, Any]:
        today = date.today()
        payload = payload or {}
        wasted = bool(payload.get("wasted", False))
        reason = str(payload.get("reason") or "")
        quantity = payload.get("quantity")
        if quantity in ("", None):
            quantity = None
        else:
            try:
                quantity = float(quantity)
            except (TypeError, ValueError) as exc:
                raise ApiError(400, "数量必须是数字") from exc
        with self.lock:
            try:
                result = self.storage.consume(
                    item_id, quantity=quantity, today=today, wasted=wasted, reason=reason
                )
            except ValueError as exc:
                raise ApiError(400, str(exc)) from exc
            if result is None:
                raise ApiError(404, "食材不存在或已处理完")
            return serialize_item(result, today)

    def cook_recipe(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """一键做菜：按比例扣减所用到的未过期食材并记录为正常消耗。"""
        name = str((payload or {}).get("name") or "")
        recipe = next((r for r in RECIPES if r.name == name), None)
        if recipe is None:
            raise ApiError(404, "未找到该菜谱")
        today = date.today()
        used, skipped_expired = [], []
        with self.lock:
            for ingredient in recipe.ingredients:
                candidates = [
                    i for i in active_items(self.storage.list_items())
                    if _find_matching(i, ingredient)
                ]
                if not candidates:
                    continue
                item = candidates[0]
                if item.days_left(today) < 0:
                    skipped_expired.append(item.name)
                    continue
                qty = min(item.quantity, 1.0)
                if qty <= 0:
                    continue
                after = self.storage.consume(item.id, quantity=qty, today=today)
                used.append({
                    "name": item.name,
                    "quantity": qty,
                    "unit": item.unit,
                    "finished": after is None or after.consumed_at is not None,
                })
        return {"recipe": recipe.name, "used": used, "skipped_expired": skipped_expired}

    # ---------- 常备与采购 ----------

    def add_staple(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        payload = payload or {}
        name = str(payload.get("name") or "").strip()
        if not name:
            raise ApiError(400, "常备食材名称不能为空")
        preset = suggest_preset(name, payload.get("category") or None)
        try:
            staple = Staple(
                name=name,
                category=payload.get("category") or preset.category,
                min_quantity=float(payload.get("min_quantity") if payload.get("min_quantity") not in (None, "") else 1),
                unit=str(payload.get("unit") or "份"),
            ).normalize()
        except (ValueError, TypeError) as exc:
            raise ApiError(400, str(exc)) from exc
        with self.lock:
            self.storage.add_staple(staple)
        return asdict(staple)

    def remove_staple(self, name: str) -> bool:
        with self.lock:
            if not self.storage.remove_staple(name):
                raise ApiError(404, "常备项不存在")
            return True

    def purchase(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """把采购清单里的一项直接买回来入库。"""
        return self.add_item(payload)

    def add_manual_shopping(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """手动采购项通过临时加入常备清单（最低量 0 不会生成缺口）无法实现，
        因此前端只在本地暂存手动项；此接口保留给外部调用者写入常备清单。"""
        return self.add_staple({
            "name": (payload or {}).get("name"),
            "category": (payload or {}).get("category") or "其他",
            "min_quantity": (payload or {}).get("min_quantity", 1),
            "unit": (payload or {}).get("unit", "份"),
        })

    # ---------- 备份、示例与数据管理 ----------

    def export_backup(self) -> Dict[str, Any]:
        with self.lock:
            return {
                "format": "freshkeeper-backup",
                "version": 1,
                "exported_at": datetime.now().isoformat(timespec="seconds"),
                "items": [i.to_dict() for i in self.storage.list_items(include_consumed=True)],
                "staples": [asdict(s) for s in self.storage.list_staples()],
                "events": self.storage.events(),
            }

    def import_backup(self, payload: Dict[str, Any], merge: bool = True) -> Dict[str, int]:
        import tempfile

        if not isinstance(payload, dict) or payload.get("format") != "freshkeeper-backup":
            raise ApiError(400, "不是有效的 FreshKeeper 备份文件")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "backup.json"
            path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
            with self.lock:
                try:
                    return self.storage.import_json(path, merge=merge)
                except (ValueError, TypeError, KeyError) as exc:
                    raise ApiError(400, f"导入失败：{exc}") from exc

    def reset_data(self) -> Dict[str, int]:
        with self.lock:
            with self.storage.conn:
                cur_i = self.storage.conn.execute("DELETE FROM items")
                cur_s = self.storage.conn.execute("DELETE FROM staples")
                self.storage.conn.execute("DELETE FROM events")
            return {"items": cur_i.rowcount, "staples": cur_s.rowcount}

    def seed_demo(self) -> Dict[str, int]:
        """写入一组带 14 天历史流水的示例数据，便于直观体验图表与推荐。"""
        today = date.today()
        samples = [
            ("西红柿", "蔬菜", 3, "个", 2, "保鲜抽屉", 8.5),
            ("青菜", "蔬菜", 1, "把", 1, "保鲜抽屉", 4.0),
            ("鸡蛋", "肉蛋", 10, "个", 12, "冷藏", 12.0),
            ("牛奶", "乳品", 2, "盒", 3, "冷藏", 16.0),
            ("酸奶", "乳品", 4, "杯", 9, "冷藏", 20.0),
            ("米饭", "主食", 2, "份", 1, "冷藏", 6.0),
            ("青椒", "蔬菜", 2, "个", 4, "保鲜抽屉", 4.5),
            ("土豆", "蔬菜", 4, "个", 20, "常温", 7.0),
            ("蒜", "调味", 1, "头", 60, "常温", 3.0),
            ("面条", "主食", 1, "把", 180, "干货柜", 5.0),
            ("豆腐", "豆制品", 1, "盒", 2, "冷藏", 3.5),
            ("苹果", "水果", 5, "个", 14, "冷藏", 15.0),
        ]
        history = [
            ("西红柿炒蛋", "蔬菜", 2, "个", 6.0),
            ("青菜", "蔬菜", 1, "把", 4.0),
            ("牛奶", "乳品", 1, "盒", 8.0),
            ("鸡蛋", "肉蛋", 2, "个", 2.4),
            ("米饭", "主食", 1, "份", 3.0),
            ("酸奶", "乳品", 2, "杯", 10.0),
            ("苹果", "水果", 1, "个", 3.0),
        ]
        with self.lock:
            with self.storage.conn:
                self.storage.conn.execute("DELETE FROM items")
                self.storage.conn.execute("DELETE FROM staples")
                self.storage.conn.execute("DELETE FROM events")
            for name, cat, qty, unit, days, loc, price in samples:
                item = Item(
                    name=name, category=cat, quantity=qty, unit=unit,
                    purchased_at=today, expires_at=today + timedelta(days=days),
                    location=loc, price=price,
                ).normalize()
                self.storage.add(item)
                self.storage.log_add_event(item, today)
            for name, cat, qty, unit in (
                ("鸡蛋", "肉蛋", 6, "个"), ("牛奶", "乳品", 2, "盒"),
                ("青菜", "蔬菜", 1, "把"), ("西红柿", "蔬菜", 2, "个"),
                ("豆腐", "豆制品", 1, "盒"), ("蒜", "调味", 1, "头"),
            ):
                self.storage.add_staple(Staple(name, cat, qty, unit))
            # 造 14 天有起伏的消耗/浪费流水，让趋势图有真实观感
            for back in range(14, 0, -1):
                day = today - timedelta(days=back)
                picks = history[(back * 3) % len(history):][:2] or history[:1]
                for name, cat, qty, unit, amount in picks:
                    self._insert_event(name, cat, "add", qty, unit, amount * 1.2, day)
                    action = "waste" if back in (11, 6, 2) and name in ("青菜", "牛奶") else "consume"
                    self._insert_event(name, cat, action, qty, unit, amount, day,
                                       "忘记及时吃" if action == "waste" else "")
            # 今天也来几条，让当日趋势不为 0
            self._insert_event("西红柿", "蔬菜", "consume", 1, "个", 2.8, today)
            self._insert_event("青菜", "蔬菜", "waste", 1, "把", 4.0, today, "放太久")
        return {"items": len(samples), "staples": 6}

    def _insert_event(self, name, cat, action, qty, unit, amount, day, reason=""):
        with self.storage.conn:
            self.storage.conn.execute(
                """INSERT INTO events
                   (item_name, category, action, quantity, unit, amount, happened_at, reason)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (name, cat, action, qty, unit, round(amount, 2), day.isoformat(), reason),
            )

    # ---------- 路由分发 ----------

    def handle(
        self,
        method: str,
        path: str,
        query: Dict[str, list],
        body: Optional[Dict[str, Any]] = None,
    ) -> Tuple[int, Any]:
        """返回 (HTTP 状态码, 响应对象)。"""
        body = body or {}
        method = method.upper()
        parts = [p for p in urlparse(path).path.split("/") if p]

        if not parts:
            raise ApiError(404, "未找到页面")
        if parts[0] != "api":
            raise ApiError(404, "未找到接口")

        # /api/pair：局域网配对，用 PIN 换取会话令牌
        if parts == ["api", "pair"] and method == "POST":
            if not self.pair_pin:
                return 200, {"paired": True, "lan": False}
            if str(body.get("pin") or "").strip() != self.pair_pin:
                raise ApiError(401, "配对码不正确")
            return 200, {"paired": True, "lan": True, "token": self.pair_token}
        if parts == ["api", "health"] and method == "GET":
            return 200, {"ok": True, "pair_required": bool(self.pair_pin)}

        # /api/state
        if parts == ["api", "state"] and method == "GET":
            days = int(query.get("days", ["30"])[0])
            return 200, self.snapshot(days)
        if parts == ["api", "presets"] and method == "GET":
            q = str(query.get("q", [""])[0]).strip()
            mode = str(query.get("mode", [""])[0]).strip()
            if q and mode == "search":
                hits = [
                    {
                        "name": name, "days": days, "location": loc, "category": cat,
                        "opened_days": opened_days_for(name, cat),
                    }
                    for name, (days, loc, cat) in PRESET_DATA.items()
                    if alias_matches(q, name)
                ]
                hits.sort(key=lambda e: (
                    0 if canonical_name(q) == e["name"] else 1,
                    0 if q in e["name"] else 1,
                    len(e["name"]),
                ))
                return 200, {"query": q, "items": hits[:30]}
            if q:
                p = suggest_preset(q)
                return 200, {"query": q, "preset": asdict(p), "description": describe(p)}
            return 200, {"presets": [
                {"name": name, "days": days, "location": loc, "category": cat,
                 "opened_days": opened_days_for(name, cat)}
                for name, (days, loc, cat) in PRESET_DATA.items()
            ]}
        if parts == ["api", "stats"] and method == "GET":
            days = int(query.get("days", ["30"])[0])
            with self.lock:
                items = self.storage.list_items(include_consumed=True)
                events = self.storage.events()
            stats = compute_stats(items, events, days=days)
            data = asdict(stats)
            data["today"] = stats.today.isoformat()
            return 200, data
        if parts == ["api", "events"] and method == "GET":
            with self.lock:
                return 200, self.storage.events()[:100]
        if parts == ["api", "recipes"] and method == "GET":
            return 200, [asdict(r) for r in RECIPES]
        if parts == ["api", "backup"] and method == "GET":
            return 200, self.export_backup()
        if parts == ["api", "backup"] and method == "POST":
            payload = body.get("payload") if "payload" in body else body
            data = self.import_backup(payload, merge=bool(body.get("merge", True)))
            return 200, data
        if parts == ["api", "demo"] and method == "POST":
            return 200, self.seed_demo()
        if parts == ["api", "reset"] and method == "POST":
            return 200, self.reset_data()

        # /api/items
        if parts == ["api", "items"] and method == "GET":
            today = date.today()
            with self.lock:
                items = self.storage.list_items(include_consumed=False)
            return 200, [serialize_item(i, today) for i in items]
        if parts == ["api", "items"] and method == "POST":
            return 201, self.add_item(body)
        if len(parts) == 3 and parts[1] == "items" and parts[2].isdigit():
            item_id = int(parts[2])
            if method == "PUT":
                return 200, self.update_item(item_id, body)
            if method == "DELETE":
                self.delete_item(item_id)
                return 200, {"deleted": item_id}
        if len(parts) == 4 and parts[1] == "items" and parts[2].isdigit() and parts[3] == "consume" and method == "POST":
            return 200, self.consume_item(int(parts[2]), body)

        # /api/cook
        if parts == ["api", "cook"] and method == "POST":
            return 200, self.cook_recipe(body)

        # /api/staples
        if parts == ["api", "staples"] and method == "GET":
            with self.lock:
                return 200, [asdict(s) for s in self.storage.list_staples()]
        if parts == ["api", "staples"] and method == "POST":
            return 201, self.add_staple(body)
        if len(parts) == 3 and parts[1] == "staples" and method == "DELETE":
            from urllib.parse import unquote
            return 200, {"removed": self.remove_staple(unquote(parts[2]))}

        # /api/shopping
        if parts == ["api", "shopping"] and method == "GET":
            with self.lock:
                items = self.storage.list_items()
                staples = self.storage.list_staples()
            return 200, [asdict(e) for e in build_shopping_list(items, staples)]
        if parts == ["api", "shopping", "purchase"] and method == "POST":
            return 201, self.purchase(body)
        if parts == ["api", "shopping", "manual"] and method == "POST":
            return 201, self.add_manual_shopping(body)

        raise ApiError(404, f"未知接口：{method} {path}")


def make_handler(service: WebService):
    """生成一个绑定 WebService 的 HTTP 处理器。"""

    class Handler(BaseHTTPRequestHandler):
        server_version = f"FreshKeeper/{__version__}"

        def log_message(self, fmt, *args):
            # 静默常规访问日志，保持终端干净；错误仍由响应体体现
            return

        def _send_json(self, code: int, payload: Any):
            raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(raw)

        def _send_file(self, rel: str):
            target = (WEBUI_DIR / rel).resolve()
            try:
                target.relative_to(WEBUI_DIR.resolve())
            except ValueError:
                self._send_json(403, {"ok": False, "error": "禁止访问"})
                return
            if not target.is_file():
                self._send_json(404, {"ok": False, "error": "文件不存在"})
                return
            ctype = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
            if target.suffix == ".webmanifest":
                ctype = "application/manifest+json"
            elif target.name == "sw.js":
                ctype = "application/javascript"
            if ctype.startswith("text/") or ctype == "application/javascript":
                ctype += "; charset=utf-8"
            raw = target.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-cache")
            if target.name == "sw.js":
                self.send_header("Service-Worker-Allowed", "/")
            self.end_headers()
            self.wfile.write(raw)

        def _cookie(self, name: str) -> str:
            for part in str(self.headers.get("Cookie") or "").split(";"):
                key, _, val = part.strip().partition("=")
                if key == name:
                    return val
            return ""

        def _pair_ok(self) -> bool:
            if not service.pair_pin:
                return True
            return secrets.compare_digest(self._cookie("fk_pair"), service.pair_token or "")

        def _csrf_ok(self) -> bool:
            origin = self.headers.get("Origin") or self.headers.get("Referer")
            if not origin:
                return True
            host = self.headers.get("Host") or ""
            return urlparse(origin).netloc == host

        def _dispatch(self, method: str):
            parsed = urlparse(self.path)
            path = parsed.path
            if path.startswith("/api/") and not self._pair_ok() and path not in ("/api/pair", "/api/health"):
                return self._send_json(401, {"ok": False, "pair_required": True, "error": "请先输入电脑端显示的配对码"})
            if method in ("POST", "PUT", "DELETE") and service.pair_pin and not self._csrf_ok():
                return self._send_json(403, {"ok": False, "error": "跨站请求被拒绝"})
            if path == "/" or path == "/index.html":
                return self._send_file("index.html")
            if path == "/sw.js":
                return self._send_file("sw.js")
            if path.startswith("/assets/"):  # 向后兼容旧版静态路径
                return self._send_file(path[len("/assets/"):])
            if path.startswith("/categories/"):
                return self._send_file(path.lstrip("/"))
            static_names = {
                "style.css", "app.js", "data.js", "local-engine.js",
                "manifest.webmanifest", "icon-180.png", "icon-192.png", "icon-512.png",
            }
            if path.startswith("/") and path[1:] in static_names:
                return self._send_file(path[1:])

            body: Dict[str, Any] = {}
            length = int(self.headers.get("Content-Length") or 0)
            if length > 0:
                raw = self.rfile.read(length)
                try:
                    body = json.loads(raw.decode("utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError):
                    return self._send_json(400, {"ok": False, "error": "请求体不是合法 JSON"})
                if not isinstance(body, dict):
                    return self._send_json(400, {"ok": False, "error": "请求体必须是 JSON 对象"})

            try:
                if path == "/api/pair" and method == "POST":
                    code, data = service.handle(method, path, parse_qs(parsed.query), body)
                    if data.get("paired") and data.get("token"):
                        self.send_response(code)
                        self.send_header("Content-Type", "application/json; charset=utf-8")
                        self.send_header("Set-Cookie",
                                         f"fk_pair={data['token']}; Path=/; SameSite=Strict; HttpOnly; Max-Age=604800")
                        raw = json.dumps({"ok": True, "data": {"paired": True, "lan": True}}, ensure_ascii=False).encode("utf-8")
                        self.send_header("Content-Length", str(len(raw)))
                        self.send_header("Cache-Control", "no-store")
                        self.end_headers()
                        self.wfile.write(raw)
                        return
                    return self._send_json(code, {"ok": True, "data": data})
                code, data = service.handle(method, path, parse_qs(parsed.query), body)
                self._send_json(code, {"ok": True, "data": data})
            except ApiError as exc:
                self._send_json(exc.code, {"ok": False, "error": exc.message})
            except ValueError as exc:
                self._send_json(400, {"ok": False, "error": str(exc)})
            except Exception as exc:  # pragma: no cover - 兜底避免服务端崩掉
                self._send_json(500, {"ok": False, "error": f"服务器内部错误：{exc}"})

        def do_GET(self):
            self._dispatch("GET")

        def do_POST(self):
            self._dispatch("POST")

        def do_PUT(self):
            self._dispatch("PUT")

        def do_DELETE(self):
            self._dispatch("DELETE")

    return Handler


def create_server(
    db_path: Optional[str] = None,
    host: str = "127.0.0.1",
    port: int = 8765,
    pair_pin: Optional[str] = None,
) -> Tuple[ThreadingHTTPServer, WebService]:
    """创建并返回 (服务器, 服务实例)，port=0 时由系统分配空闲端口。"""
    lan = host not in ("127.0.0.1", "localhost", "::1")
    pin = pair_pin or (str(secrets.randbelow(900000) + 100000) if lan else None)
    service = WebService(db_path, pair_pin=pin)
    server = ThreadingHTTPServer((host, port), make_handler(service))
    server.daemon_threads = True
    return server, service


def run_web(
    db_path: Optional[str] = None,
    host: str = "127.0.0.1",
    port: int = 8765,
    open_browser: bool = True,
    pair_pin: Optional[str] = None,
) -> int:
    lan = host not in ("127.0.0.1", "localhost", "::1")
    server, service = create_server(db_path, host=host, port=port, pair_pin=pair_pin)
    actual_port = server.server_address[1]
    url = f"http://{host}:{actual_port}"
    print(f"FreshKeeper {__version__} 已启动：{url}")
    print("数据仅保存在本机 SQLite；按 Ctrl+C 停止服务。")
    if lan:
        print("⚠️  已开放局域网访问：同一 Wi-Fi 下其他设备可访问本机服务，请仅使用可信网络。")
        print(f"🔐 手机首次连接需输入配对码：{service.pair_pin}（重启服务后会失效）")
    elif service.pair_pin:
        print(f"🔐 已启用配对码保护：{service.pair_pin}")
    if open_browser:
        threading.Timer(0.4, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止。")
    finally:
        server.server_close()
        service.close()
    return 0
