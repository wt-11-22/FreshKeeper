"""命令行入口：python main.py --cli <command> [options]。"""

from __future__ import annotations

import argparse
import sys
from datetime import date, timedelta
from typing import List, Optional

from . import __version__, configure_stdio
from .expiry import format_alerts, status_of
from .models import CATEGORIES, LOCATIONS, Item, Staple, parse_date
from .presets import describe, suggest as suggest_preset
from .recipes import format_suggestions, suggest_recipes
from .shopping import build_shopping_list, format_shopping_list
from .stats import compute_stats, format_stats
from .storage import Storage


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="freshkeeper",
        description="鲜存管家 - 本地食材与保质期管理，减少食物浪费",
    )
    parser.add_argument("--version", action="version", version=f"FreshKeeper {__version__}")
    parser.add_argument("--db", help="指定数据库路径（默认 ~/.freshkeeper/freshkeeper.db）")
    sub = parser.add_subparsers(dest="command")

    p_add = sub.add_parser("add", help="添加食材")
    p_add.add_argument("--name", required=True, help="食材名称")
    p_add.add_argument("--category", default=None, choices=CATEGORIES, help="分类（省略时按食材自动判断）")
    p_add.add_argument("--qty", type=float, default=1.0, help="数量")
    p_add.add_argument("--unit", default="份", help="单位，如 个/袋/斤")
    p_add.add_argument("--days", type=int, default=None, help="保质期天数（省略时按食材自动建议）")
    p_add.add_argument("--expires", help="直接指定到期日 YYYY-MM-DD")
    p_add.add_argument("--opened-at", help="开封日期 YYYY-MM-DD")
    p_add.add_argument("--opened-days", type=int, default=None, help="开封后保质期天数（省略时按食材建议）")
    p_add.add_argument("--purchased", help="购买日期 YYYY-MM-DD（默认今天）")
    p_add.add_argument("--location", default=None, choices=LOCATIONS, help="存放位置（省略时自动建议）")
    p_add.add_argument("--price", type=float, default=0.0, help="本次购买总价（元）")
    p_add.add_argument("--note", default="")

    p_list = sub.add_parser("list", help="查看库存")
    p_list.add_argument("--all", action="store_true", help="包含已消耗的条目")
    p_list.add_argument("--category", choices=CATEGORIES)
    p_list.add_argument("--location", choices=LOCATIONS)
    p_list.add_argument("--status", choices=("已过期", "今天到期", "紧急(1-2天)", "临期(3-7天)", "新鲜"))

    p_today = sub.add_parser("today", help="查看临期与过期提醒")
    p_today.add_argument("--within", type=int, default=7, help="提前多少天提醒（默认 7）")

    p_suggest = sub.add_parser("suggest", help="推荐今天吃什么")
    p_suggest.add_argument("--limit", type=int, default=5)

    p_open = sub.add_parser("open", help="标记已开封并切换为开封后保质期")
    p_open.add_argument("id", type=int, help="食材 ID")
    p_open.add_argument("--at", help="开封日期 YYYY-MM-DD（默认今天）")
    p_open.add_argument("--days", type=int, default=None, help="开封后保质期天数（省略时按食材建议）")

    p_use = sub.add_parser("use", help="标记消耗或浪费")
    p_use.add_argument("id", type=int, help="食材 ID")
    p_use.add_argument("--qty", type=float, help="消耗数量（默认全部）")
    p_use.add_argument("--wasted", action="store_true", help="标记为浪费")
    p_use.add_argument("--reason", default="", help="浪费原因")

    p_shop = sub.add_parser("shopping", help="生成采购清单")
    p_shop.add_argument("--extra", nargs="*", default=[], help="额外手动添加的采购项")

    p_stats = sub.add_parser("stats", help="查看库存与浪费统计")
    p_stats.add_argument("--days", type=int, default=30, help="统计最近多少天（默认 30）")

    p_staples = sub.add_parser("staples", help="管理常备清单")
    sub_staples = p_staples.add_subparsers(dest="staple_action")
    ps_add = sub_staples.add_parser("add", help="添加常备食材")
    ps_add.add_argument("--name", required=True)
    ps_add.add_argument("--category", default="其他", choices=CATEGORIES)
    ps_add.add_argument("--min-qty", type=float, default=1.0)
    ps_add.add_argument("--unit", default="份")
    sub_staples.add_parser("list", help="查看常备清单")
    ps_rm = sub_staples.add_parser("remove", help="移除常备食材")
    ps_rm.add_argument("name")
    # 未指定子动作时默认展示清单
    p_staples.set_defaults(staple_action="list")

    p_export = sub.add_parser("export", help="导出备份")
    p_export.add_argument("--format", choices=("json", "csv"), default="json")
    p_export.add_argument("--output", help="输出文件路径")

    p_import = sub.add_parser("import", help="从备份恢复")
    p_import.add_argument("--file", required=True, help="备份文件路径")
    p_import.add_argument("--replace", action="store_true", help="清空现有数据后再导入")

    sub.add_parser("demo", help="写入一组示例数据以便体验")
    return parser


def _fmt_item_line(item: Item, today: date) -> str:
    status = status_of(item, today)
    left = item.days_left(today)
    left_text = "已过期" if left < 0 else ("今天到期" if left == 0 else f"{left} 天")
    qty = f"{item.quantity:g}{item.unit}"
    opened = ""
    if item.opened_at:
        opened = f" 已开封({item.opened_at.isoformat()}，开封后 {item.opened_shelf_life_days or '自定义'} 天)"
    return (
        f"  #{item.id:<3} {item.name:<12} {item.category:<5} {qty:<10} "
        f"到期 {item.effective_expires_at().isoformat()} ({left_text:<8}) "
        f"[{status}] {item.location} ¥{item.price:.2f}{opened}"
    )


def _cmd_list(args, storage: Storage, today: date) -> int:
    items = storage.list_items(
        include_consumed=args.all,
        category=args.category,
        location=args.location,
        status=args.status,
        today=today,
    )
    print(f"库存列表（共 {len(items)} 项）")
    if not items:
        print("  空空如也，用 `add` 添加第一样食材吧。")
    for item in items:
        print(_fmt_item_line(item, today))
    return 0


def _cmd_demo(storage: Storage, today: date) -> int:
    samples = [
        ("西红柿", "蔬菜", 3, "个", 2, "冷藏", 8.5),
        ("鸡蛋", "肉蛋", 10, "个", 12, "冷藏", 12.0),
        ("青菜", "蔬菜", 1, "把", 1, "保鲜抽屉", 4.0),
        ("牛奶", "乳品", 2, "盒", 5, "冷藏", 16.0),
        ("酸奶", "乳品", 4, "杯", 9, "冷藏", 20.0),
        ("米饭", "主食", 2, "份", 2, "冷藏", 6.0),
        ("面条", "主食", 1, "把", 180, "干货柜", 5.0),
        ("蒜", "调味", 1, "头", 60, "常温", 3.0),
        ("土豆", "蔬菜", 4, "个", 20, "常温", 7.0),
        ("青椒", "蔬菜", 2, "个", 4, "保鲜抽屉", 4.5),
    ]
    for name, cat, qty, unit, days, loc, price in samples:
        item = Item(
            name=name, category=cat, quantity=qty, unit=unit,
            purchased_at=today, expires_at=today + timedelta(days=days),
            location=loc, price=price,
        ).normalize()
        storage.add(item)
        storage.log_add_event(item, today)
    for name, cat, qty, unit in (
        ("鸡蛋", "肉蛋", 6, "个"), ("牛奶", "乳品", 2, "盒"),
        ("青菜", "蔬菜", 1, "把"), ("西红柿", "蔬菜", 2, "个"),
        ("蒜", "调味", 1, "头"),
    ):
        storage.add_staple(Staple(name, cat, qty, unit))
    print("已写入 10 项示例食材与 5 项常备清单，试试 `today`、`suggest`、`shopping` 吧。")
    return 0


def main(argv: Optional[List[str]] = None, storage: Optional[Storage] = None) -> int:
    configure_stdio()
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command is None:
        parser.print_help()
        return 0

    today = date.today()
    own_storage = storage is None
    store = storage if storage is not None else Storage(args.db)
    try:
        if args.command == "add":
            purchased = parse_date(args.purchased) if args.purchased else today
            preset = suggest_preset(args.name, args.category)
            shelf_days = args.days if args.days is not None else (
                None if args.expires else preset.shelf_life_days
            )
            opened_at = parse_date(args.opened_at) if args.opened_at else None
            opened_days = args.opened_days
            if opened_at and opened_days is None:
                opened_days = preset.opened_shelf_life_days
            item = Item(
                name=args.name,
                category=args.category or preset.category,
                quantity=args.qty,
                unit=args.unit,
                purchased_at=purchased,
                expires_at=parse_date(args.expires) if args.expires else None,
                shelf_life_days=shelf_days,
                opened_at=opened_at,
                opened_shelf_life_days=opened_days,
                location=args.location or preset.location,
                price=args.price,
                note=args.note,
            ).normalize()
            saved = store.add(item)
            store.log_add_event(saved, today)
            auto_hint = f"（{describe(preset)}）" if args.days is None and not args.expires else ""
            print(f"已添加：#{saved.id} {saved.name}，到期日 {saved.effective_expires_at().isoformat()}{auto_hint}")
            return 0

        if args.command == "open":
            existing = store.get(args.id)
            if existing is None or existing.consumed_at is not None:
                print(f"找不到可开封的食材 #{args.id}", file=sys.stderr)
                return 1
            from .presets import opened_days_for
            opened_at = parse_date(args.at) if args.at else today
            opened_days = args.days if args.days is not None else opened_days_for(existing.name, existing.category)
            updated = store.update(
                args.id,
                opened_at=opened_at.isoformat(),
                opened_shelf_life_days=opened_days,
                opened_expires_at=(opened_at + timedelta(days=opened_days)).isoformat() if opened_days else None,
            )
            hint = f"（开封后 {opened_days} 天）" if opened_days else "（未设开封后期限）"
            print(f"已标记开封：{updated.name}，新到期日 {updated.effective_expires_at().isoformat()}{hint}")
            return 0

        if args.command == "list":
            return _cmd_list(args, store, today)

        if args.command == "today":
            print(format_alerts(store.list_items(), today, args.within))
            return 0

        if args.command == "suggest":
            print(format_suggestions(suggest_recipes(store.list_items(), today, args.limit)))
            return 0

        if args.command == "use":
            updated = store.consume(
                args.id, quantity=args.qty, today=today,
                wasted=args.wasted, reason=args.reason,
            )
            if updated is None:
                print(f"找不到可消耗的食材 #{args.id}（可能已处理完）", file=sys.stderr)
                return 1
            action = "浪费" if args.wasted else "消耗"
            state = f"已吃完（{action}）" if updated.consumed_at else f"剩余 {updated.quantity:g}{updated.unit}"
            print(f"已标记{action}：{updated.name}，{state}")
            return 0

        if args.command == "shopping":
            entries = build_shopping_list(
                store.list_items(), store.list_staples(), today, args.extra,
            )
            print(format_shopping_list(entries, store.list_items(), today))
            return 0

        if args.command == "stats":
            stats = compute_stats(
                store.list_items(include_consumed=True), store.events(), today, args.days,
            )
            print(format_stats(stats))
            return 0

        if args.command == "staples":
            action = args.staple_action
            if action == "add":
                staple = store.add_staple(Staple(
                    args.name, args.category, args.min_qty, args.unit,
                ))
                print(f"已设置常备：{staple.name} ≥ {staple.min_quantity:g}{staple.unit}")
            elif action == "remove":
                ok = store.remove_staple(args.name)
                print("已移除" if ok else "未找到该常备项")
            else:
                staples = store.list_staples()
                print(f"常备清单（{len(staples)} 项）")
                for s in staples:
                    print(f"  - {s.name} ≥ {s.min_quantity:g}{s.unit} [{s.category}]")
            return 0

        if args.command == "export":
            default_name = f"freshkeeper-backup.{args.format}"
            out = store.export_json(args.output or default_name) if args.format == "json" \
                else store.export_csv(args.output or default_name)
            print(f"备份已导出：{out}")
            return 0

        if args.command == "import":
            counts = store.import_json(args.file, merge=not args.replace)
            print(f"导入完成：食材 {counts['items']} 项、常备 {counts['staples']} 项、流水 {counts['events']} 条")
            return 0

        if args.command == "demo":
            return _cmd_demo(store, today)

        return 1
    except (ValueError, OSError) as exc:
        print(f"操作失败：{exc}", file=sys.stderr)
        return 1
    finally:
        if own_storage:
            store.close()
