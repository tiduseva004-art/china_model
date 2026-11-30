// Compact: 带进位修正(999,600 → "1.0M" 而非 "1000K")
export function compact(n) {
  if (n == null || Number.isNaN(n)) return "–";
  const a = Math.abs(n);
  if (a >= 1e12) return (n / 1e12).toFixed(a >= 1e13 ? 1 : 2) + "T";
  if (a >= 1e9) return (n / 1e9).toFixed(a >= 1e11 ? 0 : 1) + "B";
  if (a >= 1e6) return (n / 1e6).toFixed(a >= 1e8 ? 0 : 1) + "M";
  if (a >= 1e3) return (n / 1e3).toFixed(a >= 1e5 ? 0 : 1).replace(/\.0$/, "") + "K";
  return String(Math.round(n));
}
// 进位修正:当 compact 输出以 1000 开头时升到下一个单位("1000K"→"1.0M")
function _rollover(s, n) {
  const m = /^-?1000(?:\.0+)?([KMBT])$/.exec(s);
  if (!m) return s;
  const UNITS = ["K", "M", "B", "T"];
  const idx = UNITS.indexOf(m[1]);
  const next = UNITS[idx + 1] || m[1] + "×2";
  const factor = Math.pow(1000, idx + 2) / Math.pow(1000, idx + 1);
  return (n > 0 ? "" : "−") + (Math.abs(n) / Math.pow(1000, idx + 2)).toFixed(1) + next;
}
export const compactR = (n) => _rollover(compact(n), n);

// 美元 → 人民币：中文模式下按 window.__GDP_FX（main.js 从 nation.json 读取）折算显示。
// 英文模式保持美元。汇率口径见 nation.json gdp_fx 与年鉴“产出”页注记。
export function money(n) {
  if (n == null || Number.isNaN(n)) return "–";
  if (document.documentElement.lang === "zh-CN") {
    const v = n * (window.__GDP_FX || 7.1429);
    const a = Math.abs(v);
    if (a >= 1e12) return `¥${(v / 1e12).toFixed(2)} 万亿`;
    if (a >= 1e10) return `¥${(v / 1e8).toFixed(0)} 亿`;
    if (a >= 1e8) return `¥${(v / 1e8).toFixed(1)} 亿`;
    if (a >= 1e4) return `¥${(v / 1e4).toFixed(1)} 万`;
    return `¥${Math.round(v)}`;
  }
  return "$" + compact(n);
}
export const dollars = (n) => {
  if (n == null) return "–";
  if (document.documentElement.lang === "zh-CN") {
    return "¥" + Math.round(n * (window.__GDP_FX || 7.1429)).toLocaleString("zh-CN");
  }
  return "$" + Math.round(n).toLocaleString("en-US");
};
export const int = (n) => (n == null ? "–" : Math.round(n).toLocaleString("en-US"));
export const pct = (x, d = 1) => (x == null ? "–" : (x * 100).toFixed(d) + "%");

export function yieldValue(y, v) {
  return y.unit === "usd" ? money(v) : compact(v);
}

export function popShort(n) {
  if (n == null || Number.isNaN(n)) return "–";
  const v = n >= 1e6 ? `${(n / 1e6).toFixed(2)}M` : n >= 1e3 ? `${Math.round(n / 1e3)}K` : `${n}`;
  return _rollover(v, n) || v;
}

export const esc = (s) =>
  String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
