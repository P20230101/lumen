/* Lumen v1.1.0 — Zero-dependency HTTP & Localized Priority helpers */
import { t } from "./i18n.js?v=1.1.0";

async function _err(res) {
  try {
    const d = await res.json();
    if (d?.detail) return String(d.detail);
  } catch (_) {}
  return `Request failed (HTTP ${res.status})`;
}

const _BASE_HEADERS = { "X-Lumen-Request": "1" };

export async function apiGet(url) {
  const res = await fetch(url, { cache: "no-store", headers: _BASE_HEADERS });
  if (!res.ok) throw new Error(await _err(res));
  return res.json();
}

export async function apiPost(url, body = {}) {
  const res = await fetch(url, {
    method: "POST",
    headers: { ..._BASE_HEADERS, "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) throw new Error(await _err(res));
  return res.json();
}

export async function apiPatch(url, body = {}) {
  const res = await fetch(url, {
    method: "PATCH",
    headers: { ..._BASE_HEADERS, "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) throw new Error(await _err(res));
  return res.json();
}

export async function apiDelete(url) {
  const res = await fetch(url, { method: "DELETE", headers: _BASE_HEADERS });
  if (!res.ok) throw new Error(await _err(res));
  return res.json();
}

export const PRIO_MAP = {
  urgent: { key: "prio_urgent", cls: "pill-danger" },
  high: { key: "prio_high", cls: "pill-warn" },
  normal: { key: "prio_normal", cls: "pill-info" },
  low: { key: "prio_low", cls: "" },
};

export function prioLabel(p) { return t((PRIO_MAP[p] || PRIO_MAP.normal).key); }
export function prioClass(p) { return (PRIO_MAP[p] || PRIO_MAP.normal).cls; }
