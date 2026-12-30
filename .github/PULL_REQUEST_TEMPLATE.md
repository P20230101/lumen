## Summary
<!-- Briefly explain what this PR changes and why. -->

## Type of Change
- [ ] Bug fix (non-breaking)
- [ ] New feature (non-breaking)
- [ ] Documentation / i18n update
- [ ] CI / packaging / security hardening

## Engineering Checklist
- [ ] `python -B scripts/check.py` passes locally (`0 skipped`, all files `<= 400` lines, `0` external CDN / private leaks).
- [ ] New or changed UI strings are localized in `frontend/lib/i18n.js` (`zh` + `en`).
- [ ] Mutating endpoints keep loopback CSRF/Host protection (`X-Lumen-Request: 1`).
- [ ] No personal data, SQLite databases (`data/`), or machine-specific paths committed.
