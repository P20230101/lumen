# Security Policy

## Threat Model & Local-First Design

Lumen is a **single-user, offline-first personal workstation** that binds exclusively to loopback (`127.0.0.1` by default). It is **not** designed to be exposed directly to the public internet without a reverse proxy and authentication layer.

### Built-In Defense-in-Depth Controls
- **Anti-DNS-Rebinding**: Strict `Host` allowlist (`127.0.0.1`, `localhost`, `[::1]`).
- **Anti-CSRF on Loopback**: All mutating `/api/*` endpoints and `/api/backup/export` require `X-Lumen-Request: 1` plus loopback `Origin` and `Sec-Fetch-Site: same-origin | none`.
- **Hardened HTTP Headers**: `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, strict offline `Content-Security-Policy` (`frame-ancestors 'none'`).
- **Path & Symlink Isolation**: Local directory mounts and read-only paper inspection reject relative paths, OS root/system directories, credential dot-directories (`.ssh`, `.gnupg`, `.aws`, `.kube`, `.azure`, `.gcp`), and symlinks/junctions.
- **Safe Opt-In Literature Fetch**: Network calls only occur when the user explicitly clicks refresh, block HTTP redirects, cap upstream payloads at 2 MiB, reject XML DTD/ENTITY declarations, and strip private/loopback URLs.
- **Lossless SQLite Restore**: Enforces 20 MiB request ceiling, per-field caps, enum checks, `PRAGMA foreign_key_check`, and automatic online SQLite pre-restore snapshots.

## Reporting a Vulnerability

Please report security issues privately via GitHub Security Advisories (or open a minimal issue without exploit payloads requesting a private contact channel). Avoid posting active local exploits publicly before a patch is released.
