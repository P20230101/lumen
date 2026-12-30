# Contributing to Lumen

Thank you for your interest in improving **Lumen**! Every contribution should keep Lumen **offline-first, cross-platform, zero-discipline-coupling, and clean**.

## Quick Developer Setup

```bash
git clone https://github.com/P20230101/lumen.git
cd lumen
python -m venv .venv
# Windows: .venv\Scripts\activate  |  macOS/Linux: source .venv/bin/activate
pip install -e ".[dev,publishing]"

# Run the unified cross-platform verification gate
python -B scripts/check.py
```

## Repository Map

| Path | Responsibility |
| :--- | :--- |
| `backend/` | FastAPI loopback API, SQLite WAL storage, security middleware, demo seeder, workflow bridge |
| `frontend/` | Offline Vue 3 SPA (no bundler, no external CDN), `zh / en` i18n dictionary, views & modals |
| `scripts/paper_gates/` | Universal 0-to-publish tools (init, 5-gate check, DOI shield, 600 DPI figure kit, LaTeX↔Word sync) |
| `lumen_cli.py` / `run_hub.py` | Agent-first headless CLI (`lumen`) and cross-platform web launcher (`lumen-web`) |
| `packaging/lumen.spec` | PyInstaller `--onedir` spec for standalone portable Windows/macOS/Linux releases |
| `tests/` | Unit, E2E acceptance, security/SSRF/CSRF/rollback, and CLI/publishing integration tests |

## Mandatory Engineering Gates (Enforced by `scripts/check.py`)

1. **All Tests Must Pass (`0 skipped`)**: Add regression tests in `tests/` for every bug fix or new feature.
2. **Strict `<= 400`-Line File Ceiling**: Every `.py`, `.js`, `.css`, `.html`, and `.ps1` file must remain `<= 400` lines. Split into focused modules rather than growing monoliths.
3. **100% Offline-First**: Never introduce external CDN URLs (`unpkg`, `jsdelivr`, Google Fonts, etc.) or silent network calls.
4. **Loopback Security**: All mutating `/api/*` endpoints rely on `LoopbackSecurityMiddleware` (`X-Lumen-Request: 1` + loopback `Host`/`Origin`); never relax host/CSRF/symlink/SSRF guards.
5. **Bilingual UI (`zh / en`)**: Add new UI copy to both `zh` and `en` tables in `frontend/lib/i18n.js`.
6. **Zero Private Leaks**: Never commit `data/`, `.env`, SQLite files, personal paths, or lab/institution-specific terminology.

## Pull Request Process

1. Fork the repository and create a focused branch (`feat/...` or `fix/...`).
2. Run `python -B scripts/check.py` locally and confirm `exit 0`.
3. Open a PR using the repository PR template and wait for the Ubuntu + Windows CI Gate to turn green.
