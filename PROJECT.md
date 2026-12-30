# research-hub-studio（通用科研工作台）

- 状态：active
- 更新：2026-12-30
- 一句话：零学科绑定、离线优先的跨平台通用科研与学习工作台（Windows 原生桌面窗体 + macOS/Linux/Windows 浏览器模式，含待办日程 / 计划子任务 / 科研动态与收藏 / 白名单快搜 / 氛围主题与置顶迷你便签窗）。

## 目标（可验收）
- 首页三栏聚合：待处理 KPI + 今日待办 + 科研动态最新未读 + 通用计划进度与「下一步」。
- 待办与日程时间轴：支持自定义分类、优先级、截止时间、日程 / 待安排 / 已逾期三栏视图与桌面置顶迷你便签小窗。
- 通用计划树：支持任意项目 → 阶段里程碑 → 任务 → 子任务独立勾选与自动进度计算，可选只读挂载外部 `project-kit` 项目摘要。
- 通用论文路线（S0–S7）：零学科绑定 6 大学科 11 细分赛道交互工作流，支持零基础大白话起手、S0.5 找源与 L0–L3 回滚、一键写入 4 阶段/8 步真实研究计划树、5 关只读论文目录体检仪及收藏文献导出 `citations_registry.json` 引文核验表。
- 科研动态与文献收藏：支持自定义方向关键词、离线阅读进度与「上次看到」锚点、按需一键调用免费公开学术库（OpenAlex / arXiv / Crossref）增量去重、收藏笔记与导出 BibTeX / Markdown。
- 全站快搜（`Ctrl+K`）：跨待办、计划、文献收藏与用户登记的白名单本地目录极速检索。
- 柔和外观引擎：浅色 / 护眼深色 / 跟随系统 + 6 套低饱和氛围预设（冰川蓝、极光青、星云紫、晨曦暖、日落海、薄荷晴湾）。

## 目录地图
| 路径 | 作用 | 状态 |
| --- | --- | --- |
| `desktop_app.pyw` | 原生桌面主窗 + 置顶迷你便签窗启动器（`pywebview` + FastAPI 端口 `8766`） | 活跃 |
| `backend/` | FastAPI 后端模块与 SQLite 存储（单文件 ≤400 行） | 活跃 |
| `frontend/` | 零构建离线 Vue 3.5 前端与 6 套柔和氛围主题（零 CDN，单文件 ≤400 行） | 活跃 |
| `docs/writing_base/` | 跨学科通用科研写作底座、6 大学科风格卡与单刊蒸馏模板（入口见 [`docs/writing_base/README.md`](docs/writing_base/README.md)） | 活跃 |
| `scripts/check.py` | 跨平台一键确定性门控（`pytest` + ≤400 行 + 零 CDN + 零个人路径泄漏 + `node --check`）；`scripts/check.ps1` 自动委托调用 | 活跃 |
| `tests/` | 隔离临时库的自动化回归测试套件 | 活跃 |
| `data/` | 本地运行库 `hub.sqlite3`（已入 `.gitignore`） | 运行态 |

## 运行 / 验证
```bash
python -B run_hub.py --open-browser
python -B scripts/check.py
```
