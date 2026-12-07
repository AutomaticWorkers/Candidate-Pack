export const COLORS = { pos: "#257de0", neg: "#dc3c3d", up: "#0b8a24" };
export const ZONE = { Scale: "#0aac23", Keep: "#b4b4b4", "Gather evidence": "#f2a600", Pause: "#dc3c3d" };
export const ZONES = ["Scale", "Keep", "Gather evidence", "Pause"];
export const CHANNELS = [
  { key: "mail", label: "Mail", color: "#257de0" },
  { key: "phone", label: "Phone", color: "#f47230" },
  { key: "web", label: "Web", color: "#00b894" },
  { key: "unknown", label: "Unknown", color: "#b4b4b4" },
];

function makeSid() {
  try { return crypto.randomUUID(); } catch { return Math.random().toString(36).slice(2) + Date.now().toString(36); }
}
export const SID = (() => {
  try {
    let v = localStorage.getItem("amdm.sid");
    if (!v) { v = makeSid(); localStorage.setItem("amdm.sid", v); }
    return v;
  } catch { return makeSid(); }
})();

async function req(path, { method = "GET", json, form } = {}) {
  const headers = { "X-Session": SID };
  let body;
  if (json !== undefined) { headers["Content-Type"] = "application/json"; body = JSON.stringify(json); }
  if (form) body = form;
  const r = await fetch(`api/${path}`, { method, headers, body });
  let data = {};
  try { data = await r.json(); } catch { /* empty body */ }
  if (!r.ok) throw new Error(data.error || data.detail || `${r.status} ${r.statusText}`);
  return data;
}

export const api = {
  meta: () => req("meta"),
  dashboard: (b) => req("dashboard", { method: "POST", json: b }),
  chat: (b) => req("chat", { method: "POST", json: b }),
  reset: () => req("chat/reset", { method: "POST", json: {} }),
  usage: () => req("usage"),
  job: (id) => req(`chat/${id}`),
  reload: (folder) => req("reload", { method: "POST", json: { folder } }),
  upload: (files) => {
    const fd = new FormData();
    [...files].forEach((f) => fd.append("files", f));
    return req("upload", { method: "POST", form: fd });
  },
};

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
export const mon = (m) => (m ? MONTHS[+m.split("-")[1] - 1] || m : "");
export const monY = (m) => (m ? `${mon(m)} ${m.slice(0, 4)}` : "");

const fmtCache = {};
const nf = (d) => (fmtCache[d] ??= new Intl.NumberFormat("en-US", { minimumFractionDigits: d, maximumFractionDigits: d }));
export const num = (v, d = 0) => (v == null || Number.isNaN(v) ? "–" : nf(d).format(v));
export const signed = (v, d = 0) => (v == null ? "–" : (v > 0 ? "+" : v < 0 ? "−" : "") + nf(d).format(Math.abs(v)));
export const short = (v, d = 0) => {
  if (v == null || Number.isNaN(v)) return "–";
  const a = Math.abs(v), s = v < 0 ? "−" : "";
  if (a >= 1e6) return `${s}${(a / 1e6).toFixed(2)}M`;
  if (a >= 1e4) return `${s}${Math.round(a / 1e3)}K`;
  if (a >= 1e3) return `${s}${(a / 1e3).toFixed(1)}K`;
  return s + a.toFixed(d);
};
export const sshort = (v, d = 0) => (v > 0 ? "+" : "") + short(v, d);
export const axisK = (v) => (Math.abs(v) >= 1e6 ? `${v / 1e6}M` : Math.abs(v) >= 1e3 ? `${v / 1e3}K` : `${v}`);

/** Round axis: 0-anchored domain and evenly stepped ticks (1, 2, 2.5, 5 × 10^n). */
export function niceScale(min, max, count = 4) {
  const lo = Math.min(0, min), hi = Math.max(0, max);
  const raw = (hi - lo) / count || 1;
  const mag = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((s) => s >= raw);
  const a = Math.floor(lo / step) * step, b = Math.ceil(hi / step) * step;
  const ticks = [];
  for (let t = a; t <= b + step / 2; t += step) ticks.push(+t.toFixed(10));
  return { domain: [a, b], ticks };
}
