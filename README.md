# 鲜存管家 FreshKeeper

> 完全离线、零第三方依赖的家庭食材与保质期管家：**手机可安装成 App、没网也能记**，少扔点菜、少花点钱，顺便解决「今天吃什么」。

很多食材不是舍不得买，是**忘了冰箱里还有半棵青菜**。FreshKeeper 把这件小事做简单：在菜市场掏出手机记一笔，它按紧急度提醒你，直接推荐**优先消耗临期食材**的家常菜，还能一键做菜扣减库存、一键把买回来的东西入库。

[English](#english) · [手机安装](#把鲜存管家装到手机) · [功能亮点](#功能亮点) · [快速开始](#快速开始) · [双端与备份](#双端切换与数据互传) · [数据隐私](#数据隐私)

## 为什么做这个

- **真正为手机设计**：底部六宫格导航、44px 以上触摸目标、底部抽屉式表单、搜索与一键新增、安全区适配；可添加到手机桌面，像原生 App 一样全屏启动
- **离线也能用**：PWA + Service Worker 缓存全部界面，浏览器里内置一套完整的离线数据引擎，手机没信号、电脑没开机都能照常记账，数据存在手机本地
- **不联网、不注册、不上传**：无 CDN、无外部字体、无账号、无遥测，所有数据只在你自己的设备上
- **零依赖**：Python 3.10+ 标准库即可运行电脑端服务；手机端纯 HTML/CSS/JS，连 Python 都不需要
- **真的能帮上忙**：按「快过期的先吃掉」排菜谱、自动算常备缺口、统计浪费金额，红/橙/黄/绿一眼看懂

## 把鲜存管家装到手机

三种方式，按使用场景选：

### 方式一：手机独立离线使用（推荐，电脑不用开着）

把本项目的 `freshkeeper/webui/` 目录作为静态站点部署到任意静态托管（或内网静态服务器），手机浏览器打开链接后：

- **iPhone（Safari）**：点底部「分享」→「添加到主屏幕」
- **安卓（Chrome / Edge）**：点菜单 →「安装应用」或「添加到主屏幕」

安装后从桌面图标全屏启动，**没有后端也能工作**：程序自动检测不到电脑服务时切换到「手机本地模式」，库存与流水存在浏览器 **IndexedDB**（自动从旧版 localStorage 迁移，容量更大、不易被「清理缓存」误删），完全离线。超过 14 天未备份会在页面顶部提醒导出 JSON。首次使用可在「数据与备份 → 载入示例数据」看效果。

### 方式二：同一 Wi-Fi 下连电脑服务（多设备共用一份数据库）

```bash
python main.py --host 0.0.0.0
```

终端会打印局域网地址（如 `http://192.168.1.8:8765`）和**一次性 6 位配对码**；手机连同一 Wi-Fi 打开后输入配对码即可，**手机和电脑看到的是同一份 SQLite 数据**，适合家里多人共用。配对状态以 `SameSite=Strict` Cookie 保存，并校验跨站写请求（CSRF）；服务重启后配对码失效，需重新输入。也可用 `--pin 123456` 指定配对码。仅在可信家庭网络中使用。

### 方式三：只在本机电脑用

```bash
python main.py
```

默认监听 `127.0.0.1:8765` 并自动打开浏览器，按 `Ctrl+C` 停止。

## 功能亮点

| 模块 | v0.5.0 能力 |
|---|---|
| 📱 **手机优先界面** | 底部六宫格导航、大按钮抽屉表单、搜索浮层、悬浮「+」新增、安装引导、深浅主题、安全区与刘海屏适配 |
| 🖼️ **食物图鉴** | 57 个食物分类分属 8 大类，**每个分类配一张一一对应的真实食材图片**（随应用离线缓存）；点图鉴卡片直接筛选该分类库存，或从速查页查看对应食材 |
| 📊 **可视化总览** | 冰箱健康度评分、在库数/库存估值/待处理/浪费率四张指标卡、保质期分布环形图、近 14 天消耗与浪费面积趋势图、今日推荐与最该先吃清单 |
| 🧺 **智能库存** | 卡片 / 表格双视图，**别名与拼音首字母搜索**（土豆/马铃薯/洋芋、西红柿/番茄、td/xhs/nn）；**未开封 / 开封后双保质期**，一键「开封」自动切换生效到期日；334 种食材保质期预设，输入名称自动带出天数、存放位置与细分类别；吃掉 / 丢弃支持部分数量与原因 |
| 🍳 **今天吃什么** | 26 道离线家常菜谱按「优先用掉临期食材 + 材料最齐」排序，显示匹配度、快吃提醒与缺料；**「做了这道菜」一键按比例扣减库存**，**「缺料加采购」一键进清单** |
| 🛒 **采购闭环** | 常备清单自动生成缺口，临期同类提醒别重复囤；手动加临时采购项；勾选后**「买入库」一键入库**并自动套用保质期 |
| 📈 **统计洞察** | 7 / 30 / 90 天切换，消耗与浪费金额趋势、最易浪费分类排行、库存价值分布、完整流水表 |
| 📖 **保质期速查** | 334 种常见食材的家庭存放参考，按 8 大类与细分类别筛选，搜索即查，点一下直接用来记账 |
| 💾 **双模式与备份** | 「手机本地 / 电脑服务」一键切换；IndexedDB 持久化 + 长期未备份提醒；带版本号与时间戳的 JSON 完整备份与合并恢复，双端互传数据；局域网配对码 + CSRF 防护；示例数据一键载入、清空数据、键盘快捷键（`N` / `/` / `1-7` / `Esc`） |

## 双端切换与数据互传

手机离线模式和电脑服务模式拥有**完全一致的算法与数据格式**，通过 JSON 备份即可互传：

1. 在电脑端「数据与备份 → 下载 JSON 备份」，把文件发到手机（微信/网盘/ AirDrop 均可）
2. 手机端「数据与备份 → 从备份恢复」，即可合并导入库存、常备清单与历史流水
3. 反向同理：手机下载备份，发回电脑导入

在「数据与备份」顶部可手动切换运行模式：连着电脑 Wi-Fi 时用「电脑服务模式」，出门在外切「手机本地模式」。

## 快速开始

需要 **Python 3.10+**（无需安装任何第三方包）：

```bash
python main.py                 # 启动本地 Web 应用并打开浏览器
python main.py --cli demo      # 命令行写入示例数据
python main.py --host 0.0.0.0  # 允许同一 Wi-Fi 的手机访问（自动生成配对码）
python main.py --port 9000 --no-browser --db my_kitchen.db
python main.py --gui           # 旧版 Tkinter 桌面窗口（需 Python 自带 tkinter）
```

数据库默认保存在 `~/.freshkeeper/freshkeeper.db`，可通过环境变量 `FRESHKEEPER_DB` 或 `--db` 指定其他位置。

## 界面导览

- **总览**：一眼看到冰箱健康度、几样要赶紧吃、钱花在哪、浪费是否变少
- **我的库存**：按到期时间从急到新鲜排列，点「编辑」修改；点「吃掉」或「丢弃」可输入部分用量
- **今天吃什么**：每道菜显示「100% 材料齐备 / 还缺什么」与做法；点「做了这道菜」自动扣减所用食材（**会自动跳过已过期食材**，不会让你误吃）
- **采购清单**：常备不足自动生成缺口；买回来点「买入库」，填下价格就完成入库
- **数据统计**：按 7 / 30 / 90 天看趋势与浪费排行，帮朋友圈里最会过日子的人省钱
- **食物图鉴**：57 个分类、8 个大类的图片速览，每张图片严格对应它自己的分类，点开即筛库存
- **保质期速查**：不确定牛奶能放几天、青菜怎么存？搜一下就有参考

## 命令行

所有核心功能同样支持命令行，与 Web 界面共用同一个数据库：

```bash
python main.py --cli add --name 牛奶 --qty 2 --unit 盒 --price 12   # 只填名字也能自动带出保质期
python main.py --cli add --name 鸡蛋 --qty 10 --unit 个 --expires 2027-01-15
python main.py --cli add --name 牛奶 --opened-days 3       # 记录开封后保质期
python main.py --cli open 1                               # 标记 #1 已开封并切换到期日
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

## 数据隐私

- **完全本地运行**：电脑服务默认只绑定 `127.0.0.1`，手机本地模式数据写入浏览器 IndexedDB；均不向任何外部服务器发请求，没有账号、遥测或云同步
- **页面离线**：HTML / CSS / JS / 图标 / Canvas 图表全部内置于本仓库，无 CDN、无外部字体；Service Worker 缓存应用外壳，断网仍可打开
- 电脑端数据库是普通 SQLite 文件，手机端可通过 JSON 备份随时导出、查看或彻底删除
- 若使用 `--host 0.0.0.0` 开放局域网访问，会自动生成 6 位配对码并要求手机首次连接时输入，同时校验跨站写请求与 Cookie 的 `SameSite=Strict`；请仅在家庭等可信网络中使用

## 开发与测试

```bash
python tools/export_web_data.py --check   # 校验 Python 预设/菜谱与前端 data.js 同步
python -m compileall -q .
python -m unittest discover -s tests -v   # Python 端测试（含 PWA 资源检查）
node --check freshkeeper/webui/app.js
node tests/webui_engine.test.js           # 手机离线引擎逻辑测试
```

图标可用 `python tools/make_icons.py` 重新生成，前端数据与 Service Worker 缓存清单可用 `python tools/export_web_data.py` 重新同步；分类图片与一一对应映射由 `freshkeeper/categories.py` 定义、`python tools/fetch_category_images.py` 生成（仅开发时需要联网）。GitHub Actions 在 Windows + Python 3.10 / 3.11 / 3.12 / 3.13 上执行全部检查，**95 项 Python 单元测试 + 10 项离线引擎测试**，零外部依赖。

### 分类图片来源与署名

分类体系参考《中国居民膳食指南（2022）》与中国营养学会「食物营养成分查询平台」。图片均为本地文件，随应用离线分发：

- 绝大多数分类使用 [TheMealDB](https://www.themealdb.com/) 的公开食材实拍图，按其 [服务条款](https://www.themealdb.com/terms_of_use.php) 保留来源署名；大类使用多张食材图拼合的专属组合图
- 「瓜果类」「其他」使用 [Twemoji](https://github.com/jdecked/twemoji) 开源矢量图（CC-BY-4.0，Twemoji Contributors）
- 详见 `freshkeeper/webui/categories/ATTRIBUTION.txt`；`tests/test_categories.py` 会校验每个分类与图片文件严格一一对应、无缺失无多余

## 参与贡献

欢迎提 Issue 或 PR，详见 [CONTRIBUTING.md](CONTRIBUTING.md)：可以补充菜谱与食材保质期预设、增加新的可视化图表、做多语言界面，或改进移动端交互。

## License

[MIT](LICENSE) © 2026 WT-11-22

---

<a id="english"></a>

## English

**FreshKeeper** is an offline, zero-dependency pantry & expiry tracker for families. v0.5.0 is **phone-first** and visual: installable as a PWA (Add to Home Screen) with a bottom tab bar, touch-friendly sheets, a full browser-side offline engine, and a 57-category food atlas where every category has its own matching locally bundled food image. It flags expiring items, suggests recipes that use them first, generates a shopping list from your staples, and visualizes food waste. Computer and phone share the same algorithms and can exchange data via JSON backup.

```bash
python main.py                # local Web app at http://127.0.0.1:8765
python main.py --host 0.0.0.0 # let phones on the same Wi-Fi share the SQLite data
python main.py --cli demo     # load sample data
python -m unittest discover -s tests -v
node tests/webui_engine.test.js
```

No network requests, no accounts, no third-party packages, no CDN. Licensed under MIT.
