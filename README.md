# 鲜存管家 FreshKeeper

> 完全离线、零第三方依赖的家庭食材与保质期管家：少扔点菜、少花点钱，顺便解决「今天吃什么」。现在升级为 **v0.2.0 本地 Web 应用**——浏览器打开，卡片、图表、一键操作，手机也能用。

很多食材不是舍不得买，是**忘了冰箱里还有半棵青菜**。FreshKeeper 把这件小事做简单：记下买了什么、什么时候到期，它按紧急度提醒你，直接推荐**优先消耗临期食材**的家常菜，还能一键做菜扣减库存、一键把买回来的东西入库。

[English](#english) · [功能亮点](#功能亮点) · [快速开始](#快速开始) · [界面导览](#界面导览) · [命令行](#命令行) · [数据隐私](#数据隐私)

## 为什么做这个

- **高级且好用**：现代响应式 Web 界面，深浅主题、高 DPI 原生 Canvas 图表、卡片与表格双视图、Toast 提示、键盘快捷键，不用装任何前端框架或包
- **不联网、不注册、不上传**：所有数据只存在你自己电脑的一个 SQLite 文件里，页面资源也全部内置
- **零依赖**：只需要 Python 3.10+ 标准库，不用 `pip install` 任何东西
- **给全家人用**：电脑浏览器直接打开；同一 Wi-Fi 下手机也能访问；长辈和小孩都看得懂的红/橙/黄/绿状态
- **真的能帮上忙**：不是备忘录，而是会按「快过期的先吃掉」排菜谱、自动算常备缺口、统计浪费金额的贴心工具

## 功能亮点

| 模块 | v0.2.0 能力 |
|---|---|
| 📊 **可视化总览** | 冰箱健康度评分、在库数/库存估值/待处理/浪费率四张指标卡、保质期分布环形图、近 14 天消耗与浪费面积趋势图、今日推荐与最该先吃清单 |
| 🧺 **智能库存** | 卡片 / 表格双视图，关键词搜索 + 状态/分类/位置多维筛选；80+ 食材保质期预设，输入名称自动带出天数与存放位置；吃掉 / 丢弃支持部分数量与原因 |
| 🍳 **今天吃什么** | 26 道离线家常菜谱按「优先用掉临期食材 + 材料最齐」排序，显示匹配度、快吃提醒与缺料；**「做了这道菜」一键按比例扣减库存**，**「缺料加采购」一键进清单** |
| 🛒 **采购闭环** | 常备清单自动生成缺口，临期同类提醒别重复囤；手动加临时采购项；勾选后**「买入库」一键入库**并自动套用保质期，形成「发现缺口 → 买 → 入库」闭环 |
| 📈 **统计洞察** | 7 / 30 / 90 天切换，消耗与浪费金额趋势、最易浪费分类排行、库存价值分布、完整流水表 |
| 📖 **保质期速查** | 80+ 常见食材的家庭存放参考，搜索即查，点一下直接用来记账 |
| 💾 **数据与主题** | 深浅主题切换（记忆偏好）、JSON 完整备份与合并恢复、示例数据一键载入、清空数据、快捷键（`N` 新增 / `/` 搜索 / `1-6` 切页 / `Esc` 关闭） |

## 快速开始

需要 **Python 3.10+**（无需安装任何第三方包）：

```bash
# 启动本地 Web 应用，自动打开浏览器（推荐）
python main.py

# 想直接看图表和推荐？在页面左下角点「数据与备份」→「载入示例数据」
# 或者命令行写入示例数据
python main.py --cli demo
```

启动后终端会显示 `http://127.0.0.1:8765`。**只监听本机回环地址**，外部网络无法访问，按 `Ctrl+C` 停止。

```bash
# 换端口 / 不自动开浏览器 / 指定数据库
python main.py --port 9000 --no-browser --db my_kitchen.db

# 同一 Wi-Fi 下用手机访问（打印本机局域网地址，仅在可信网络开启）
python main.py --host 0.0.0.0

# 旧版 Tkinter 桌面窗口仍可使用（需 Python 自带 tkinter）
python main.py --gui
```

## 界面导览

- **总览**：一眼看到冰箱健康度、几样要赶紧吃、钱花在哪、浪费是否变少
- **我的库存**：按到期时间从急到新鲜排列，双击卡片即可编辑；点「吃掉」或「丢弃」可输入部分用量
- **今天吃什么**：每道菜显示「100% 材料齐备 / 还缺什么」与做法；点「做了这道菜」自动扣减所用食材（**会自动跳过已过期食材**，不会让你误吃）
- **采购清单**：常备不足自动生成缺口；买回来点「买入库」，填下价格就完成入库
- **数据统计**：按 7 / 30 / 90 天看趋势与浪费排行，帮朋友圈里最会过日子的人省钱
- **保质期速查**：不确定牛奶能放几天、青菜怎么存？搜一下就有参考

## 命令行

所有核心功能同样支持命令行，与 Web 界面共用同一个数据库：

```bash
python main.py --cli add --name 牛奶 --qty 2 --unit 盒 --price 12   # 只填名字也能自动带出保质期
python main.py --cli add --name 鸡蛋 --qty 10 --unit 个 --expires 2027-01-15
python main.py --cli list
python main.py --cli today --within 3
python main.py --cli suggest --limit 5
python main.py --cli use 1 --qty 1                 # 部分消耗
python main.py --cli use 2 --wasted --reason 发霉   # 标记浪费
python main.py --cli staples add --name 鸡蛋 --min-qty 6 --unit 个
python main.py --cli shopping --extra 纸巾 洗洁精
python main.py --cli stats --days 30
python main.py --cli export --format json --output backup.json
python main.py --cli import --file backup.json
python main.py --cli --help
```

数据库默认保存在 `~/.freshkeeper/freshkeeper.db`，可通过环境变量 `FRESHKEEPER_DB` 或 `--db` 指定其他位置。

## 数据隐私

- **完全本地运行**：Web 服务默认只绑定 `127.0.0.1`，不向任何外部服务器发请求，没有账号、遥测或云同步。
- **页面离线**：HTML / CSS / JS / 图标 / Canvas 图表全部内置于本仓库，无 CDN、无外部字体。
- 数据库就是普通 SQLite 文件，可随时导出 JSON 备份、用任意工具查看或彻底删除。
- 若使用 `--host 0.0.0.0` 开放局域网访问，请仅在家庭等可信网络中使用（Web 服务本身无登录鉴权）。

## 开发与测试

```bash
python -m compileall -q .
python -m unittest discover -s tests -v
```

GitHub Actions 在 Windows + Python 3.10 / 3.11 / 3.12 / 3.13 上执行语法检查、前端 JS 语法检查与 **75 项单元测试**（含 Web API 端到端测试），无需安装任何外部依赖。

## 参与贡献

欢迎提 Issue 或 PR，详见 [CONTRIBUTING.md](CONTRIBUTING.md)：可以补充菜谱与食材保质期预设、增加新的可视化图表、做多语言界面，或改进移动端交互。

## License

[MIT](LICENSE) © 2026 WT-11-22

---

<a id="english"></a>

## English

**FreshKeeper** is an offline, zero-dependency pantry & expiry tracker for families. v0.2.0 introduces a modern **local Web app** (browser-based, responsive, dark/light themes, Canvas charts, one-click cooking and restocking) while keeping the full CLI and optional Tkinter desktop window. It flags expiring items, suggests recipes that use them first, generates a shopping list from your staples, and visualizes food waste — all stored in a local SQLite file.

```bash
python main.py                # start local Web app at http://127.0.0.1:8765
python main.py --cli demo     # load sample data
python main.py --cli suggest  # what to cook today
python -m unittest discover -s tests -v
```

No network requests, no accounts, no third-party packages, no CDN. Licensed under MIT.
