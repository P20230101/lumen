---
name: verify-lumen
description: Run Lumen (research-hub-studio) deterministic gates, E2E acceptance tests, offline browser visual verification, and REVIEW.md red-team checks before delivery.
---
# Verify Lumen (`research-hub-studio`)

1. **Deterministic Gate**: Run `python -B scripts/check.py` (or `scripts\check.ps1` on Windows) and confirm exit `0` (unit + `tests/acceptance/` + security suite, `<= 400` lines, zero CDN/coupling/local-path leaks, `node --check`).
2. **Offline Runtime Check**: Launch `python -B run_hub.py --data-dir <temp_dir>` on loopback, inspect Home, Task Edit modal, Plans edit/pause, Feed reading notes, Backup modal, Appearance 6-theme switcher, and `/?mode=mini` with `0` console errors, `0` failed requests, `0` external CDN requests, and `0` developer jargon terms.
3. **Desktop Native Check**: Launch `python desktop_app.pyw` cleanly in `< 3.5s` and confirm `data/hub.sqlite3` stays free of temporary test rows.
4. **Independent Review**: For Tier-1 backend/data/security changes, run a fresh-context or cross-model review against `REVIEW.md` (`0 P0 / 0 P1 = PASS`, `<= 5` Nits).
