# 版本变更记录（CHANGELOG）

## `v1.0.0` 增量更新（2026-12-30 · 落地跨学科通用全环节专家写作底座 + 6 学科风格蒸馏库 + `docs/` 净室门控）

- **三层隔离写作知识底座（`docs/writing_base/`，9 个文档，零跨项目污染、零外部 CDN）**：新建 `README.md`、`00_通用全环节专家写作底座.md`（4 条跨学科普适公理 + 按认识论匹配的反证义务 + 核心主张 7 列审计表 + 防 HARKing + 8 环节付费级专家判断动作）、6 大学科 11 细分赛道独立风格卡（`01_工科与物理实验` / `02_化学合成与表征` / `03_AI与计算系统`[B_ML+B_SYS三子类] / `04_生医与临床研究`[C_WET+C_RCT+C_OBS四子型] / `05_社科经管与系统综述`[D_QUANT+D_QUAL+D_REVIEW] / `06_纯理论与人文历史`[形式证明+人文史料]）与 `99_单刊蒸馏插件模板.md`（L1–L4 四级证据分级 + 逐篇取证台账 + `journals/<slug>__<article_type>.md` 三元组匹配 + 8 字段机检 Schema + 3 条验收用例）。
- **长期维护与净室门控加固（`scripts/check.ps1` + `PROJECT.md` + `KNOWLEDGE/INDEX.md`）**：`scripts/check.ps1` 第 3 项补扫 `docs/` 下 `.md/.html/.htm/.js/.css` 并扩展拦截 `cdnjs/tailwindcss/fonts.gstatic/esm.sh` 等主流 CDN 及跨项目私有词；`PROJECT.md` 与 `KNOWLEDGE/INDEX.md` 各增 1 行轻量入口链接；全套底座经 OpenAI Codex 多轮异构盲审清零全部 P0/P1（母层/模板/门控 `9.5/10 PASS`，6 学科卡全清零）。

## `v1.0.0` 增量更新（2026-12-30 · 接入通用从 0 到发表「论文路线」执行引擎）

- **后端执行桥（`backend/workflow_routes.py`，零跨项目耦合）**：新增 `GET /api/workflow/tracks`（11 细分赛道元数据）、`POST /api/workflow/bootstrap-plan`（一键写入 4 阶段/8 步/12 门控子任务至本地 SQLite `plans`/`milestones`/`tasks`）、`POST /api/workflow/inspect-dir`（严格只读调用全局 `universal_gate_check.py` 跑 5 关实时体检，内置软链接/联接/敏感目录拦截）与 `GET /api/workflow/export-citations`（从收藏文献一键导出 `citations_registry.json` v2.1，自动标出预印本且诚实默认 `quote_checked: false`）。
- **前端原生交互页（`WorkflowView.js` + `WorkflowGateInspector.js` + `workflow_roadmap.js` + `workflow_tracks.js`）**：左侧栏新增「论文路线」，含零基础大白话起步口令、6 大学科 11 细分赛道 W3C ARIA 键盘切换、S0.5 六场景找源与 L0–L3 回滚速查、S0–S7 可展开详卡与自动带入课题名的各步 AI 指令，新增 `tests/acceptance/test_universal_workflow_bridge.py` 回归测试并验证零学科词泄漏。

## `v1.0.0`（2026-12-29 · 正式版 `Lumen` 首个完整里程碑）

- **独立通用科研与学习桌面台**：原生 Windows `pywebview` 窗体 + 内嵌 FastAPI（端口 `8766`）+ SQLite + 离线 Vue 3.5，与力学工作台彻底物理隔离，全仓单文件严格 `<= 400` 行，零外部 CDN。
- **完整日常科研工作流**：首页三指标聚合、待办编辑/分类/优先级/截止提醒/每日每周每月重复续期、日程与逾期时间轴、研究计划→里程碑→任务→子任务叶子进度、按需离线/联网文献检索与精读笔记、本机文件安全挂载与 `Ctrl+K` 全局速搜。
- **旗舰视觉与数据安全**：6 套 WCAG AA 空气感流光毛玻璃配色 + 360° 光源转盘 + 置顶待办便签小窗；一键无损全量 JSON 备份与恢复前 SQLite WAL 热备快照；完整长期维护 Harness（`REVIEW.md` / `tests/acceptance/` / `scripts/check.ps1`），独立红队终审 9.8/10（0 P0 / 0 P1 / 0 Nit）。
