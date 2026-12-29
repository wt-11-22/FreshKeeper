# 参与贡献 FreshKeeper

谢谢你想让这个工具变得更好。FreshKeeper 的目标是**简单、离线、零依赖、全家人都能用**，所有贡献都围绕这四点。

## 开发环境

只需要 Python 3.10+，无需安装第三方包：

```bash
python -m compileall -q .
python -m unittest discover -s tests -v
```

提交前请确认 69 项测试全部通过；新增功能请一并补充单元测试，使用 `Storage(":memory:")` 避免污染本机数据库。

## 代码约定

- 核心逻辑放在 `freshkeeper/` 下并按职责分模块，`gui.py` 延迟导入 Tkinter，保证无 GUI 环境也能导入与测试
- 面向用户的输出使用中文，并兼容英文 Windows 的 cp1252 控制台（不要假设终端一定是 UTF-8）
- 不引入第三方依赖、不发起网络请求；所有数据留在用户本机
- 日期一律用 `datetime.date` 与 ISO 字符串 `YYYY-MM-DD` 互转

## 特别适合贡献的方向

1. **补充食材保质期预设**：编辑 `freshkeeper/presets.py` 的 `DATA`，并加一条对应测试
2. **补充家常菜谱**：编辑 `freshkeeper/recipes.py` 的 `RECIPES`
3. **改进桌面交互**：搜索筛选、批量操作、快捷键、无障碍优化
4. **统计可视化**：用纯 Tkinter Canvas 绘制简单的分类柱状图或趋势线
5. **翻译**：增加英文界面文案包

## 提交流程

1. 新建分支（如 `feat/preset-update`），不要直接改 `main`
2. 小步提交，提交信息用 `feat:` / `fix:` / `docs:` / `test:` / `chore:` 前缀
3. 提 PR 时说明改动动机、影响范围与测试方式；CI（Windows + Python 3.10~3.13）通过后才合并

## 报告问题

请用 Issue 模板提供：操作步骤、期望行为、实际行为、Python 版本与操作系统。如涉及隐私，请勿附上真实备份文件中的个人数据。
