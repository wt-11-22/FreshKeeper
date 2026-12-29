## 改动说明

<!-- 简要说明做了什么、为什么做 -->

## 影响范围

- [ ] 核心逻辑（`freshkeeper/`）
- [ ] 桌面界面（`freshkeeper/gui.py`）
- [ ] 命令行（`freshkeeper/cli.py`）
- [ ] 文档 / 模板

## 自检清单

- [ ] `python -m compileall -q .` 通过
- [ ] `python -m unittest discover -s tests -v` 全部通过
- [ ] 新增行为已补充测试
- [ ] 未引入第三方依赖或网络请求
- [ ] 中英文输出在英文 Windows 终端（cp1252）下不会崩溃
