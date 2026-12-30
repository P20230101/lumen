/* Research Hub Studio — Zero-dependency HTTP & Clipboard helpers */
async function _err(res) {
  try {
    const d = await res.json();
    if (d?.detail) return String(d.detail);
  } catch (_) {}
  return `请求失败 (HTTP ${res.status})`;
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
  urgent: { label: "紧急", cls: "pill-danger" },
  high: { label: "高", cls: "pill-warn" },
  normal: { label: "普通", cls: "pill-info" },
  low: { label: "低", cls: "" },
};

export function prioLabel(p) { return (PRIO_MAP[p] || PRIO_MAP.normal).label; }
export function prioClass(p) { return (PRIO_MAP[p] || PRIO_MAP.normal).cls; }
