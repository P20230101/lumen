# Code & Design Review Gate — Lumen (`research-hub-studio`)

## Pass Criteria (Zero-Mistake Gate)
- **PASS**: `0 P0` and `0 P1`.
- **BLOCKED**: Any `P0` or `P1` finding requires fix + re-verification before merge/delivery.
- **Nit Cap**: Report at most **5 Nits** (prevents infinite review churn).
- **Evidence Rule**: Every `P0` / `P1` finding MUST cite exact `file:line` and a concrete failure scenario or reproducer.

## Severity Definitions
- **P0 (Blocker)**: Data loss/corruption, broken SQLite migration, path traversal / symlink / junction escape, XSS (`v-html` / unsanitized `href`), unhandled crash on core flow, cross-project contamination, external CDN leak, or failing `scripts/check.py`.
- **P1 (Must Fix)**: Missing error handling on async mutations, stale cache-busting query drift, broken accessibility (focus/keyboard/WCAG AA contrast < 4.5:1), visible developer/geek jargon leaking into human UI, or `> 400` line ceiling breach.
- **Nit (Optional)**: Minor style or non-blocking readability polish (`<= 5` total).

## Risk Tiers
- **Tier 1 (High Risk — Mandatory Fresh-Context / Cross-Model Red-Team Audit)**: `backend/security.py`, `backend/db_core.py`, `backend/backup_routes.py`, `backend/search_routes.py`, `backend/feed_routes.py`, `backend/workflow_routes.py`, `desktop_app.pyw`, `scripts/check.py`, `tests/`.
- **Tier 2 (Standard Risk — Gate + Visual Check)**: Frontend views/components/CSS, copy adjustments, archive updates (`HANDOFF.md` / `CHANGELOG.md`).
