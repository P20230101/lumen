<div align="center">

# Lumen (`v1.1.0`)

**零学科绑定、离线优先、开箱即用的个人科研与学习工作台 · 从 0 到发表论文工具链 · Agent 无头命令行**

<p>
  <a href="README.md">English</a> • <b>简体中文</b>
</p>

<p>
  <a href="https://github.com/P20230101/lumen/actions/workflows/ci-gate.yml"><img src="https://github.com/P20230101/lumen/actions/workflows/ci-gate.yml/badge.svg" alt="CI Gate"></a>
  <a href="https://github.com/P20230101/lumen/releases/latest"><img src="https://img.shields.io/github/v/release/P20230101/lumen?color=2563eb" alt="Latest Release"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-15803d" alt="License: MIT"></a>
  <img src="https://img.shields.io/badge/Python-3.10%2B-3776ab" alt="Python 3.10+">
  <a href="SECURITY.md"><img src="https://img.shields.io/badge/离线优先-零外部CDN-0d9488" alt="Offline First"></a>
</p>

</div>

**Lumen** 面向所有学科（工科物理、计算机/AI、生物医药、社科经管、化学材料、纯理论人文）的研究生、科研人员与独立开发者。所有数据只存在你电脑本地的一个 SQLite 文件里——**不需要注册账号、不上云、无遥测追踪、断网也能流畅用**。

---

## 30 秒下载安装与使用（小白免装 Python！）

| 你是什么用户 | 推荐方式 | 操作步骤（零门槛） |
| :--- | :--- | :--- |
| **不想折腾环境 / 科研小白**（Windows / macOS / Linux） | **[下载免安装绿色版（Releases）](https://github.com/P20230101/lumen/releases/latest)** | 下载对应系统的 `Lumen-v1.1.0-<系统>-portable` 压缩包 → 解压 → **双击 `Lumen.exe`**（Mac/Linux 运行 `./Lumen`）→ 浏览器自动打开！首页点一下 **「一键载入示例工作区」** 就能体验全部功能。 |
| **已有 Python，想看源码** | 一键启动脚本（自动建 `.venv`） | 下载源码或 `git clone` 后，Windows 双击 **`start_lumen.bat`**，Mac/Linux 运行 **`./start_lumen.sh`**，首次运行会自动建虚拟环境并装好依赖。 |
| **开发者 / 接入 AI Agent** | 标准 `pip` 安装 `lumen` 全局命令 | `pip install git+https://github.com/P20230101/lumen.git` → 运行 **`lumen serve --demo --demo-lang zh --open-browser`** 或 **`lumen --help`**。 |

> **提示（系统拦截弹窗说明）**：开源项目免费绿色版未购买商业代码签名证书。Windows 首次双击如提示“Windows 已保护你的电脑”，点「更多信息 → 仍要运行」即可；macOS 如提示未知开发者，在终端执行一次 `xattr -cr Lumen` 即可。所有绿色版均由 GitHub Actions 公开源码自动构建，可在 `SHA256SUMS.txt` 校验哈希。

---

## 界面预览

| 首页工作舱（KPI + 待办 + 动态 + 计划） | 通用 0→发表论文路线（6 大学科 / 11 赛道） | 待办清单与日历时间线 |
| :---: | :---: | :---: |
| ![Lumen Home](docs/screenshots/home.png) | ![Lumen Workflow](docs/screenshots/workflow.png) | ![Lumen Tasks](docs/screenshots/tasks.png) |

---

## 它能帮你解决什么实际问题？

1. **每天打开不再手忙脚乱（首页 + 待办日历 + 悬浮便签）**：按分类管待办、设提醒与 `每天/每周/每月` 自动循环、逾期预警，还可开置顶小便签（`/?mode=mini`）。
2. **大论文/长周期课题拆得清、推得动（研究计划树）**：`计划 → 里程碑 → 任务 → 子任务` 四级拆分，每勾一项自动算进度并提示“下一步该干嘛”。
3. **追踪文献不靠收费软件（科研动态 + 文献收藏）**：平时 100% 离线；点一下刷新才按关键词查免费开放库（OpenAlex / arXiv），自动按 DOI 去重、标出预印本、写精读笔记，一键导出 BibTeX / Markdown / JSON。
4. **全学科论文从 0 到投稿防翻车（论文路线 S0–S7 + 内置出版工具箱）**：
   - 覆盖 6 大学科 11 条赛道与跨学科写作风格卡（`docs/writing_base/`），一键把论文阶段变成可执行计划。
   - 内置 **DOI 引文防造假核验**（拒绝预印本混入正引）、**600 DPI 色盲友好科研出图与排版防重叠检查**、**唯一真值账本 `ledger.json` 数值对账**、以及 **LaTeX ↔ Word 同源同步导出**（装可选包 `requirements-publishing.txt` + Pandoc 即可启用）。
5. **本机文件夹安全快搜（`Ctrl+K`）与无损迁移**：只读搜索你主动挂载的本机资料目录（自动屏蔽 `.ssh`/系统目录/符号链接）；一键导出全量 JSON 备份，恢复前自动留存 SQLite 安全快照，不怕误删。
6. **同时适配人类与 AI Agent（`lumen` 无头命令行）**：支持 `--dry-run` 预演、`--json` 结构化输出和错误修复提示，你的 AI 助手可以直接调用 `lumen` 帮你建课题、跑论文体检、查文献真伪。

---

## 架构与本地隐私边界

```mermaid
flowchart LR
    UI["纯离线 Vue 3 网页（中 / EN）<br/>或独立桌面窗口"] -->|"仅本机回环 127.0.0.1 + CSRF 防护"| API["FastAPI 本地服务<br/>(LoopbackSecurityMiddleware)"]
    CLI["无头命令行 CLI<br/>lumen (--json / --dry-run)"] --> API
    API --> DB[("本地单文件数据库<br/>data/hub.sqlite3")]
    API --> MNT["只读挂载本地目录<br/>(禁系统目录与符号链接)"]
    CLI --> GATES["随仓出版质检工具箱<br/>(DOI核验 · 600DPI作图 · LaTeX↔Word)"]
    API -. "仅手动点刷新时请求" .-> OA["OpenAlex / arXiv 公开接口<br/>(禁重定向 · 限 2 MiB · 防 XXE)"]
```

---

## 本地安全、验证与开源协议

- **安全与隐私细节**：见 [SECURITY.md](SECURITY.md)（防 DNS 重绑定、防跨站 CSRF、防 SSRF 跳内网、单文件 `<= 400` 行整洁红线）。
- **本地一键全检**：`python -B scripts/check.py`（全套单测 + E2E + 安全测试 + 零外链零泄露扫描 + JS 语法校验）。
- **参与贡献 / 更新日志 / 许可**：见 [CONTRIBUTING.md](CONTRIBUTING.md) · [CHANGELOG.md](CHANGELOG.md) · [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) · [MIT 协议](LICENSE)。
