<div align="center">

# Lumen (`v1.1.0`)

**Offline-First, Zero-Discipline-Coupling Personal Research Studio, 0-to-Publish LaTeX/Word Toolkit & Agent-First CLI**

<p>
  <b>English</b> • <a href="README_ZH.md">简体中文</a>
</p>

<p>
  <a href="https://github.com/P20230101/lumen/actions/workflows/ci-gate.yml"><img src="https://github.com/P20230101/lumen/actions/workflows/ci-gate.yml/badge.svg" alt="CI Gate"></a>
  <a href="https://github.com/P20230101/lumen/releases/latest"><img src="https://img.shields.io/github/v/release/P20230101/lumen?color=2563eb" alt="Latest Release"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-15803d" alt="License: MIT"></a>
  <img src="https://img.shields.io/badge/Python-3.10%2B-3776ab" alt="Python 3.10+">
  <a href="SECURITY.md"><img src="https://img.shields.io/badge/Offline--First-0%20External%20CDN-0d9488" alt="Offline First"></a>
</p>

</div>

**Lumen** is a local-first research cockpit built for graduate students, scientists, and independent researchers across **all disciplines** (Engineering, CS/ML, Biomedical, Social Sciences, Chemistry, Pure Theory). Everything runs on your own machine backed by a single SQLite file — **zero cloud account, zero telemetry, zero external CDN, and zero vendor lock-in**.

---

## Live Preview

| Home Dashboard (`首页`) | Universal 0-to-Publish Roadmap (`论文路线`) | Tasks & Calendar (`待办日程`) |
| :---: | :---: | :---: |
| ![Lumen Home](docs/screenshots/home.png) | ![Lumen Workflow](docs/screenshots/workflow.png) | ![Lumen Tasks](docs/screenshots/tasks.png) |

---

## Download & Run in 30 Seconds

Choose the path that fits your setup — **non-programmers do NOT need to install Python**:

| Who You Are | Recommended Way | What to Do |
| :--- | :--- | :--- |
| **Non-Coder / Fastest Tryout** (Windows, macOS, Linux) | **[Portable Release Bundle](https://github.com/P20230101/lumen/releases/latest)** *(Zero Python required)* | Download `Lumen-v1.1.0-<os>-portable`, unzip, and double-click **`Lumen.exe`** (or run `./Lumen`). Your browser opens automatically with a **1-click "Load Sample Workspace"** banner. |
| **Source Clone + Auto-Venv** | Double-click launcher (`start_lumen.bat` / `./start_lumen.sh`) | Clone repo and double-click **`start_lumen.bat`** (Windows) or run **`./start_lumen.sh`** (macOS/Linux). Automatically creates `.venv` and installs core deps on first run. |
| **Developers & AI Agents (`pip`)** | Standard `pyproject.toml` package (`lumen` CLI) | `pip install git+https://github.com/P20230101/lumen.git` → run **`lumen serve --demo --open-browser`** (isolated sample sandbox) or **`lumen status --json`**. |

### Quick Demo Mode (Isolated Sandbox — Never Touches Your Real Data)

```bash
git clone https://github.com/P20230101/lumen.git
cd lumen
pip install -e .

# Launch with pre-populated sample tasks, research plans & open-access papers
lumen serve --demo --open-browser          # English sample data
lumen serve --demo --demo-lang zh --open-browser  # Chinese sample data
```

- **Optional extras** (install only if needed):
  - Native desktop window & always-on-top mini sticky note: `pip install -r requirements-desktop.txt` → `python desktop_app.pyw`
  - LaTeX → Word `.docx` sync & figure layout check: `pip install -r requirements-publishing.txt` (plus [Pandoc](https://pandoc.org/installing.html) for `.tex → .docx`)

---

## Architecture & Local-First Security Boundary

```mermaid
flowchart LR
    UI["Offline Vue 3 Web UI (zh / en)<br/>or Native Desktop Window"] -->|"127.0.0.1 / [::1] + X-Lumen-Request CSRF Guard"| API["FastAPI Local Server<br/>(LoopbackSecurityMiddleware)"]
    CLI["Agent-First Headless CLI<br/>lumen / lumen_cli.py (--json, --dry-run)"] --> API
    API --> DB[("Local SQLite WAL<br/>data/hub.sqlite3")]
    API --> MNT["Read-Only Folder Mounts<br/>(Symlink & System-Dir Blocked)"]
    CLI --> GATES["Bundled Publishing Toolkit<br/>(DOI Shield · 600 DPI Fig Kit · LaTeX↔Word)"]
    API -. "Opt-In Only (On Click)" .-> OA["OpenAlex / arXiv API<br/>(No Redirects · 2 MiB Cap · No DTD)"]
```

---

## What Lumen Does (Core vs. Optional Extras)

| Module | Works Out of the Box (Core Only) | Optional Extras | Real-World Outcome |
| :--- | :---: | :--- | :--- |
| **Daily Cockpit, Tasks & Calendar** | ✅ 100% | `pywebview` for always-on-top sticky note | Recurring tasks (`daily/weekly/monthly`), priorities, overdue/scheduled calendar, offline `zh / en` switch. |
| **Research Plans & Milestones** | ✅ 100% | — | `Plan → Milestone → Task → Subtask` tree with automatic leaf-level progress & next-step button. |
| **Literature Feed & Saved Library** | ✅ 100% | Internet only when clicking Refresh | Opt-in OpenAlex / arXiv keyword tracking, DOI dedup, reading notes, preprint flagging, BibTeX / Markdown / JSON export. |
| **Global Search (`Ctrl+K`) & Mounts** | ✅ 100% | — | Read-only search across tasks, plans, papers, and whitelisted local folders (blocks `.ssh`, OS roots, symlinks). |
| **0-to-Publish Roadmap (`S0–S7`)** | ✅ 100% | — | 6 disciplines / 11 sub-tracks, 1-click plan bootstrap, 5-gate local paper directory X-Ray, writing style cards. |
| **Citation Shield & Figure Audit** | ✅ 100% | `matplotlib`/`numpy` for layout overlap check | Crossref DOI verification, preprint rejection, 600 DPI PNG + Okabe-Ito palette + SHA-256 `ledger.json` binding. |
| **LaTeX ↔ Word Dual-Format Sync** | CLI bundled | `python-docx` + `pandoc` | Generates publication-styled `.docx` from `.tex` and verifies numerical/citation/figure parity against `ledger.json`. |
| **Lossless Backup & Undo** | ✅ 100% | — | Full JSON export/import with 20 MiB cap, enum/FK validation, atomic rollback, and pre-restore SQLite snapshots. |

---

## Agent-First Headless CLI (`lumen`)

Every workflow is also scriptable for AI coding agents and terminal power users with `--dry-run`, `--json`, structured error codes (`code` + `fix_hint`), and automatic snapshot undo:

```bash
# Check studio status and bundled publishing tools
lumen status --json

# Seed sample workspace or manage tasks headlessly
lumen demo seed --lang en --json
lumen tasks add --title "Verify Table 1 against ledger.json" --priority high --repeat weekly --json

# Universal 0-to-publish paper scaffolding & deterministic gates
lumen paper init --dir ./my-paper --track A1 --title "My Study" --json
lumen paper check --dir ./my-paper --gate gate1 --json
lumen paper cite-audit --bib ./my-paper/references.bib --json
lumen paper fig-audit --png ./my-paper/figures/fig01.png --ledger ./my-paper/ledger.json --write-sidecar --json
lumen paper sync-check --ledger ./my-paper/ledger.json --doc ./my-paper/manuscript/main.md --json
lumen paper publish-docx --tex ./my-paper/manuscript/main.tex --out ./my-paper/manuscript/paper.docx --lang en --json
```

---

## Security & Verification Gates

Lumen enforces strict defense-in-depth (details in [SECURITY.md](SECURITY.md)) and runs one deterministic gate across Windows, macOS, Linux, and GitHub Actions:

```bash
python -B scripts/check.py
```

- **CI Gate** ([`.github/workflows/ci-gate.yml`](.github/workflows/ci-gate.yml)): Runs unit, E2E, security/SSRF/symlink/rollback tests, `<= 400`-line file cap, zero-CDN/zero-leak checks, and JS syntax checks on Ubuntu + Windows.
- **Portable & Canary Release** ([`.github/workflows/canary-release.yml`](.github/workflows/canary-release.yml)): Tag `v1.1.0-beta.1` (Canary) or `v1.1.0` (Stable) to automatically verify gates, compile & smoke-test Windows/macOS/Linux portable binaries, and publish with `SHA256SUMS.txt` + `provenance.json`.
- **Maintainer-Gated On-Call Bot** ([`.github/workflows/issue-oncall-bot.yml`](.github/workflows/issue-oncall-bot.yml)): Runs only when a maintainer adds the `auto-fix` label, reproduces with `pytest`, and uploads a reproducible patch artifact for manual review (never auto-merges).

---

## Contributing, Code of Conduct & License

Contributions are welcome! Read [CONTRIBUTING.md](CONTRIBUTING.md), [CHANGELOG.md](CHANGELOG.md), and [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).  
Licensed under the **MIT License** ([LICENSE](LICENSE)).
