# Changelog

All notable changes to **Lumen** are documented in this file following [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and [Semantic Versioning](https://semver.org/).

## [1.1.0] - 2026-12-30

### Added
- **Zero-Python Portable Releases (Windows / macOS / Linux)**: Added PyInstaller `--onedir` spec (`packaging/lumen.spec`), frozen-mode path isolation (`backend/config.py`), `--smoke-test` binary self-check (`run_hub.py`), and a 3-OS GitHub Actions release matrix publishing `Lumen-<tag>-<os>-portable` bundles with `SHA256SUMS.txt` and `provenance.json`.
- **Standard Python Packaging (`pyproject.toml`)**: Installable via `pip install -e .` or `pip install git+https://github.com/P20230101/lumen.git` with `lumen` and `lumen-web` console entry points and split optional extras (`desktop`, `publishing`, `dev`).
- **One-Click Demo Mode**: Added idempotent bilingual sample seeder (`backend/demo_seed.py`, `POST /api/demo/seed`, `run_hub.py --demo`, `lumen demo seed`, and an empty-state banner on Home) so new users see a populated workspace in 10 seconds without touching real data.
- **Auto-Venv Launchers**: Upgraded `start_lumen.bat` and added macOS/Linux `start_lumen.sh` with automatic `.venv` bootstrap; removed legacy Chinese-named duplicate `.bat`.
- **GitHub Community Health & Bilingual Docs**: Added `README_ZH.md`, Mermaid architecture diagram, `CODE_OF_CONDUCT.md`, structured YAML Issue Templates, PR Template, and `.github/dependabot.yml`.
- **CLI Subcommands**: Added `lumen serve`, `lumen demo seed`, `lumen paper fig-layout`, and `lumen paper fig-refs`.

### Changed
- Moved optional `pywebview>=5.0` out of core `requirements.txt` into `requirements-desktop.txt` so headless/browser users install cleanly on every OS.
- Expanded offline `zh / en` localization across Home, Tasks & Calendar, Quick Search, Backup, Task Edit, and Appearance modals, plus priority/repeat/category display labels.
- Upgraded UX safety: added confirmation prompts before destructive deletes, interactive task checkboxes in Calendar view, empty-state & copy-path buttons in Quick Search, and upstream warning toasts in Research Feed.

### Fixed
- Fixed `lumen_cli.py paper check` (`check --stage` args), `paper sync-check` (`--manuscript` flag), `paper publish-docx` (Pandoc pre-flight check + `--lang` forwarding), `backup restore` (`HTTPException` JSON error handling), and `tasks add/done` (delegated to `tasks_routes` for recurrence spawning & subtask sync).
- Fixed `WorkflowGateInspector.js` copyable CLI paths (`manuscript/main.md`) and frozen-mode Python lookup in `backend/workflow_routes.py`.

## [1.0.1] - 2026-12-30

### Fixed
- Accepted single-character POSIX root `/` in `MountCreateReq` validation so Linux/macOS mount rejection returns HTTP 400 consistently.
- Tested OS-native sensitive system paths (`C:\Program Files (x86)` on Windows, `/etc` on POSIX) so Ubuntu + Windows CI matrix passes cleanly.

## [1.0.0] - 2026-12-30

### Added
- Initial public release of **Lumen**: offline-first FastAPI + SQLite + Vue 3 research studio, 6-discipline 0-to-publish roadmap, bundled `scripts/paper_gates/` publishing toolkit, headless `lumen_cli.py`, loopback CSRF/Host/SSRF/symlink security middleware, and Ubuntu + Windows CI gates.
