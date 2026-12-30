# Lumen (`v1.0.0`)

**Offline-First, Zero-Discipline-Coupling Personal Research & Learning Studio**  
**零学科绑定、离线优先、跨平台的个人科研与学习工作台**

[![CI Gate](https://github.com/P20230101/lumen/actions/workflows/ci-gate.yml/badge.svg)](https://github.com/P20230101/lumen/actions/workflows/ci-gate.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-15803d)](LICENSE)
[![Offline First](https://img.shields.io/badge/Offline--First-0%20External%20CDN-0d9488)](SECURITY.md)
[![Code Hygiene](https://img.shields.io/badge/Max%20File%20Size-%E2%89%A4400%20Lines-6d28d9)](CONTRIBUTING.md)

Lumen combines daily task & calendar scheduling, hierarchical research plan tracking, opt-in open-access literature discovery (OpenAlex / arXiv), a universal 6-discipline **0-to-Publish** paper workflow engine, and read-only local folder search — all backed by a single local SQLite database with **zero telemetry, zero cloud lock-in, and zero external CDN dependencies**.

---

## Live Preview

| Home Dashboard (`首页`) | Universal 0-to-Publish Roadmap (`论文路线`) | Tasks & Calendar (`待办日程`) |
| :---: | :---: | :---: |
| ![Lumen Home](docs/screenshots/home.png) | ![Lumen Workflow](docs/screenshots/workflow.png) | ![Lumen Tasks](docs/screenshots/tasks.png) |

---

## Quick Start (3 Steps · Windows / macOS / Linux)

> **Requirements**: Python 3.10+ (works in any modern browser on Windows, macOS, and Linux; optional native desktop window via `pywebview`).

```bash
# 1. Clone the repository
git clone https://github.com/P20230101/lumen.git
cd lumen

# 2. Install core dependencies (optional: add `-r requirements-publishing.txt` for LaTeX->Word sync & figure plotting)
python -m pip install -r requirements.txt

# 3. Launch Lumen (automatically opens in your default browser)
python -B run_hub.py --open-browser
```

- **Native Desktop Mode (with always-on-top mini sticky note)**:
  ```bash
  python desktop_app.pyw          # Main desktop window
  python desktop_app.pyw --mini   # Floating mini task note
  ```
- **Custom Storage / Port (great for multiple profiles or clean demos)**:
  ```bash
  python -B run_hub.py --port 8766 --data-dir ./my_lumen_data --open-browser
  ```
  Supported environment variables: `LUMEN_HOST`, `LUMEN_PORT`, `LUMEN_DATA_DIR`, `LUMEN_DB_PATH`, `LUMEN_GATE_SCRIPTS_DIR`.

---

## Core Capabilities

- **Home Aggregation (`首页`)**: Daily KPIs, collapsible category tasks, active research plans with automatic "next actionable step", and latest saved research feed.
- **Tasks, Repeating Rules & Calendar (`待办与日程`)**: Priority, reminders, `daily / weekly / monthly` auto-spawning recurrence, overdue/scheduled/unscheduled timeline, plus floating sticky note mode (`/?mode=mini`).
- **Research Plans & Milestones (`研究计划`)**: `Plan → Milestone → Task → Subtask` tree with automatic leaf-level progress calculation.
- **Universal 0-to-Publish Paper Engine (`论文路线`, S0–S7) & Bundled Publishing Toolkit (`scripts/paper_gates/`)**:
  - Covers **6 major disciplines / 11 sub-tracks** (Physical & Engineering, CS/ML & Systems, Biomedical Wet/RCT/Observational, Social/Humanities Quantitative/Qualitative/Systematic Review, Pure Theory) plus cross-discipline writing guides in [`docs/writing_base/`](docs/writing_base/README.md).
  - **Citation Verification Shield (`cite_index_shield.py`)**: Crossref DOI audit, preprint rejection in formal bibliographies, and one-click `citations_registry.json` export.
  - **Universal Publication Figure Kit & Audit (`universal_figure_kit.py`, `check_figure_layout.py`, `check_figure_ref_setdiff.py`)**: Okabe-Ito colorblind-safe palette, real journal widths (`85 mm` / `175 mm`), 600 DPI PNG audit + SHA-256 `ledger.json` sidecar binding, layout/clipping check, and bidirectional figure-reference verification.
  - **LaTeX ↔ Word Dual-Format Sync (`tex_to_synced_docx.py`, `docx_pub_style.py`, `check_manuscript_consistency.py`)**: Generates publication-styled Word `.docx` directly from the same `.tex` source and deterministically checks numerical, equation-numbering, citation, figure, and table parity against `ledger.json` *(note: guarantees 100% content/data/numbering parity from one single source; native TeX vs. Word pagination naturally follows each engine)*.
- **Agent-First Headless CLI (`lumen_cli.py`)**: Deterministic CLI designed for both humans and autonomous AI agents — native `--dry-run`, `--json` machine-readable output with structured `code`/`fix_hint` errors, idempotent commands, and instant snapshot undo (`python -B lumen_cli.py --help`).
- **Opt-In Literature Feed & Collections (`科研动态与文献收藏`)**: 100% offline by default; sends only your topic keywords to free public APIs (OpenAlex / arXiv) when you click refresh, with DOI deduplication, reading notes, and Markdown / BibTeX export.
- **Global Quick Search (`Ctrl+K`) & Read-Only Folder Mounts**: Instant search across tasks, plans, papers, and whitelisted local directories without ever modifying local files.
- **Atmosphere Theme Engine & Offline Bilingual UI (`中 / EN`)**: One-click offline `zh / en` interface toggle, 6 WCAG-AA luminous themes (`Glacier / Aurora / Nebula / Dawn / Sunset / Mint`), light/dark/system modes, and 360° pure-CSS ambient lighting.

---

## Security & Local-First Guarantees

Lumen is engineered for strict local privacy and defense-in-depth (details in [SECURITY.md](SECURITY.md)):
- **Anti-DNS-Rebinding**: Strict loopback `Host` allowlist (`127.0.0.1`, `localhost`, `[::1]`).
- **Anti-CSRF on Loopback**: All mutating `/api/*` endpoints and `/api/backup/export` enforce `X-Lumen-Request: 1`, loopback `Origin`, and `Sec-Fetch-Site: same-origin | none`.
- **Hardened Headers**: `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, and offline `Content-Security-Policy` (`frame-ancestors 'none'`).
- **Filesystem & SSRF Guards**: Blocks relative paths, OS root/system dirs, credential dot-dirs (`.ssh`, `.gnupg`, `.aws`, `.kube`), symlinks/junctions, HTTP redirects, XML DTD/ENTITY payloads, and >2 MiB upstream responses.
- **Lossless Backup & Atomic Rollback**: Full JSON export/import with 20 MiB cap, enum & foreign-key validation, and automatic online SQLite pre-restore snapshots.

---

## Verification & Quality Gates

Lumen enforces a single cross-platform deterministic verification suite across Windows, macOS, Linux, and GitHub Actions CI:

```bash
python -B scripts/check.py
```

Checks enforced on every commit:
1. Full unit, E2E acceptance, and security/SSRF/symlink/rollback `pytest` suite (`0 skipped`).
2. Strict `<= 400`-line ceiling on every source, test, and script file.
3. Zero external CDN URLs, zero personal path leaks, and zero cross-project coupling.
4. Frontend ES-module syntax check (`node --check`) across all JS modules.

### Automated GitHub Release & Maintenance Workflows
- **CI Gate** ([`.github/workflows/ci-gate.yml`](.github/workflows/ci-gate.yml)): Runs `scripts/check.py` on Ubuntu + Windows on every push/PR and weekly Sunday sweep.
- **Canary & Stable Release** ([`.github/workflows/canary-release.yml`](.github/workflows/canary-release.yml)): Tag `v1.0.0-beta.1` for Canary Pre-release or `v1.0.0` for Stable release — automatically verifies tests and publishes ZIP + `SHA256SUMS.txt` + `provenance.json`.
- **Maintainer-Gated On-Call Bot** ([`.github/workflows/issue-oncall-bot.yml`](.github/workflows/issue-oncall-bot.yml)): Runs only when a maintainer applies the `auto-fix` label, reproduces with `pytest`, and opens a Draft PR (never auto-merges).

---

## Contributing & License

Contributions are welcome! See [CONTRIBUTING.md](CONTRIBUTING.md) for engineering rules and [LICENSE](LICENSE) (MIT).
