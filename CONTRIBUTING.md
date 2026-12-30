# Contributing to Lumen

Thank you for helping keep Lumen clean, universal, offline-first, and easy to maintain.

## Engineering Rules (Enforced by CI)
1. **Strict `<= 400` lines per source file** across `backend/`, `frontend/`, `tests/`, and `scripts/`.
2. **Zero external CDN / remote frontend assets**: All JS/CSS/fonts must run 100% offline.
3. **Zero discipline or personal path coupling**: Keep Lumen universal across all research fields and operating systems (Windows / macOS / Linux).
4. **Fail-Closed verification**: Every bug fix or security hardening should include a failing regression test first.

## Running Verification Locally

```bash
# Cross-platform single-command verification gate (Windows / macOS / Linux)
python -B scripts/check.py
```

On Windows PowerShell, `scripts/check.ps1` delegates to the same cross-platform checks.

## Release Channels
- Tags matching `v*.*.*-beta.*` or `v*.*.*-rc.*` publish to the **Canary Pre-release** channel with SHA-256 provenance.
- Tags matching `v*.*.*` publish to the **Stable** channel only after all deterministic CI gates pass.
