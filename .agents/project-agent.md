# 项目 Agent 上下文 — research-hub-studio

- 项目根：当前仓库根目录（`research-hub-studio`）
- 生成日期：2026-12-29 10:45

## 只在本目录内工作

允许写入：当前仓库根目录。跨目录只读需在输出里标明来源。

## 读取顺序

`AGENTS.md` → `PROJECT.md` → `HANDOFF.md` → `TASKS.md` → `DECISIONS.md`（最近 5 条）→ `KNOWLEDGE/INDEX.md`。

> 先查 `KNOWLEDGE/` 再动手；知识库里没有的事实不要编，写「未查证」。

## 任务约束

- 只做一个 `TASKS.md` 里的任务；开工标 `in_progress`。
- 不做任务外的顺手重构；不引入其它项目的文件。
- 改动后运行 `AGENTS.md` 里写的验证命令，并原样贴回结果。

## 返回格式

```
状态：done / blocked / partial
改动：<文件列表，每行一个>
验证：<命令 + 结果>
未决：<无 / 具体阻塞>
下一步：<最多 3 条>
```
