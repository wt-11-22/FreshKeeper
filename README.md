# 鲜存管家 FreshKeeper

> 一款完全离线、零第三方依赖的本地食材与保质期管家：少扔点菜，少花点钱，顺便解决「今天吃什么」。

中国家庭每年因食材过期浪费掉的食物相当可观，很多时候只是**忘了冰箱里还有半棵青菜**。FreshKeeper 把这件小事做简单：记下买了什么、什么时候到期，它会在到期前提醒你，并直接给出**优先消耗临期食材**的家常菜做法。

[English](#english) · [功能](#功能) · [快速开始](#快速开始) · [命令行](#命令行) · [隐私](#数据隐私)

## 为什么做这个

- **不联网、不注册、不上传**：所有数据只存在你自己电脑的一个 SQLite 文件里。
- **零依赖**：只需要 Python 3.10+ 标准库，不用 `pip install` 任何东西；桌面界面用自带 Tkinter。
- **给全家人用**：既有桌面窗口（双击列表可编辑，状态用颜色区分），也有命令行，长辈用窗口、自己用脚本都行。
- **真的能帮上忙**：不是单纯的备忘录，而是会按「快过期的先吃掉」排菜谱、按常备量自动生成采购清单、按月算浪费金额。

## 功能

| 功能 | 说明 |
|---|---|
| 保质期智能建议 | 内置 80+ 常见食材的默认保质期与存放位置，录入名称即自动带出，也可随时手改 |
| 保质期分级 | 已过期 / 今天到期 / 紧急(1-2天) / 临期(3-7天) / 新鲜，自动按紧急程度排序 |
| 今日提醒 | 列出过期与临期食材、所在位置、剩余天数与估值金额 |
| 今天吃什么 | 内置 26 道离线家常菜谱，优先推荐能用掉临期食材、且材料最齐的做法 |
| 采购清单 | 维护「常备清单」（如鸡蛋 ≥ 6 个），库存不足自动生成缺口清单，并提醒先别囤临期同类 |
| 消耗与浪费统计 | 支持部分消耗（金额按比例折算），统计近 N 天消耗/浪费金额、浪费占比与最容易浪费的分类 |
| 备份恢复 | 一键导出 JSON 完整备份或 CSV 表格，可随时导入恢复 |
| 双界面 | Tkinter 桌面窗口 + 完整命令行，共用同一个本地数据库 |

## 快速开始

需要 **Python 3.10+**（无需安装任何第三方包）：

```bash
# 启动桌面界面
python main.py

# 只输入名称也能自动带出保质期与存放位置
python main.py --cli add --name 牛奶 --qty 2 --unit 盒 --price 12

# 先写入一组示例数据体验一下
python main.py --cli demo

# 看看今天该吃什么
python main.py --cli suggest
```

也可以先试一次完整流程（不会污染真实数据，因为用了内存数据库）：

```bash
python main.py --cli demo
python main.py --cli today
python main.py --cli shopping
python main.py --cli stats
```

示例输出：

```text
今日提醒（2026-12-29，未来 7 天内到期）
  即将到期 5 项，优先吃掉：
    - [紧急(1-2天)] 青菜 1把（还剩 1 天，保鲜抽屉，约 4.00 元）
    - [紧急(1-2天)] 米饭 2份（还剩 2 天，冷藏，约 6.00 元）
    - [紧急(1-2天)] 西红柿 3个（还剩 2 天，冷藏，约 8.50 元）

今天吃什么（优先消耗临期食材）
  1. 番茄鸡蛋面（约 15 分钟）
     已有：西红柿、鸡蛋、面条
     优先消耗：西红柿(2天)
     做法：番茄炒出汁加水煮开，下面条和打散的蛋花，撒葱花。
```

## 命令行

```bash
# 添加食材（保质期 5 天，总价 12 元）
python main.py --cli add --name 牛奶 --category 乳品 --qty 2 --unit 盒 --days 5 --price 12

# 直接指定到期日
python main.py --cli add --name 鸡蛋 --qty 10 --unit 个 --expires 2027-01-15 --location 冷藏 --price 15

# 查看库存 / 临期提醒 / 菜谱建议
python main.py --cli list
python main.py --cli today --within 3
python main.py --cli suggest --limit 5

# 标记消耗（支持部分消耗）或浪费
python main.py --cli use 1 --qty 1
python main.py --cli use 2 --wasted --reason 发霉

# 常备清单与采购清单
python main.py --cli staples add --name 鸡蛋 --min-qty 6 --unit 个
python main.py --cli staples list
python main.py --cli shopping --extra 纸巾 洗洁精

# 统计与备份
python main.py --cli stats --days 30
python main.py --cli export --format json --output backup.json
python main.py --cli export --format csv
python main.py --cli import --file backup.json        # 合并导入
python main.py --cli import --file backup.json --replace  # 覆盖导入

# 查看全部命令
python main.py --cli --help
```

数据库默认保存在 `~/.freshkeeper/freshkeeper.db`，可通过环境变量 `FRESHKEEPER_DB` 或 `--db` 指定其他位置。

## 桌面界面

`python main.py` 打开窗口后：

- 上方按钮可添加、编辑、标记消耗/浪费、删除、刷新；**双击任意一行直接编辑**
- 添加时输入食材名称会自动带出建议的保质期与存放位置（如输入「牛奶」→ 7 天 / 冷藏）
- 支持按关键词搜索与按分类筛选；标记消耗/浪费时可输入**部分数量**
- 列表颜色：红色已过期、橙色今天/紧急、黄色临期、绿色新鲜
- 下方五个页签分别是「今日提醒」「今天吃什么」「采购清单」「统计」「常备清单」，随库存变化自动更新；常备清单页签可直接增删常备项
- 可用 `python main.py --db 自定义路径.db` 指定数据库位置

> 若当前 Python 未包含 Tkinter，程序会提示改用命令行模式，其余功能不受影响。

## 数据隐私

- **完全本地运行**：不发起任何网络请求，没有账号、没有遥测、没有云同步。
- 数据库文件就在你自己的电脑上，可以随时用 `export` 导出、用任意 SQLite 工具查看或删除。
- 建议定期 `export --format json` 留一份备份，换电脑时 `import` 即可恢复。

## 开发与测试

```bash
python -m compileall -q .
python -m unittest discover -s tests -v
```

GitHub Actions 会在 Windows + Python 3.10 / 3.11 / 3.12 / 3.13 上自动执行语法检查与 69 项单元测试。核心逻辑（模型、存储、保质期、菜谱、采购、统计、预设、CLI）均与 GUI 解耦，测试无需安装 Tkinter 或任何外部依赖。

## 参与贡献

欢迎提 Issue 或 PR，详见 [CONTRIBUTING.md](CONTRIBUTING.md)：可以补充菜谱与食材保质期预设、增加按位置/类别的可视化统计、做多语言界面，或改进桌面交互。

## License

[MIT](LICENSE) © 2026 WT-11-22

---

<a id="english"></a>

## English

**FreshKeeper** is an offline, zero-dependency pantry & expiry tracker for families. Log what you bought and when it expires; it flags items approaching expiry, suggests home-cooked recipes that use up expiring ingredients first, builds a shopping list from your staples, and tracks food waste — all stored in a local SQLite file with a Tkinter GUI and a full CLI.

```bash
python main.py                # desktop GUI
python main.py --cli demo     # load sample data
python main.py --cli suggest  # what to cook today
python -m unittest discover -s tests -v
```

No network access, no accounts, no third-party packages. Licensed under MIT.
