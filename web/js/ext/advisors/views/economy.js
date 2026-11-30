// Economy advisor (中国版): 分行业 GDP（年鉴 3-9，31 省聚合）、城市 GDP 气泡图与排行、
// 行业强省排行、人均 GDP × 人口密度散点。美国 BEA/ACS 段（分行业就业区位商等）已移除。
import { esc, fin, ratio, colorScale, RAMPS, robustDomain } from "../core/util.js";
import { money, pct, int, count3 } from "../core/fmt.js";
import { barList, rampLegend, sizeLegend } from "../core/charts.js";
import { createTable } from "../core/table.js";
import { createScatter } from "../core/scatter.js";
import { section, tiles, segmented, sourcesHtml, topBy, frameBtn } from "../core/view.js";
import { rowsHighlight } from "../core/data.js";

const METRO_MIN = 1000000;

// 年鉴 3-9 分行业键 → 中文名与色
const INDUSTRIES = [
  ["agri", "农林牧渔", "#9fb86a"],
  ["industry", "工业", "#c9a45c"],
  ["construction", "建筑业", "#b0925c"],
  ["wholesale", "批发和零售业", "#d4b483"],
  ["transport", "交通运输仓储邮政", "#7aa0c9"],
  ["hospitality", "住宿和餐饮业", "#c9a45c"],
  ["finance", "金融业", "#4a86c6"],
  ["realestate", "房地产业", "#c96a6a"],
  ["other", "其他服务业", "#8fa6bd"],
];
const labelOf = (k) => INDUSTRIES.find(([id]) => id === k)?.[1] || k;
const colorOf = (k) => INDUSTRIES.find(([id]) => id === k)?.[2] || "#8fa6bd";

export function mount(ctx) {
  const { app, data, el, link } = ctx;
  const nation = app.data.nation;
  const n = nation.nation || {};
  const metros = data.levels.metros;
  const rows = metros.rows;
  const states = app.data.states || [];

  // 31 省分行业增加值聚合（美元）→ 全国构成与强省排行
  const agg = {}, byProv = [];
  for (const s of states) {
    const ig = s.industry_gdp;
    if (!ig) continue;
    byProv.push({ name: s.name, abbr: s.abbr, gdp: s.gdp_yb_2024 || s.gdp, ig });
    for (const [k, v] of Object.entries(ig)) agg[k] = (agg[k] || 0) + (v || 0);
  }
  const aggTotal = Object.values(agg).reduce((a, b) => a + b, 0);
  const provTotal = (p) => Object.values(p.ig).reduce((a, b) => a + (b || 0), 0);
  const indShareOf = (p, k) => (p.ig[k] != null && provTotal(p) ? p.ig[k] / provTotal(p) : null);

  // --- headline -------------------------------------------------------------------------------------------------
  const topInd = Object.entries(agg).filter(([, v]) => fin(v)).sort((a, b) => b[1] - a[1])[0];
  el.insertAdjacentHTML("beforeend", tiles([
    { label: `GDP ${n.gdp_year || ""}`, value: money(n.gdp), sub: "2025 初步核算,现价" },
    { label: "人均 GDP", value: money(ratio(n.gdp, n.population)), sub: "GDP ÷ 七普人口" },
    { label: "最大行业（31 省合计）", value: topInd ? labelOf(topInd[0]) : "–", sub: topInd ? `${pct(topInd[1] / aggTotal, 0)} of GDP` : "" },
  ]));

  // --- 分行业 GDP（年鉴 3-9 聚合） -------------------------------------------------------------------------------
  const indBody = section(el, { title: "分行业 GDP 构成", kicker: "2024 · 年鉴 3-9", note: "31 个省级行政区的分行业增加值合计（年鉴核实数,美元折算显示）。悬停条目点亮该行业占比最高的省;点击进入「行业强省排行」。" });
  const indRows = Object.entries(agg).filter(([, v]) => fin(v)).sort((a, b) => b[1] - a[1]).map(([k, v]) => ({
    key: k, label: labelOf(k), full: labelOf(k), value: v, text: money(v), sub: pct(v / aggTotal, 0), color: colorOf(k),
  }));
  const statesIdx = states.map((s, i) => ({ i, s }));
  const indBars = barList(indBody, {
    rows: indRows, ariaLabel: "分行业 GDP",
    onHover: (r) => {
      if (!r) return link.hover(null);
      const top = statesIdx.map(({ i, s }) => ({ i, v: s.industry_gdp?.[r.key] ? s.industry_gdp[r.key] / provTotal({ ig: s.industry_gdp }) : null }))
        .filter((x) => fin(x.v)).sort((a, b) => b.v - a.v).slice(0, 8);
      link.hover({ states: new Set(top.map((x) => x.i)), dimOthers: true });
    },
    onClick: (r) => { setIndustry(r.key); specBody.scrollIntoView({ behavior: "smooth", block: "start" }); },
  });

  // --- map: city GDP bubbles ------------------------------------------------------------------------------------
  const mapBody = section(el, { title: "城市经济气泡图", note: "每个圈是一座城市:面积 = GDP(2024,312 城已公布),颜色 = 人均 GDP。悬停看数字,点击打开城市视图。" });
  const ppDomain = robustDomain(rows.filter((r) => r.v.population >= 100000).map((r) => r.v.gdp_pc), 0.03, true) || [30000, 120000];
  const ppColor = colorScale({ type: "seq", domain: ppDomain, ramp: RAMPS.gold });
  const gMax = Math.max(...rows.map((r) => r.v.gdp || 0));
  const bubbles = ctx.bubbles("gdp", {
    rMax: 30, minR: 1.5, alpha: 0.6,
    tip: (b) => `<b>${esc(b.row.name)}</b> <span class="sub">${esc(b.row.sub)}</span><br>GDP <b>${money(b.row.v.gdp)}</b> · 人均 <b>${money(b.row.v.gdp_pc)}</b><br>${count3(b.row.v.population)} 人`,
    onHover: (b) => { table.setHot(b ? b.key : null); scatter.setHot(b ? b.key : null); link.hover(b ? rowsHighlight(metros, [b.row]) : null); },
    onClick: (b) => app.selectCity(b.row.ref),
  });
  const bubbleItems = rows.filter((r) => fin(r.v.gdp)).map((r) => ({ key: r.key, x: app.w.grid.cx(r.ref.cell), y: app.w.grid.cy(r.ref.cell), value: r.v.gdp, color: ppColor(r.v.gdp_pc), row: r }));
  bubbles.set(bubbleItems, { vMax: gMax });
  const showBubbles = document.createElement("label");
  showBubbles.className = "adv-check";
  showBubbles.innerHTML = `<input type="checkbox" checked> 显示 GDP 气泡`;
  showBubbles.querySelector("input").addEventListener("change", (e) => bubbles.set(e.target.checked ? bubbleItems : [], { vMax: gMax }));
  mapBody.appendChild(showBubbles);
  mapBody.insertAdjacentHTML("beforeend", rampLegend({ ramp: RAMPS.gold, domain: ppDomain, fmt: money, label: "人均 GDP" })
    + sizeLegend([1e10, 1e11, 1e12].filter((v) => v <= gMax), (v) => 30 * Math.sqrt(v / gMax), money, "圈面积 = GDP"));

  // --- leading cities -------------------------------------------------------------------------------------------
  const lBody = section(el, { title: "城市排行", note: `GDP 与人均 GDP 排行仅统计 ${count3(METRO_MIN)}+ 人口的已公布城市（避免小体量城市被单一大厂扭曲）。` });
  const big = rows.filter((r) => (r.v.population || 0) >= METRO_MIN && fin(r.v.gdp));
  segmented(lBody, {
    label: "Rank by", value: "gdp",
    options: [{ value: "gdp", label: "GDP 总量" }, { value: "gdp_pc", label: "人均 GDP" }],
    onChange: (v) => { table.setRows(v === "gdp" ? rows.filter(fin2gdp) : big); table.setColumns(cols, { key: v, dir: "desc" }); },
  });
  const fin2gdp = (r) => fin(r.v.gdp);
  const cols = [
    { key: "name", label: "城市", align: "l", value: (r) => r.name, html: (r) => `${esc(r.name)} <span class="sub">${esc(r.sub)}</span>` },
    { key: "gdp", label: "GDP", value: (r) => r.v.gdp, text: (r) => money(r.v.gdp), bar: { max: gMax, color: "rgba(224,181,76,.35)" } },
    { key: "gdp_pc", label: "人均", value: (r) => r.v.gdp_pc, text: (r) => money(r.v.gdp_pc) },
    { key: "pop", label: "人口", value: (r) => r.v.population, text: (r) => count3(r.v.population) },
  ];
  const table = createTable(lBody, {
    caption: "城市 GDP 排行", columns: cols, rows: rows.filter(fin2gdp), sort: { key: "gdp", dir: "desc" }, rank: true, maxHeight: 280,
    search: "搜索城市",
    onHover: (r) => { link.hover(r ? rowsHighlight(metros, [r]) : null); bubbles.setHot(r ? r.key : null); scatter.setHot(r ? r.key : null); },
    onClick: (r) => app.selectCity(r.ref),
  });

  // --- 行业强省排行 ----------------------------------------------------------------------------------------------
  const specBody = section(el, { title: "行业强省排行", note: "选择行业,按该行业增加值占全省 GDP 的比重排序（结构优势）——份额高说明该省经济向此行业倾斜。悬停点亮地图,点击打开省份面板。" });
  let industry = "finance";
  const indSel = segmented(specBody, {
    label: "行业", value: industry,
    options: INDUSTRIES.map(([k, label]) => ({ value: k, label })),
    onChange: (v) => setIndustry(v),
  });
  const specInfo = document.createElement("p");
  specInfo.className = "adv-note";
  specBody.appendChild(specInfo);
  const specTable = createTable(specBody, {
    caption: "行业强省", rank: true, maxHeight: 260, rows: [],
    columns: [
      { key: "name", label: "省", align: "l", value: (p) => p.name, html: (p) => `${esc(p.name)} <span class="sub">${esc(p.abbr)}</span>` },
      { key: "amount", label: "增加值", value: (p) => p.ig[industry], text: (p) => money(p.ig[industry]) },
      { key: "share", label: "占全省 GDP", value: (p) => indShareOf(p, industry), text: (p) => pct(indShareOf(p, industry), 1), bar: { max: 0.35, color: "rgba(74,134,214,.4)" } },
      { key: "gdp", label: "全省 GDP", value: (p) => p.gdp, text: (p) => money(p.gdp) },
    ],
    sort: { key: "share", dir: "desc" },
    onHover: (p) => {
      const idx = states.findIndex((s) => s.name === p.name);
      link.hover(idx >= 0 ? { states: new Set([idx]), dimOthers: true } : null);
    },
    onClick: (p) => {
      const idx = states.findIndex((s) => s.name === p.name);
      if (idx >= 0) app.selectState(idx, { fly: true });
    },
  });

  // --- 散点:人均 GDP × 人口密度 ----------------------------------------------------------------------------------
  const scBody = section(el, { title: "富裕与拥挤", note: "每个点是一座已公布 GDP 的城市:横轴人均 GDP(对数),纵轴估算人口密度(对数)。右上 = 又富又挤;右下 = 富而疏朗。拖矩形选城,悬停地图定位。" });
  const scCtl = document.createElement("div");
  scCtl.className = "adv-row";
  scBody.appendChild(scCtl);
  let colorBy = "ter";
  segmented(scCtl, {
    label: "颜色", value: colorBy,
    options: [{ value: "ter", label: "服务业就业占比（所在省）" }, { value: "gdp_pc", label: "人均 GDP" }, { value: "none", label: "无" }],
    onChange: (v) => { colorBy = v; drawScatter(); },
  });
  const legendEl = document.createElement("div");
  const scatter = createScatter(scBody, {
    points: [], height: 300,
    x: { label: "人均 GDP", fmt: (v) => money(v), log: true },
    y: { label: "人口密度（人/km²，估算）", fmt: (v) => `${int(v)} /km²`, log: true },
    size: { label: "Population", fmt: count3, max: 15, min: 2 },
    onHover: (p) => { link.hover(p ? rowsHighlight(metros, [p.row]) : null); bubbles.setHot(p ? p.key : null); table.setHot(p ? p.key : null, false); },
    onClick: (p) => app.selectCity(p.row.ref),
    onBrush: (set) => {
      const sel = set ? rows.filter((r) => set.has(r.key)) : [];
      link.base(sel.length ? rowsHighlight(metros, sel, { dim: true }) : null, { frame: sel.length > 1 });
      bubbles.setSelected(set);
      brushInfo.innerHTML = sel.length ? brushSummary(sel) : "";
    },
  });
  scBody.appendChild(legendEl);
  const brushInfo = document.createElement("div");
  brushInfo.className = "adv-brushinfo";
  scBody.appendChild(brushInfo);
  function brushSummary(sel) {
    const pop = sel.reduce((a, r) => a + (r.v.population || 0), 0);
    const gdp = sel.reduce((a, r) => a + (r.v.gdp || 0), 0);
    return `<b>${sel.length}</b> 个城市已选 · ${count3(pop)} 人 · ${money(gdp)} GDP（占全国 ${pct(gdp / n.gdp)}）${frameBtn()}<button type="button" class="adv-mini" data-clear>清除</button>`;
  }
  brushInfo.addEventListener("click", (e) => { if (e.target.closest("[data-clear]")) { scatter.setSelected(null); link.base(null); bubbles.setSelected(null); brushInfo.innerHTML = ""; } });

  function drawScatter() {
    const list = rows.filter((r) => fin(r.v.gdp_pc) && fin(r.v.density_est));
    const stateOf = (r) => states.find((s) => s.abbr === r.sub || (r.ref.states || []).includes(s.abbr));
    const ter = (r) => { const s = stateOf(r); return Array.isArray(s?.industry_split) && s.employed ? s.industry_split[2] / s.employed : null; };
    const cv = (r) => (colorBy === "ter" ? ter(r) : colorBy === "gdp_pc" ? r.v.gdp_pc : null);
    let color = null, legend = "";
    if (colorBy !== "none") {
      const dom = robustDomain(list.map(cv), 0.03, false) || [0, 1];
      const spec = { type: "seq", domain: dom, ramp: RAMPS.seq };
      const cs = colorScale(spec);
      color = (c) => cs(c);
      legend = rampLegend({ ramp: spec.ramp, domain: spec.domain, fmt: (v) => pct(v, 0), label: colorBy === "ter" ? "所在省服务业就业占比" : "人均 GDP" });
    }
    const labels = [...list].sort((a, b) => (b.v.population || 0) - (a.v.population || 0)).slice(0, 8).map((r) => r.key);
    scatter.update({
      points: list.map((r) => ({ key: r.key, x: r.v.gdp_pc, y: r.v.density_est, s: r.v.population, c: cv(r), label: r.name, sub: r.sub, row: r })),
      color, labels, colorLabel: colorBy === "none" ? null : colorBy === "ter" ? "省服务业就业占比" : "人均 GDP",
      colorFmt: (v) => pct(v, 0),
    });
    legendEl.innerHTML = legend;
  }

  function setIndustry(k) {
    industry = k;
    const list = byProv.filter((p) => fin(indShareOf(p, industry))).sort((a, b) => indShareOf(b, industry) - indShareOf(a, industry));
    specTable.setRows(list);
    const tot = list.reduce((a, p) => a + (p.ig[industry] || 0), 0);
    const top = list[0];
    specInfo.innerHTML = `31 省「${esc(labelOf(industry))}」增加值合计 ${money(tot)}（占各省合计 GDP ${pct(tot / aggTotal, 1)}）`
      + (top ? `；结构占比最高：<b>${esc(top.name)}</b> ${pct(indShareOf(top, industry), 1)}，绝对值最高：<b>${esc(list.reduce((a, b) => (b.ig[industry] || 0) > (a.ig[industry] || 0) ? b : a).name)}</b> ${money(list.reduce((a, b) => (b.ig[industry] || 0) > (a.ig[industry] || 0) ? b : a).ig[industry])}。` : "。");
    indBars.setSelected(industry);
  }
  setIndustry(industry);
  drawScatter();

  el.insertAdjacentHTML("beforeend", sourcesHtml(data, [], [
    "分行业 GDP:国家统计局《中国统计年鉴 2025》表 3-9(地区生产总值,2024 年核实数,31 省,美元按 7.1429 折算显示)。",
    `城市 GDP:2024 年已公布 ${rows.filter((r) => fin(r.v.gdp)).length} 城(维基头部 51 城 + 统计局公报榜单);人口为 2020 七普,人均为跨年近似。`,
    "人口密度:估算口径——七普市域人口 ÷ 格网邻近分配影响区面积(单格约 1,624 km²)。",
  ]));

  return {
    onMapHover(h) {
      const r = h.cell >= 0 ? metros.rowAtCell(h.cell) : null;
      scatter.setHot(r ? r.key : null);
    },
    onEscape() {
      if (scatter.selected) { scatter.setSelected(null); link.base(null); bubbles.setSelected(null); brushInfo.innerHTML = ""; return true; }
      return false;
    },
  };
}
