export function normalizeBaseUrl(v) {
  v = (v || "").trim();
  if (!v) v = "http://127.0.0.1:5000";
  if (!/^https?:\/\//i.test(v)) v = "http://" + v;
  return v.replace(/\/+$/, "");
}

export function getBaseUrl() {
  const saved = localStorage.getItem("BASE_URL");
  return normalizeBaseUrl(saved || "http://127.0.0.1:5000");
}

export function setBaseUrl(v) {
  const norm = normalizeBaseUrl(v);
  localStorage.setItem("BASE_URL", norm);
  return norm;
}

export async function jsonFetch(path, options = {}) {
  const base = getBaseUrl();
  const url = new URL(path, base + "/").toString();

  const res = await fetch(url, options);

  // сервер иногда возвращает list для /history, но это всё равно JSON
  let data = null;
  try { data = await res.json(); } catch (_) {}

  if (!res.ok) {
    const msg =
      (data && (data.message || data.error)) ||
      `HTTP ${res.status}`;
    const err = new Error(msg);
    err.status = res.status;
    err.data = data;
    throw err;
  }

  return data;
}
