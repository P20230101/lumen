# 长期维护工作流 — research-hub-studio

每班目标：5 分钟内「接上上下文 → 完成一件小事 → 留干净交接」。

## 0. 进入（1 分钟）

- 读 `AGENTS.md` → `PROJECT.md` → `HANDOFF.md` → `TASKS.md` → `DECISIONS.md` 最近 5 条 → `KNOWLEDGE/INDEX.md`。
- `HANDOFF.md` 的更新时间超过 7 天：先核对现状，再信它。
- 发现文档与现状不一致：先改文档或记入 `DECISIONS.md`，再干活。

## 1. 取任务（30 秒）

- 只取 `TASKS.md` 里一项标 `in_progress`。
- 一项太大就拆成可验证的小步，写在 Next。
- 有阻塞就移到 Blocked，写清「等什么 / 谁能解」。

## 2. 执行

- 改前留备份或确认 Git 干净。
- 小步改，每步都能解释；跑项目自带验证命令。
- 失败：同根因最多重试 3 轮，仍失败就停下写 HANDOFF。

## 3. 收工（2 分钟）

- `TASKS.md`：完成项移到 Done 写日期。
- `CHANGELOG.md`：`YYYY-MM-DD | 类型 | 摘要 | 验证命令/结果`。
- `HANDOFF.md`：重写「状态 / 本轮完成 / 验证结果 / 未决 / 下一步」。
- 新事实 → `KNOWLEDGE/ENTITIES.md`；事件 → `TIMELINE.md`；术语 → `GLOSSARY.md`；踩坑 → `CORRECTIONS.md`。
- 知识库只追加带日期与来源的条目；历史事实不删，冲突保留双方并标「待裁决」。
- 有新取舍 → `DECISIONS.md`。

## 4. 派 subagent 的隔离模板

```
【全局规则】
（粘贴通用协作约束；不含任何项目私有事实或个人绝对路径）

【项目规则】
（粘贴 <项目>/.agents/project-agent.md；随后粘贴 HANDOFF.md 与本次 TASKS 片段）

【本次任务】
- 目标：
- 允许改的路径：
- 验收命令：
- 禁止：
```

全局段与项目段分开发送；一个 subagent 只带一个项目的 `project-agent.md`。返回结果由主 agent 合并并写回 `HANDOFF.md`。
