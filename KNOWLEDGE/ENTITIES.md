# 实体账本 — research-hub-studio

- `desktop_app.pyw`：Windows 原生桌面双窗启动器（`pywebview` Edge WebView2 + 内嵌 FastAPI `127.0.0.1:8766` + `js_api.open_mini_note()` 置顶便签窗）。
- `backend/db_core.py`：单次建表迁移 SQLite 连接器（`data/hub.sqlite3`，WAL + 外键 + 5s busy_timeout）。
- `backend/tasks_routes.py` & `plans_routes.py`：待办/日历时间轴与计划→里程碑→任务→子任务叶子进度引擎。
- `backend/feed_routes.py`：默认离线文献库 + 按需 OpenAlex/arXiv 去重拉取 + 「上次看到」锚点。
- `backend/search_routes.py`：白名单目录 `Ctrl+K` 快搜（限深 4 层、限 600 文件、禁穿透符号链接）+ 外部 `project-kit` 项目只读摘要。
- `backend/prefs_routes.py`：今日首页聚合 + 6 套低饱和氛围与浅/深色偏好。
- `backend/workflow_routes.py`：通用论文路线（S0–S7）后端路由，提供 6 大学科 11 细分赛道元数据、S0.5 找源与 L0–L3 回滚策略、一键写入 4 阶段/8 步研究计划树、5 关只读论文目录体检仪及收藏文献导出 `citations_registry.json`。
- `frontend/views/WorkflowView.js`：通用论文路线（S0–S7）离线 Vue 3.5 前端交互工作流视图（零学科绑定、零外部 CDN）。
- `docs/writing_base/`：Lumen 跨学科通用科研写作三层知识底座，包含 Layer 1 通用母层（`00_通用全环节专家写作底座.md`）、Layer 2 6 大学科风格卡与稳定规则编号（`01`–`06`）、Layer 3 单刊蒸馏插件模板（`99_单刊蒸馏插件模板.md`）及按需挂载目录说明（`journals/README.md`）。
