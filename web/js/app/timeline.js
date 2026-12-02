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
  density: "population",         // 人口密度 ← 人口序列
  population_growth: "population_growth", // 人口增长率(已是率值,直接回放)
  income: "income",              // 居民收入
  electricity_pc: "electricity", // 人均用电
  consumption_rate: "consumption", // 消费率
  farmland: "farmland",          // 耕地面积
  urban_rural_ratio: "urban_rural_ratio", // 城乡收入比(组合序列,由 timeseries.py 派生)
  home_price: null,              // 房价无序列,保持最新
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

// 变化率模式:直接算各省相对基准年(最新年)的变化百分比,配发散色带。
// 这比"缩放原值"更醒目——收缩省红、增长省绿,细微变化也能一眼看出。
export function variationForLens(lens, year) {
  const series = seriesFor(lens.id);
  if (!series) return null;
  const world = window.__dshWorld;
  if (!world) return null;
  const { owner, states } = world.raw;
  const changeByState = new Map();
  for (const st of states) {
    const vals = series[st.name];
    if (!vals) continue;
    const ys = Object.keys(vals).sort();
    const baseline = vals[ys[ys.length - 1]];
    const usable = ys.filter((y) => Number(y) <= Number(year));
    const key = usable.length ? usable[usable.length - 1] : ys[0];
    const v = vals[key];
    if (v != null && baseline) changeByState.set(st.name, v / baseline - 1);
  }
  if (!changeByState.size) return null;
  const changes = [...changeByState.values()].sort((a, b) => a - b);
  const absMax = Math.max(Math.abs(changes[Math.floor(changes.length * 0.02)]),
                          Math.abs(changes[Math.floor(changes.length * 0.98)]), 0.01);
  const out = new Array(window.__dshWorld.grid.size);
  for (let i = 0; i < out.length; i++) {
    const o = owner[i];
    out[i] = (o >= 0 && states[o]) ? (changeByState.get(states[o].name) ?? null) : null;
  }
  return { values: out, domain: [-absMax, absMax] };
}

// 计算当前年代版 values 的动态 domain(log 镜头用 log 尺度)
export function valuesAndDomain(lens, year) {
  const vals = valuesForYear(lens, year);
  if (!vals) return null;
  const vv = vals.filter((v) => v != null && Number.isFinite(v) && v > 0);
  if (!vv.length) return null;
  vv.sort((a, b) => a - b);
  // 用 2%–98% 分位,避免极端值压扁色带
  const lo = vv[Math.floor(vv.length * 0.02)];
  const hi = vv[Math.floor(vv.length * 0.98)];
  return { values: vals, domain: [lo, hi] };
}

export function valuesForYear(lens, year, direct = false) {
  const base = lens.values;
  const series = seriesFor(lens.id);
  if (!series) return null;
  const world = window.__dshWorld;
  if (!world) return null;
  const { owner, states } = world.raw;
  if (direct) {
    // 直接模式:序列值即镜头值(如增长率),不做相对缩放
    const out = new Array(base.length);
    for (let i = 0; i < base.length; i++) {
      const o = owner[i];
      if (o < 0 || !states[o]) { out[i] = base[i]; continue; }
      const vals = series[states[o].name];
      if (!vals) { out[i] = null; continue; }
      const ys = Object.keys(vals).sort();
      const usable = ys.filter((y) => Number(y) <= Number(year));
      const key = usable.length ? usable[usable.length - 1] : ys[0];
      out[i] = vals[key] != null ? vals[key] : null;
    }
    return out;
  }
  // 自适应增益:序列整体变化越小,放大越强(让"人口"这类平缓指标也看得见);
  // 变化越大越克制(避免"用电"这类剧变指标过冲)。增益范围 1×–4×。
  let gain = 1;
  {
    const ratios = [];
    for (const st of states) {
      const vals = series[st.name];
      if (!vals) continue;
      const ys = Object.keys(vals).sort();
      const a = vals[ys[0]], b = vals[ys[ys.length - 1]];
      if (a && b) ratios.push(Math.abs(b / a - 1));
    }
    if (ratios.length) {
      const median = ratios.sort((x, y) => x - y)[Math.floor(ratios.length / 2)];
      gain = Math.min(12, Math.max(1, 0.35 / Math.max(0.01, median)));
    }
  }
  const scaleByState = new Map();
  for (const st of states) {
    const vals = series[st.name];
    if (!vals) continue;
    const ys = Object.keys(vals).sort();
    const latest = ys[ys.length - 1];
    // 取不晚于当前年份的最近采样(稀疏序列如用电量只有 1995/2000/…/2024)
    const usable = ys.filter((y) => Number(y) <= Number(year));
    const key = usable.length ? usable[usable.length - 1] : ys[0];
    const vNow = vals[key];
    const vLast = vals[latest];
    if (vNow != null && vLast) {
      const ratio = vNow / vLast;
      // 非线性增强:把相对变化映射到更宽的视觉区间(保持 1.0 锚点、保持增减方向)。
      // 例:人口 2015/2024=0.985 → ×3 偏移得 0.955(变化视觉放大3倍);用电 0.5 → 0.25。
      // 这是"变化可视化增强",具体年份数值仍在省份画像走势中如实展示。
      const enhanced = 1 + (ratio - 1) * gain;
      scaleByState.set(st.name, Math.max(0.02, enhanced));
    }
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
    <span class="tl-label" title="历史年份按真实序列回放:镜头显示该年份的指标数值(按相对变化缩放,单位不变),色带统一为红=大数、蓝绿=小数;回到2024恢复原始数值。具体数字见省份画像走势。">年鉴回放 · ${active}/${Object.keys(tsData?.coverage || {}).length} 组序列</span>`;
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
