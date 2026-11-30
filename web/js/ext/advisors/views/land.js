// Land advisor (中国版): 各省陆地格构成（地图口径）+ 第一产业就业（年鉴 4-3）。
// 地表覆盖（cover）待 ESA CCI / GlobeLand30 接入（当前全 0），故原 NLCD 版块移除——缺数据不编数。
import { esc } from "../core/util.js";
import { pct, int } from "../core/fmt.js";
import { barList, shareBar } from "../core/charts.js";
import { createTable } from "../core/table.js";
import { section, tiles, sourcesHtml, topBy, frameBtn } from "../core/view.js";
import { rowsHighlight } from "../core/data.js";

const HEX_AREA_KM2 = 1623.8; // 25 km 尖顶六边形面积（与 pipeline/core/hexgrid.py 一致）

export function mount(ctx) {
  const { app, data, el, link } = ctx;
  const w = app.w;
  const owner = w.raw.owner;
  const { states } = data.levels;

  // --- 各省陆地格统计（地图口径，真实数据） --------------------------------------------------------------------
  const cellCount = new Map(); // province index → hex count
  for (let i = 0; i < w.grid.size; i++) {
    const o = owner[i];
    if (o >= 0) cellCount.set(o, (cellCount.get(o) || 0) + 1);
  }
  const provRows = states.rows
    .map((r) => ({ r, n: cellCount.get(r.ref) || 0 }))
    .filter((x) => x.n > 0)
    .sort((a, b) => b.n - a.n);
  const totalCells = provRows.reduce((a, x) => a + x.n, 0);
  const primOf = (r) => r.v.primary_emp;
  const empOf = (r) => r.v.employed;
  const urbanOf = (r) => r.v.employed_urban;
  const primTotal = provRows.reduce((a, x) => a + (primOf(x.r) || 0), 0);
  const primRows = provRows.filter((x) => primOf(x.r) != null);

  el.insertAdjacentHTML("beforeend", tiles([
    { label: "中国陆地格", value: int(totalCells), sub: `约 ${Math.round(totalCells * HEX_AREA_KM2 / 1e4)} 万 km²（格网口径）` },
    { label: "第一产业就业（31 省）", value: primTotal ? `${Math.round(primTotal / 1e4)} 万` : "–", sub: "年鉴 4-3，2024 年底" },
    { label: "城镇就业（31 省）", value: (() => {
        const u = provRows.reduce((a, x) => a + (urbanOf(x.r) || 0), 0);
        return u ? `${Math.round(u / 1e4)} 万` : "–";
      })(), sub: "年鉴 4-3，2024 年底" },
  ]));

  // --- 国土的地表：各省陆地格构成 -------------------------------------------------------------------------------
  const palette = ["#4f7a35", "#c9a45c", "#4a86c6", "#c96a6a", "#7aa0c9", "#9b8a6a",
    "#d4b483", "#3f9c82", "#8fa6bd", "#e0c36a", "#6c6358", "#b0925c", "#5c8a72", "#a86a6a", "#8a6a9c",
    "#7a8a9c", "#c98a4a", "#6a9c8a", "#9c7a4a", "#5c7a9c", "#a6bd8f", "#bd8f7a", "#7a6a9c", "#8fbd7a",
    "#bd7a8f", "#8a9c6a", "#6a7a9c", "#9c6a8a", "#7abda6", "#bda67a", "#9c8a6a", "#6a8a9c", "#a69c6a", "#8a6a7a"];
  const cBody = section(el, { title: "国土的地表", kicker: "本图范围", note: "各省陆地格占全国陆地格的份额（地图口径：每格约 25 km 六边形）。悬停可点亮该省在地图上的格子，点击钉住/打开省份。地表覆盖类型（森林/耕地等）待 ESA CCI 数据接入，当前未列。" });
  const parts = provRows.map((x, k) => ({
    key: String(x.r.ref), label: x.r.name, value: x.n / totalCells, color: palette[k % palette.length],
    text: pct(x.n / totalCells, 1), sub: `${x.n} 格 · ≈ ${Math.round(x.n * HEX_AREA_KM2 / 1e4)} 万 km²`,
  }));
  let pinned = null;
  const hlOf = (key, dim = true) => {
    const idx = Number(key);
    const row = states.rows[idx];
    return row ? { ...rowsHighlight(states, [row]), dimOthers: dim, color: "#fff3c4" } : null;
  };
  const sb = shareBar(cBody, {
    parts,
    onHover: (p) => link.hover(p ? hlOf(p.key) : null),
    onClick: (p) => pin(p.key === pinned ? null : p.key),
  });
  const pinInfo = document.createElement("div");
  pinInfo.className = "adv-brushinfo";
  cBody.appendChild(pinInfo);
  function pin(key) {
    pinned = key;
    sb.setSelected(key);
    link.base(key ? hlOf(key) : null, { frame: true });
    if (!key) { pinInfo.innerHTML = ""; return; }
    const x = provRows.find((x) => String(x.r.ref) === key);
    if (!x) { pinInfo.innerHTML = ""; return; }
    const prim = primOf(x.r);
    pinInfo.innerHTML = `<b>${esc(x.r.name)}</b>：陆地 <b>${x.n}</b> 格（约 ${Math.round(x.n * HEX_AREA_KM2 / 1e4)} 万 km²，占 ${pct(x.n / totalCells, 1)}）`
      + (prim != null ? `，第一产业就业 ${Math.round(prim / 1e4)} 万人` : "")
      + `${frameBtn()}<button type="button" class="adv-mini" data-clear>清除</button>`;
  }
  pinInfo.addEventListener("click", (e) => {
    if (e.target.closest("[data-clear]")) pin(null);
    else if (e.target.closest("[data-frame]")) { /* frameBtn 的框选已由 link.base 处理 */ }
  });

  // --- 各省构成表 ----------------------------------------------------------------------------------------------
  const sBody = section(el, { title: "各省构成", note: "按陆地格与第一产业就业排序：悬停省名点亮地图，点击打开省份面板。" });
  const table = createTable(sBody, {
    caption: "各省陆地与农业就业", rank: true, maxHeight: 340, rows: provRows.map((x) => x.r),
    columns: [
      { key: "name", label: "省", align: "l", width: "minmax(0,1fr)", value: (r) => r.name, html: (r) => `${esc(r.name)} <span class="sub">${esc(r.sub)}</span>` },
      { key: "cells", label: "陆地格", value: (r) => cellCount.get(r.ref) || 0, text: (r) => `${cellCount.get(r.ref) || 0} 格` },
      { key: "share", label: "陆地区位比", value: (r) => { const n = cellCount.get(r.ref) || 0; const p = r.v.population; return p ? n / p : null; }, text: (r) => { const n = cellCount.get(r.ref) || 0; const p = r.v.population; return p ? `${(p / n / 625).toFixed(0)} 人/格` : "–"; } },
      { key: "prim", label: "一产就业", value: primOf, text: (r) => (primOf(r) != null ? `${Math.round(primOf(r) / 1e4)} 万` : "–") },
      { key: "urban", label: "城镇就业", value: urbanOf, text: (r) => (urbanOf(r) != null ? `${Math.round(urbanOf(r) / 1e4)} 万` : "–") },
    ],
    sort: { key: "cells", dir: "desc" },
    onHover: (r) => link.hover(r ? rowsHighlight(states, [r]) : null),
    onClick: (r) => states.focus(r),
  });

  // --- 谁在务农：第一产业就业占比排行（年鉴 4-3，31 省） -------------------------------------------------------
  const fBody = section(el, { title: "谁在务农", note: "各省第一产业（农林牧渔）就业人员占全省就业的比重（年鉴 4-3，2024 年底）。占比高说明全省仍有大量农村劳动力；城市均值为城镇口径，参考意义有限，故仅列省级。悬停点亮地图，点击打开省份。" });
  const fHost = document.createElement("div");
  barList(fHost, {
    rank: true, ariaLabel: "第一产业就业占比排行", maxHeight: 340,
    rows: primRows
      .map((x) => {
        const emp = empOf(x.r);
        const share = emp ? primOf(x.r) / emp : null;
        return { key: x.r.key, label: x.r.name, sub: `${Math.round(primOf(x.r) / 1e4)} 万 / ${Math.round(emp / 1e4)} 万`, value: share, text: pct(share, 1), row: x.r };
      })
      .filter((x) => x.value != null)
      .sort((a, b) => b.value - a.value),
    onHover: (r) => link.hover(r ? rowsHighlight(states, [r.row]) : null),
    onClick: (r) => states.focus(r.row),
  });
  fHost.insertAdjacentHTML("beforeend", `<p class="adv-note">全国第一产业就业约 ${Math.round(primTotal / 1e4)} 万人（占 31 省就业 ${pct(primTotal / provRows.reduce((a, x) => a + (empOf(x.r) || 0), 0), 1)}）。城市级分行业就业待《中国城市统计年鉴》接入。</p>`);

  el.insertAdjacentHTML("beforeend", sourcesHtml(data, [], [
    "陆地格为地图口径：world.json 中归属各省的 25 km 六边形格（5,789 格），乘以单格面积约 1,624 km² 估算实际体量。",
    "第一产业/城镇就业人员：国家统计局《中国统计年鉴 2025》表 4-3（2024 年底，31 省，不含港澳台）。",
    "地表覆盖（森林/耕地/建成区等）待 ESA CCI 300m 或 GlobeLand30 数据接入后恢复展示。",
  ]));

  return {
    onMapHover(h) {
      const r = h.cell >= 0 ? states.rowAtCell(h.cell) : null;
      table.setHot(r ? r.key : null);
      if (h.cell >= 0 && owner[h.cell] >= 0) sb.setHot(String(owner[h.cell]));
      else sb.setHot(null);
    },
    onEscape() {
      if (pinned) { pin(null); return true; }
      return false;
    },
  };
}
