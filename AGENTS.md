<!-- project-kit: generated project agent entry -->
# 项目 Agent 规则 — research-hub-studio

作用域：仅本仓库根目录（`research-hub-studio` / Lumen）。本文件是项目层入口，与 [VISION.md](VISION.md) 配合生效；优先级为 `用户本轮指令 > 本文件与 VISION.md > 全局规范 > 外部插件`。

## 开工前（固定读序）

1. 本文件与 `VISION.md`
2. `PROJECT.md`（目标与边界）
3. `HANDOFF.md`（上一班状态）
4. `TASKS.md`（只取一个未阻塞任务）
5. `DECISIONS.md` 最近 5 条
6. `KNOWLEDGE/INDEX.md`（项目长期知识库，增量维护）

## 硬边界

- 只写本目录；跨目录挂载（如白名单文件搜索、外部 `project-kit` 项目进度）严格只读，绝不写回对方一字节。
- 不把项目事实写进全局记忆；不把其它学科工作台的业务耦合或路径硬编码进来。
- 全仓自研源码单文件严格 `<= 400` 行；零外部 CDN；不建 `backups/`；历史交 Git 兜底。

## 执行循环

1. `TASKS.md` 选中一项 → `in_progress`。
2. 小步修改，并运行下方「验证」命令。
3. 通过后：任务标 `done`；`CHANGELOG.md` 追加一行；较大改动由 Codex 异构盲审（`0 P0 / 0 P1` 放行）。
4. 新事实/新术语/踩坑：追加到 `KNOWLEDGE/ENTITIES.md`、`GLOSSARY.md`、`TIMELINE.md`、`CORRECTIONS.md`。
5. 会话结束：重写 `HANDOFF.md`（状态 / 本轮完成 / 验证 / 未决 / 下一步）。

## 验证

```bash
python -B scripts/check.py
```
Windows 下亦可运行 `powershell -ExecutionPolicy Bypass -File scripts\check.ps1`。

## 交接

格式与派发模板见 `.agents/workflows/long-term-maintenance.md`。
