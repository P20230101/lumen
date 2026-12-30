# 决策记录 — research-hub-studio

> 每条：日期 / 决策 / 原因 / 影响 / 复看条件。只追加，不改历史。

## 2026-12-29 — 独立物理仓库与端口/数据库/AppID 彻底隔离

- 决策：将通用科研工作台独立建设在独立仓库 `research-hub-studio/`，使用端口 `8766`、本地库 `data/hub.sqlite3` 与 `ResearchHub.Desktop.v1`，不与任何特定学科工作台共享代码、端口或数据库。
- 原因：防止通用日常功能（待办、日历、氛围配色、通用科研动态）污染专精学科工作台的科研门控与只读边界。
- 影响：`scripts/check.ps1` 硬拦截跨项目耦合与外部 CDN。
- 复看条件：新增桌面端跨项目同步需求时复核。

## 2026-12-29 — 离线优先 + 外部目录只读挂载 + 砍繁留精

- 决策：科研动态默认纯离线，仅在用户显式点击「按关键词联网查新」时请求免费公开接口（OpenAlex / arXiv），仅发关键词；本地目录搜索与外部 `project-kit` 项目挂载严格只读；视觉层保留 6 套低饱和 CSS 渐变氛围 + 护眼深色 + 置顶迷你便签窗，砍掉 360° 光源转盘、耗 GPU 流光动效与移动端/坚果云双端同步。
- 原因：保持单机桌面软件轻快、隐私可控、单文件 `<= 400` 行易维护。
- 影响：零外部付费依赖、零后台隐私外发风险。
- 复看条件：后续确有跨设备同步诉求时另立独立同步插件模块。

## 2026-12-29 — 采用 `/ui-ux-pro-max` 升级纯 CSS 氛围光影与 360° 光源转盘

- 决策：使用纯 CSS 自定义属性（`--atm-hue`/`--atm-sat`/`--atm-alpha`/`--light-x`/`--light-y`）+ 交互式 SVG 360° 光源方位转盘实现 `柔雾/极光/天光` 三形态光影与 6 套氛围预设，不引入 WebGL/Canvas 重型着色器；同步增设独立「文献收藏」页支持 Markdown/BibTeX 导出，并加固 Windows 目录联接与外链协议白名单。
- 原因：兼顾高颜值个性氛围与零耗电轻快体验，严格满足 WCAG AA 对比度、`prefers-reduced-motion` 与单文件 `<= 400` 行约束。
- 影响：更新 `prefs_routes.py`、`themes.css`、`AppearanceModal.js`、`HomeView.js`、`MiniNoteView.js`、新增 `CollectionsView.js`。
- 复看条件：后续新增桌面主题或低配机器性能反馈时复核。

## 2026-12-30 — 在 Lumen 落地通用「从 0 到发表」可执行引擎（严守零学科耦合与外部只读边界）

- 决策：将通用全学科 6 大赛道 11 细分代码论文路线（S0–S7）与实战闭环接入 Lumen（`backend/workflow_routes.py` + `WorkflowView.js` + `WorkflowGateInspector.js`），实现一键生成 Lumen 真实研究计划树、只读调用全局 `universal_gate_check.py` 跑 5 关体检、及从「文献收藏」一键导出 `citations_registry.json`。
- 原因：避免「论文路线」沦为静态电子海报，同时坚守 `VISION.md`：不跨项目 `import` 任何专精学科代码、绝不向外部挂载目录写入一字节（新建外部论文仓仅生成一键命令行供用户主动执行）。
- 影响：所有新增文件均严格 `<= 400` 行，受 `scripts/check.ps1` 与 `test_universal_workflow_bridge.py` 持续门控。
- 复看条件：全局通用门控脚本目录或 `citations_registry.json` schema 升级时同步复核。
