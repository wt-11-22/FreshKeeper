"""Tkinter 桌面界面：让不习惯命令行的家人也能轻松使用。"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Optional

from . import configure_stdio
from .expiry import EXPIRED, SOON, TODAY, URGENT, format_alerts, status_of
from .models import CATEGORIES, LOCATIONS, Item, parse_date
from .recipes import format_suggestions, suggest_recipes
from .shopping import build_shopping_list, format_shopping_list
from .stats import compute_stats, format_stats
from .storage import Storage

tk = None
ttk = None
messagebox = None


def _load_tk():
    """延迟导入 Tkinter，使无 GUI 环境仍能导入本模块并使用命令行。"""
    global tk, ttk, messagebox
    if tk is None:
        import tkinter as _tk
        from tkinter import messagebox as _messagebox, ttk as _ttk
        tk, ttk, messagebox = _tk, _ttk, _messagebox
    return tk


COLUMNS = (
    ("id", "ID", 48),
    ("name", "食材", 120),
    ("category", "分类", 72),
    ("quantity", "数量", 90),
    ("expires_at", "到期日", 105),
    ("days_left", "剩余", 76),
    ("status", "状态", 110),
    ("location", "存放", 82),
    ("price", "金额", 72),
)


class FreshKeeperApp:
    def __init__(self, root: "tk.Tk", storage: Storage):
        _load_tk()
        self.root = root
        self.storage = storage
        self.today = date.today()
        self.root.title("鲜存管家 FreshKeeper - 减少食物浪费")
        self.root.geometry("1060x660")
        self.root.minsize(900, 560)
        self.root.configure(bg="#f5f7f4")

        self._build_toolbar()
        self._build_table()
        self._build_panels()
        self._build_statusbar()
        self.refresh()

    def _build_toolbar(self):
        bar = ttk.Frame(self.root, padding=(10, 8))
        bar.pack(fill="x")
        ttk.Label(bar, text="鲜存管家", font=("Microsoft YaHei UI", 14, "bold")).pack(side="left", padx=(0, 14))
        for text, cmd in (
            ("添加食材", self._add_item),
            ("编辑", self._edit_item),
            ("标记消耗", self._consume),
            ("标记浪费", lambda: self._consume(wasted=True)),
            ("删除", self._delete_item),
            ("刷新", self.refresh),
        ):
            ttk.Button(bar, text=text, command=cmd).pack(side="left", padx=3)

    def _build_table(self):
        frame = ttk.Frame(self.root, padding=(10, 0, 10, 8))
        frame.pack(fill="both", expand=True)
        cols = [c[0] for c in COLUMNS]
        self.tree = ttk.Treeview(frame, columns=cols, show="headings", selectmode="browse", height=11)
        for key, title, width in COLUMNS:
            self.tree.heading(key, text=title)
            self.tree.column(key, width=width, anchor="center" if key in ("id", "days_left", "status", "price") else "w")
        self.tree.tag_configure(EXPIRED, foreground="#c0392b")
        self.tree.tag_configure(TODAY, foreground="#d35400")
        self.tree.tag_configure(URGENT, foreground="#e67e22")
        self.tree.tag_configure(SOON, foreground="#b7950b")
        self.tree.tag_configure("fresh", foreground="#1e8449")

        scroll = ttk.Scrollbar(frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        self.tree.bind("<Double-1>", lambda _e: self._edit_item())

    def _build_panels(self):
        book = ttk.Notebook(self.root)
        book.pack(fill="both", expand=False, padx=10, pady=(0, 8), ipady=4)
        self.panels = {}
        for title in ("今日提醒", "今天吃什么", "采购清单", "统计"):
            page = ttk.Frame(book)
            text = tk.Text(
                page, wrap="word", height=9, font=("Microsoft YaHei UI", 10),
                bg="#ffffff", fg="#263238", relief="flat", padx=10, pady=8,
            )
            text.pack(fill="both", expand=True)
            text.configure(state="disabled")
            book.add(page, text=title)
            self.panels[title] = text
        self.notebook = book

    def _build_statusbar(self):
        self.status_var = tk.StringVar()
        bar = ttk.Label(self.root, textvariable=self.status_var, anchor="w", padding=(12, 4))
        bar.pack(fill="x")
        self.status_var.set(f"数据保存在本机：{self.storage.db_path}　|　双击条目可编辑")

    # ---------- 数据刷新 ----------

    def refresh(self):
        self.today = date.today()
        for row in self.tree.get_children():
            self.tree.delete(row)
        items = self.storage.list_items(today=self.today)
        for item in items:
            status = status_of(item, self.today)
            left = item.days_left(self.today)
            left_text = "已过期" if left < 0 else ("今天" if left == 0 else f"{left} 天")
            tag = status if status != "新鲜" else "fresh"
            self.tree.insert("", "end", iid=str(item.id), tags=(tag,), values=(
                item.id,
                item.name,
                item.category,
                f"{item.quantity:g}{item.unit}",
                item.expires_at.isoformat() if item.expires_at else "",
                left_text,
                status,
                item.location,
                f"¥{item.price:.2f}",
            ))
        self.status_var.set(
            f"共 {len(items)} 项在库食材　|　数据保存在本机：{self.storage.db_path}　|　双击条目可编辑"
        )
        self._refresh_panels(items)

    def _refresh_panels(self, items):
        suggestions = suggest_recipes(items, self.today)
        entries = build_shopping_list(items, self.storage.list_staples(), self.today)
        stats = compute_stats(self.storage.list_items(include_consumed=True), self.storage.events(), self.today)
        contents = {
            "今日提醒": format_alerts(items, self.today),
            "今天吃什么": format_suggestions(suggestions),
            "采购清单": format_shopping_list(entries, items, self.today),
            "统计": format_stats(stats),
        }
        for title, text in contents.items():
            widget = self.panels[title]
            widget.configure(state="normal")
            widget.delete("1.0", "end")
            widget.insert("1.0", text)
            widget.configure(state="disabled")

    def _selected_item(self) -> Optional[Item]:
        selection = self.tree.selection()
        if not selection:
            messagebox.showinfo("提示", "请先在列表中选择一项食材。")
            return None
        return self.storage.get(int(selection[0]))

    # ---------- 操作 ----------

    def _add_item(self):
        self._item_dialog(None)

    def _edit_item(self):
        item = self._selected_item()
        if item is not None:
            self._item_dialog(item)

    def _item_dialog(self, item: Optional[Item]):
        win = tk.Toplevel(self.root)
        win.title("添加食材" if item is None else f"编辑食材 - {item.name}")
        win.geometry("440x380")
        win.transient(self.root)
        win.resizable(False, False)

        vars_ = {
            "name": tk.StringVar(value=item.name if item else ""),
            "category": tk.StringVar(value=item.category if item else "蔬菜"),
            "quantity": tk.StringVar(value=f"{item.quantity:g}" if item else "1"),
            "unit": tk.StringVar(value=item.unit if item else "份"),
            "days": tk.StringVar(value="7" if item is None else "7"),
            "expires_at": tk.StringVar(value=item.expires_at.isoformat() if item else ""),
            "location": tk.StringVar(value=item.location if item else "冷藏"),
            "price": tk.StringVar(value=f"{item.price:g}" if item else "0"),
            "note": tk.StringVar(value=item.note if item else ""),
        }

        form = ttk.Frame(win, padding=16)
        form.pack(fill="both", expand=True)
        rows = [
            ("食材名称 *", "name"), ("分类", "category"), ("数量", "quantity"),
            ("单位", "unit"), ("保质期天数", "days"), ("到期日(可选)", "expires_at"),
            ("存放位置", "location"), ("总价(元)", "price"), ("备注", "note"),
        ]
        for idx, (label, key) in enumerate(rows):
            ttk.Label(form, text=label).grid(row=idx, column=0, sticky="w", pady=5, padx=(0, 10))
            var = vars_[key]
            if key == "category":
                widget = ttk.Combobox(form, textvariable=var, values=CATEGORIES, state="readonly", width=26)
            elif key == "location":
                widget = ttk.Combobox(form, textvariable=var, values=LOCATIONS, state="readonly", width=26)
            else:
                widget = ttk.Entry(form, textvariable=var, width=28)
            widget.grid(row=idx, column=1, sticky="w", pady=5)

        ttk.Label(form, text="填了到期日则优先使用到期日", foreground="#777777").grid(
            row=len(rows), column=1, sticky="w", pady=(4, 0)
        )

        def submit():
            try:
                purchased = item.purchased_at if item else self.today
                expires = parse_date(vars_["expires_at"].get()) if vars_["expires_at"].get().strip() else None
                shelf_days = None if expires else int(vars_["days"].get())
                data = Item(
                    name=vars_["name"].get(),
                    category=vars_["category"].get(),
                    quantity=float(vars_["quantity"].get() or 0),
                    unit=vars_["unit"].get(),
                    purchased_at=purchased,
                    expires_at=expires,
                    shelf_life_days=shelf_days,
                    location=vars_["location"].get(),
                    price=float(vars_["price"].get() or 0),
                    note=vars_["note"].get(),
                    id=item.id if item else None,
                    consumed_at=item.consumed_at if item else None,
                    waste_reason=item.waste_reason if item else "",
                ).normalize()
                if item:
                    self.storage.update(item.id, **{
                        k: v for k, v in data.to_dict().items()
                        if k not in ("id", "consumed_at", "waste_reason")
                    })
                else:
                    saved = self.storage.add(data)
                    self.storage.log_add_event(saved, self.today)
                win.destroy()
                self.refresh()
            except (ValueError, TypeError) as exc:
                messagebox.showerror("输入有误", str(exc), parent=win)

        btns = ttk.Frame(win, padding=(0, 0, 16, 14))
        btns.pack(fill="x")
        ttk.Button(btns, text="取消", command=win.destroy).pack(side="right", padx=6)
        ttk.Button(btns, text="保存", command=submit).pack(side="right")
        win.bind("<Return>", lambda _e: submit())

    def _consume(self, wasted: bool = False):
        item = self._selected_item()
        if item is None:
            return
        title = "标记浪费" if wasted else "标记消耗"
        answer = messagebox.askyesno(
            title,
            f"确定将「{item.name}（{item.quantity:g}{item.unit}）」全部标记为{title}吗？\n"
            "如需部分消耗，请使用命令行：python main.py --cli use ID --qty 数量",
            parent=self.root,
        )
        if answer:
            reason = ""
            if wasted:
                reason = "过期/变质"
            self.storage.consume(item.id, today=self.today, wasted=wasted, reason=reason)
            self.refresh()

    def _delete_item(self):
        item = self._selected_item()
        if item is None:
            return
        if messagebox.askyesno("删除", f"确定从库存中删除「{item.name}」吗？", parent=self.root):
            self.storage.delete(item.id)
            self.refresh()


def run_gui(db_path: Optional[str] = None) -> int:
    configure_stdio()
    try:
        _load_tk()
    except ImportError:
        print("当前 Python 未安装 Tkinter，请改用命令行模式：python main.py --cli --help")
        return 1
    root = tk.Tk()
    with Storage(db_path) as storage:
        FreshKeeperApp(root, storage)
        root.mainloop()
    return 0
