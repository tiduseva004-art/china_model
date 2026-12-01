// 时间轴回放:2015–2024 年鉴真实序列驱动镜头重着色。
// 设计:不修改 lensFile 原始数据,而是在选中年份时为镜头生成"年代版 values",
// 通过 app.setLens() 重新应用;省份画像读取同一序列画十年走势。
import { esc } from "../format.js";

let tsData = null;
let currentYear = 2024;
let playing = false;
let timer = null;
let onYearChange = null;
let host = null;

// lens_id → timeseries series_id(只有这些镜头支持时间回放)
const LENS_SERIES = {
  density: "population",     // 人口密度 ← 人口序列
  income: "income",          // 居民收入
  electricity_pc: "electricity", // 人均用电
  consumption_rate: "consumption", // 消费率
  home_price: null,          // 房价无序列,保持最新
};

export function initTimeline(data, { onYearChange: cb } = {}) {
  tsData = data;
  onYearChange = cb;
  host = document.getElementById("timeline");
  if (!host || !tsData) return { setYear() {}, get year() { return currentYear; } };
  host.hidden = false; // 数据就绪才显示(HTML 初始 hidden)
  render();
  return api;
}

function years() { return tsData?.years || []; }

function seriesFor(lensId) {
  const sid = LENS_SERIES[lensId];
  return sid ? tsData?.data?.[sid] : null;
}

// 生成某年某镜头的 values 数组。
// 关键:序列单位(万人/亿元/元)与镜头单位(人/km²、kWh、%)不同,不能直接替换。
// 用"该年值 ÷ 最新年值"作缩放因子乘到镜头基准值上——保持单位与空间分布,只让相对变化驱动颜色。
// 某镜头是否支持时间回放
export function lensSupports(lensId) {
  return !!(lensId && LENS_SERIES[lensId]);
}

export function valuesForYear(lens, year) {
  const base = lens.values;
  const series = seriesFor(lens.id);
  if (!series) return null;
  const world = window.__dshWorld;
  if (!world) return null;
  const { owner, states } = world.raw;
  const scaleByState = new Map();
  for (const st of states) {
    const vals = series[st.name];
    if (!vals) continue;
    const ys = Object.keys(vals).sort();
    const latest = ys[ys.length - 1];
    const vNow = vals[String(year)];
    const vLast = vals[latest];
    if (vNow != null && vLast) scaleByState.set(st.name, vNow / vLast);
  }
  if (!scaleByState.size) return null;
  const out = new Array(base.length);
  for (let i = 0; i < base.length; i++) {
    const o = owner[i];
    if (o < 0 || !states[o]) { out[i] = base[i]; continue; }
    const scale = scaleByState.get(states[o].name) ?? 1;
    out[i] = base[i] != null ? base[i] * scale : null;
  }
  return out;
}

// 省份某指标的十年序列(供画像折线)
export function stateSeries(stateName, seriesId) {
  return tsData?.data?.[seriesId]?.[stateName] || {};
}

const api = {
  setYear(year) {
    if (!years().includes(year)) return;
    currentYear = year;
    render();
    onYearChange?.(year);
  },
  get year() { return currentYear; },
  get playing() { return playing; },
  toggle() {
    if (playing) { clearInterval(timer); playing = false; }
    else {
      playing = true;
      timer = setInterval(() => {
        const ys = years();
        const i = ys.indexOf(currentYear);
        api.setYear(ys[(i + 1) % ys.length]);
      }, 1200);
    }
    render();
  },
  // 省份某指标的十年序列(供画像折线)
  stateSeries(stateName, seriesId) {
    return tsData?.data?.[seriesId]?.[stateName] || {};
  },
};

function render() {
  if (!host) return;
  const ys = years();
  if (!ys.length) return;
  // 当前年份有数据的序列数(给用户明确反馈:哪些指标在动)
  const active = Object.entries(tsData?.coverage || {}).filter(([, yrs]) => yrs.includes(currentYear)).length;
  host.innerHTML = `
    <button class="tl-play" aria-label="${playing ? '暂停' : '播放'}">${playing ? "❚❚" : "▶"}</button>
    <span class="tl-year">${currentYear}</span>
    <input class="tl-range" type="range" min="${ys[0]}" max="${ys[ys.length - 1]}" step="1" value="${currentYear}" aria-label="回放年份">
    <span class="tl-label">年鉴回放 · ${active}/${Object.keys(tsData?.coverage || {}).length} 组序列</span>`;
  host.querySelector(".tl-play").onclick = () => api.toggle();
  host.querySelector(".tl-range").oninput = (e) => {
    if (playing) api.toggle();
    api.setYear(Number(e.target.value));
  };
}

// 迷你折线(省份画像十年走势)
export function sparklineSVG(values, { width = 160, height = 36, color = "#c9a45c" } = {}) {
  const pts = Object.entries(values).filter(([y, v]) => v != null && Number.isFinite(v)).sort((a, b) => a[0] - b[0]);
  if (pts.length < 2) return "";
  const vs = pts.map((p) => p[1]);
  const min = Math.min(...vs), max = Math.max(...vs);
  const span = max - min || 1;
  const d = pts.map(([y, v], i) => `${i ? "L" : "M"}${(i / (pts.length - 1) * width).toFixed(1)},${(height - 2 - (v - min) / span * (height - 8)).toFixed(1)}`).join(" ");
  return `<svg class="tl-spark" width="${width}" height="${height}" viewBox="0 0 ${width} ${height}" aria-label="${pts[0][0]}–${pts[pts.length - 1][0]}走势">
    <path d="${d}" fill="none" stroke="${color}" stroke-width="1.6" stroke-linejoin="round"/>
    <circle cx="${width}" cy="${(height - 2 - (vs[vs.length - 1] - min) / span * (height - 8)).toFixed(1)}" r="2.4" fill="${color}"/>
  </svg>`;
}
